"""Clean, summarize, model, and plot used-car data."""
from __future__ import annotations

import argparse
import glob
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from parse_utils import parse_mileage, parse_price, extract_registration_year

BRANDS = ["大众", "奔驰", "宝马", "奥迪", "本田", "丰田", "别克", "日产", "凯迪拉克", "福特"]


def _find_column(df: pd.DataFrame, names: list[str]) -> str | None:
    for name in names:
        if name in df.columns:
            return name
    return None


def load_input(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xls", ".xlsx", ".xlsm"):
        sheets = pd.read_excel(path, sheet_name=None)
        frames = [frame for frame in sheets.values() if not frame.empty]
        if not frames:
            return pd.DataFrame()
        df = max(frames, key=len).copy()
    else:
        df = pd.read_csv(path, encoding="utf-8-sig")
    renames = {}
    for target, candidates in {
        "品牌": ["品牌", "brand"], "车型": ["车型", "车型名称", "model"],
        "价格": ["价格", "售价", "price"], "公里数": ["公里数", "里程", "里程数", "mileage"],
        "上牌时间": ["上牌时间", "上牌日期", "首次上牌", "registration", "注册时间"],
    }.items():
        found = _find_column(df, candidates)
        if found and found != target:
            renames[found] = target
    df = df.rename(columns=renames)
    for col in ("品牌", "车型", "价格", "公里数", "上牌时间"):
        if col not in df:
            df[col] = ""
    return df[["品牌", "车型", "价格", "公里数", "上牌时间"]].copy()


def load_crawl_directory(directory: Path) -> pd.DataFrame:
    paths = sorted(directory.glob("*.csv"))
    return pd.concat([load_input(p) for p in paths], ignore_index=True) if paths else pd.DataFrame()


def clean_data(raw: pd.DataFrame, reference_year: int | None = None) -> pd.DataFrame:
    df = raw.copy()
    df["价格_万元"] = df["价格"].map(parse_price)
    df["里程_万公里"] = df["公里数"].map(parse_mileage)
    df["上牌年"] = df["上牌时间"].map(extract_registration_year)
    year = reference_year or pd.Timestamp.now().year
    df["车龄_年"] = year - pd.to_numeric(df["上牌年"], errors="coerce")
    # Conservative plausibility filters: positive prices, nonnegative mileage,
    # registration years 1980..current year, and ages 0..50.
    current = pd.Timestamp.now().year
    valid = (df["价格_万元"].between(0.1, 1000)) & (df["里程_万公里"].between(0, 100)) & \
            (df["上牌年"].between(1980, current)) & (df["车龄_年"].between(0, 50))
    return df.loc[valid].drop_duplicates(subset=["品牌", "车型", "价格", "公里数", "上牌时间"]).reset_index(drop=True)


def _set_font() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _save_scatter(df: pd.DataFrame, x: str, xlabel: str, path: Path, title: str) -> float:
    corr = df[[x, "价格_万元"]].corr().iloc[0, 1] if len(df) > 1 else np.nan
    fig, ax = plt.subplots(figsize=(8, 5))
    for brand, group in df.groupby("品牌"):
        ax.scatter(group[x], group["价格_万元"], alpha=.65, s=24, label=brand)
    ax.set(title=f"{title}（Pearson r={corr:.4f}）", xlabel=xlabel, ylabel="价格（万元）")
    if df["品牌"].nunique() <= 10: ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)
    return float(corr) if pd.notna(corr) else np.nan


def regression(df: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    work = df[["价格_万元", "车龄_年", "里程_万公里", "品牌"]].dropna()
    if len(work) < 4 or work["品牌"].nunique() < 1:
        return pd.DataFrame(columns=["变量", "系数"]), np.nan
    dummies = pd.get_dummies(work["品牌"], prefix="品牌", drop_first=True, dtype=float)
    X = pd.concat([work[["车龄_年", "里程_万公里"]], dummies], axis=1)
    X.insert(0, "截距", 1.0)
    y = work["价格_万元"].to_numpy(float)
    coef, *_ = np.linalg.lstsq(X.to_numpy(float), y, rcond=None)
    pred = X.to_numpy(float) @ coef
    ss_tot = ((y - y.mean()) ** 2).sum()
    r2 = 1 - ((y - pred) ** 2).sum() / ss_tot if ss_tot else np.nan
    return pd.DataFrame({"变量": X.columns, "系数": coef}), float(r2)


def analyze(raw: pd.DataFrame, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    _set_font()
    df = clean_data(raw)
    df.to_csv(output_dir / "cleaned_data.csv", index=False, encoding="utf-8-sig")
    summary = df.groupby("品牌")["价格_万元"].agg(样本数="size", 中位数="median", 四分位数25=lambda x: x.quantile(.25), 四分位数75=lambda x: x.quantile(.75)).reset_index()
    summary.to_csv(output_dir / "summary.csv", index=False, encoding="utf-8-sig")
    correlations = {"价格-车龄 Pearson r": _save_scatter(df, "车龄_年", "车龄（年）", output_dir / "price_age_scatter.png", "价格-车龄"),
                    "价格-里程 Pearson r": _save_scatter(df, "里程_万公里", "里程（万公里）", output_dir / "price_mileage_scatter.png", "价格-里程")}
    coefficients, r2 = regression(df)
    coefficients.to_csv(output_dir / "regression_coefficients.csv", index=False, encoding="utf-8-sig")
    with (output_dir / "model_metrics.csv").open("w", encoding="utf-8-sig") as fh:
        fh.write("指标,值\nR²," + str(r2) + "\n")
        for key, value in correlations.items(): fh.write(f"{key},{value}\n")
    return {"raw_rows": len(raw), "clean_rows": len(df), "summary": summary, "correlations": correlations, "r2": r2, "coefficients": coefficients}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, help="CSV or xlsm input")
    parser.add_argument("--crawl-dir", type=Path, help="Directory containing crawler CSVs")
    parser.add_argument("--output-dir", type=Path, default=Path("output"))
    args = parser.parse_args()
    if bool(args.input) == bool(args.crawl_dir): parser.error("specify exactly one of --input or --crawl-dir")
    raw = load_input(args.input) if args.input else load_crawl_directory(args.crawl_dir)
    result = analyze(raw, args.output_dir)
    print(f"原始条数={result['raw_rows']}，清洗后={result['clean_rows']}，R²={result['r2']}")
    print(result["summary"].to_string(index=False))


if __name__ == "__main__":
    main()
