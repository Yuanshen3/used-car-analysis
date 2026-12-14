# 二手车行情分析

## 项目背景

在保留原始脚本 `二手车行情分析.py` 和原始数据的前提下，将第一车网（so.iautos.cn）二手车行情采集、字段解析和统计分析拆分为可复用模块。现有代码复用了 `src/crawler.py`、`src/parse_utils.py` 与 `src/analysis.py`。

## 技术栈

Python、Playwright、pandas、NumPy、Matplotlib、openpyxl、pytest。爬虫默认无头模式，每品牌最多 3 页，请求间隔至少 2 秒；遇反爬限制不尝试绕过。

## 目录结构

```text
used-car-analysis/
├── README.md
├── requirements.txt
├── src/
│   ├── crawler.py
│   ├── parse_utils.py
│   └── analysis.py
├── tests/
│   └── test_parse.py
└── output/                 # 分析输出目录
```

## 安装与运行

在本目录执行：

```bash
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m pytest tests/test_parse.py -q
python src/crawler.py --max-pages 3 --headless
python src/analysis.py --crawl-dir output --output-dir output
```

分析现有 Excel 宏启用工作簿时：

```bash
python src/analysis.py --input ../第一车网.xlsm --output-dir output
```

爬取可用 `--brands` 指定品牌、`--max-pages` 调整页数（程序上限为 3），并可用 `--no-headless` 显示浏览器。分析会输出清洗数据、品牌价格统计、价格-车龄及价格-里程散点图、模型系数和指标 CSV。清洗规则为价格 0.1–1000 万元、里程 0–100 万公里、上牌年份 1980 至当前年份、车龄 0–50 年，并按品牌、车型、价格、里程和上牌时间去重。

## 数据来源与实跑结果

实跑于 2026-12-14。爬虫未实跑：当前 Python 3.14 环境未安装 Playwright/pytest/openpyxl，且沙箱临时目录权限导致 pip 安装失败，因此按预案改用项目目录已有的 `第一车网.xlsm`（转换为 `data_from_xlsm.csv` 后输入分析，原始工作簿未改动）。

- 原始数据：360 条，9 个品牌各 40 条（大众、奔驰、宝马、本田、丰田、别克、日产、凯迪拉克、福特；工作簿中无奥迪）。
- 清洗后：358 条（丰田、凯迪拉克各 39 条，其余各 40 条）。
- 解析测试：3 个测试函数全部通过（因 pytest 未安装，用直接调用测试函数的运行器执行，断言与 pytest 相同）。
- 价格-车龄 Pearson r = -0.312，价格-里程 Pearson r = -0.233，车龄越长、里程越高，价格整体越低。
- 线性回归（价格 ~ 车龄 + 里程 + 品牌虚拟变量）R² = 0.340；车龄系数约 -0.88 万元/年，里程系数约 -0.078 万元/万公里。
- 品牌价格中位数（万元）：宝马 23.49、奔驰 19.88、凯迪拉克 12.88、别克 11.98、丰田 11.20、本田 9.93、福特 8.85、大众 7.84、日产 6.98。
- 输出文件：`output/cleaned_data.csv`、`output/summary.csv`、`output/model_metrics.csv`、`output/regression_coefficients.csv`、`output/price_age_scatter.png`、`output/price_mileage_scatter.png`。

## 局限与后续

爬虫代码已就绪但尚未实跑验证：需在可运行 Playwright 的环境安装依赖后小规模爬取（每品牌最多 3 页）。若站点出现验证码、访问封禁或登录墙，应立即停止爬取并改用 `第一车网.xlsm` 分析。当前结论来自已有工作簿的 358 条清洗数据，模型结果受字段质量、缺失值和线性模型假设限制；品牌样本为每品牌约 40 条的存量数据，不代表全市场分布。
