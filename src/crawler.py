"""Polite, resumable crawler for so.iautos.cn."""
from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path
from typing import Iterable

from parse_utils import parse_mileage, parse_price, parse_registration_year_month

DEFAULT_BRANDS = ["大众", "奔驰", "宝马", "奥迪", "本田", "丰田", "别克", "日产", "凯迪拉克", "福特"]
BASE_URL = "https://so.iautos.cn"
FIELDS = ["品牌", "车型", "价格", "公里数", "上牌时间", "页码"]


def _clean(value: object) -> str:
    return " ".join(str(value or "").split())


def _first_text(item, selectors: Iterable[str]) -> str:
    for selector in selectors:
        node = item.query_selector(selector)
        if node:
            value = _clean(node.text_content())
            if value:
                return value
    return ""


def _page_url(brand: str, page_number: int) -> str:
    # The site has used both query-style and path-style pagination; the first
    # page is reached by the brand link, subsequent pages use the query form.
    return f"{BASE_URL}/?brand={brand}&page={page_number}"


def _parse_items(page, brand: str, page_number: int) -> list[dict]:
    items = page.query_selector_all(".car-pic-form-box.car-box-list.clear li")
    rows = []
    for item in items:
        model = _first_text(item, ("a h6", "h6", ".car-name", "a"))
        price_raw = _first_text(item, ("a strong", "strong", ".price"))
        parameter = _first_text(item, ("div.parameter", ".parameter"))
        registration = _first_text(item, ("div.parameter span:first-child", ".register-date"))
        mileage = _first_text(item, ("div.parameter span:nth-child(2)", ".mileage"))
        if not mileage and parameter:
            parts = [p.strip() for p in parameter.split("/") if p.strip()]
            mileage = parts[1] if len(parts) > 1 else parameter
        rows.append({"品牌": brand, "车型": model, "价格": price_raw,
                     "公里数": mileage, "上牌时间": registration, "页码": page_number})
    return rows


def _deduplicate(rows: list[dict]) -> list[dict]:
    seen, result = set(), []
    for row in rows:
        key = tuple(row.get(k, "") for k in ("品牌", "车型", "价格", "公里数", "上牌时间"))
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result


def _load_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _save_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def crawl(brands: list[str], max_pages: int = 3, headless: bool = True,
          output_dir: Path = Path("output"), interval: float = 2.0) -> dict[str, int]:
    """Crawl each brand independently and checkpoint after every brand.

    This function intentionally stops on a CAPTCHA, login wall, or access block;
    it does not attempt to bypass any anti-bot control.
    """
    from playwright.sync_api import sync_playwright

    counts: dict[str, int] = {}
    with sync_playwright() as playwright:
        browser = None
        try:
            browser = playwright.chromium.launch(headless=headless)
            page = browser.new_page()
            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_selector("body", timeout=15000)
            for brand in brands:
                path = output_dir / f"{brand}.csv"
                rows = _load_rows(path)
                try:
                    brand_rows = []
                    for page_number in range(1, max_pages + 1):
                        if page_number == 1:
                            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=30000)
                            page.wait_for_selector("body", timeout=15000)
                            link = page.get_by_text(brand, exact=True).first
                            link.wait_for(state="visible", timeout=10000)
                            link.click()
                        else:
                            page.goto(_page_url(brand, page_number), wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_selector(".car-pic-form-box.car-box-list.clear li", timeout=15000)
                        body = page.locator("body").inner_text(timeout=5000)
                        if any(token in body for token in ("验证码", "访问受限", "登录后查看", "安全验证")):
                            raise RuntimeError("检测到验证码、封禁或登录墙，按要求停止爬取")
                        brand_rows.extend(_parse_items(page, brand, page_number))
                        if page_number < max_pages:
                            time.sleep(max(2.0, interval))
                    merged = _deduplicate(rows + brand_rows)
                    _save_rows(path, merged)
                    counts[brand] = len(merged)
                except Exception as exc:
                    print(f"[{brand}] 失败，已保留已有断点数据：{exc}")
                    counts[brand] = len(rows)
                    if "验证码" in str(exc) or "封禁" in str(exc) or "登录墙" in str(exc):
                        print("检测到反爬控制，停止后续品牌；不绕过限制。")
                        break
                time.sleep(max(2.0, interval))
        finally:
            if browser is not None:
                browser.close()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument("--headless", dest="headless", action="store_true", default=True)
    parser.add_argument("--no-headless", dest="headless", action="store_false")
    parser.add_argument("--brands", nargs="+", default=DEFAULT_BRANDS)
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    counts = crawl(args.brands, max(1, min(args.max_pages, 3)), args.headless, args.output_dir)
    print("完成：", counts)


if __name__ == "__main__":
    main()
