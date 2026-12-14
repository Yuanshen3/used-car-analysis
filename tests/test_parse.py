import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from parse_utils import parse_mileage, parse_price, parse_registration_year_month


def test_parse_price_common_formats():
    assert parse_price("12.8万") == 12.8
    assert parse_price("￥ 10.5万元") == 10.5
    assert parse_price("面议") is None
    assert parse_price("") is None
    assert parse_price(None) is None


def test_parse_mileage_common_formats():
    assert parse_mileage("3.2万公里") == 3.2
    assert parse_mileage("12,000公里") == 1.2
    assert parse_mileage("未知") is None
    assert parse_mileage(None) is None


def test_registration_date_normalization():
    assert parse_registration_year_month("2020年6月") == "2020-06"
    assert parse_registration_year_month("2018") == "2018-01"
    assert parse_registration_year_month("未知") is None
    assert parse_registration_year_month(None) is None
