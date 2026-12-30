import csv
from unittest.mock import MagicMock

import requests

import parse_svg_data


SAMPLE_RECORD = {
    "Белорусская АЭС": "0.07",
    "Чехи": "0.06",
    "Маркуны": "0.06",
    "Ольховка": "0.06",
    "Свирь": "0.06",
    "Подольцы": "0.07",
    "Гоза": "0.06",
    "Ворона": "0.06",
    "Вороняны": "0.07",
    "Чернишки": "0.06",
    "Рымдюры": "0.06",
    "date": "29-12-2026",
    "time": "13:30:02",
}

SAMPLE_SVG = """<svg xmlns="http://www.w3.org/2000/svg">
  <tspan id="tspan5239-3-2">0.07</tspan>
  <tspan id="tspan5239-3">0.06</tspan>
  <tspan id="tspan5239-1">0.06</tspan>
  <tspan id="tspan5239-36">0.06</tspan>
  <tspan id="tspan5239-0">0.06</tspan>
  <tspan id="tspan5239">0.07</tspan>
  <tspan id="tspan5239-6">0.06</tspan>
  <tspan id="tspan5239-57">0.06</tspan>
  <tspan id="tspan5239-5">0.07</tspan>
  <tspan id="tspan5239-62">0.06</tspan>
  <tspan id="tspan5239-2">0.06</tspan>
  <text id="maxTime">29-12-2026 13:30:02</text>
</svg>
"""


def _read_rows(csv_path):
    with open(csv_path, "r", newline="", encoding="utf-8") as csvfile:
        return list(csv.DictReader(csvfile))


def test_append_record_skips_exact_duplicate(tmp_path):
    target = tmp_path / "radiation.csv"

    assert parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is True
    assert (
        parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is False
    )

    rows = _read_rows(target)
    assert len(rows) == 1
    assert rows[0] == SAMPLE_RECORD


def test_append_record_skips_non_consecutive_duplicate(tmp_path):
    target = tmp_path / "radiation.csv"
    later_record = {**SAMPLE_RECORD, "time": "14:00:02", "Чехи": "0.07"}

    assert parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is True
    assert parse_svg_data.append_record(later_record, csv_path=target) is True
    assert (
        parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is False
    )

    rows = _read_rows(target)
    assert rows == [SAMPLE_RECORD, later_record]


def test_append_record_allows_same_values_with_new_timestamp(tmp_path):
    target = tmp_path / "radiation.csv"
    next_record = {**SAMPLE_RECORD, "time": "14:00:02"}

    assert parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is True
    assert parse_svg_data.append_record(next_record, csv_path=target) is True

    rows = _read_rows(target)
    assert rows == [SAMPLE_RECORD, next_record]


def test_append_record_handles_empty_existing_file(tmp_path):
    target = tmp_path / "radiation.csv"
    target.write_text("", encoding="utf-8")

    assert parse_svg_data.append_record(SAMPLE_RECORD, csv_path=target) is True

    rows = _read_rows(target)
    assert rows == [SAMPLE_RECORD]


def test_is_duplicate_record_with_reordered_columns(tmp_path):
    target = tmp_path / "radiation.csv"
    reordered_cols = list(reversed(parse_svg_data.csv_columns))
    with open(target, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=reordered_cols)
        writer.writeheader()
        writer.writerow(SAMPLE_RECORD)

    assert (
        parse_svg_data.is_duplicate_record(SAMPLE_RECORD, csv_path=target)
        is True
    )
    different = {**SAMPLE_RECORD, "time": "14:00:02"}
    assert (
        parse_svg_data.is_duplicate_record(different, csv_path=target) is False
    )


def test_main_skips_duplicate_svg_snapshot(tmp_path, monkeypatch):
    target = tmp_path / "radiation.csv"
    response = MagicMock()
    response.text = SAMPLE_SVG
    response.raise_for_status.return_value = None
    session = MagicMock()
    session.get.return_value = response
    monkeypatch.setattr(parse_svg_data, "get_legacy_session", lambda: session)

    parse_svg_data.main(csv_path=target)
    parse_svg_data.main(csv_path=target)

    rows = _read_rows(target)
    assert rows == [SAMPLE_RECORD]


def test_main_fallback_skips_duplicate_na_record(tmp_path, monkeypatch):
    target = tmp_path / "radiation.csv"
    session = MagicMock()
    session.get.side_effect = requests.exceptions.RequestException("timeout")
    monkeypatch.setattr(parse_svg_data, "get_legacy_session", lambda: session)

    class FixedDateTime:
        @classmethod
        def utcnow(cls):
            from datetime import datetime

            return datetime(2026, 12, 30, 12, 0)

    monkeypatch.setattr(parse_svg_data, "datetime", FixedDateTime)

    parse_svg_data.main(csv_path=target)
    parse_svg_data.main(csv_path=target)

    rows = _read_rows(target)
    assert len(rows) == 1
    assert rows[0]["Белорусская АЭС"] == "N/A"
    assert rows[0]["date"] == "30.12.2026"
    assert rows[0]["time"] == "12:00"
