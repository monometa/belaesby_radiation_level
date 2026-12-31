import csv
import os
import ssl
from datetime import datetime

import requests
import urllib3
from bs4 import BeautifulSoup

requests.packages.urllib3.disable_warnings()
requests.packages.urllib3.util.ssl_.DEFAULT_CIPHERS += ":HIGH:!DH:!aNULL"
try:
    requests.packages.urllib3.contrib.pyopenssl.util.ssl_.DEFAULT_CIPHERS += (
        ":HIGH:!DH:!aNULL"
    )
except AttributeError:
    pass

class CustomHttpAdapter(requests.adapters.HTTPAdapter):
    # "Transport adapter" that allows us to use custom ssl_context.

    def __init__(self, ssl_context=None, **kwargs):
        self.ssl_context = ssl_context
        super().__init__(**kwargs)

    def init_poolmanager(self, connections, maxsize, block=False):
        self.poolmanager = urllib3.poolmanager.PoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            ssl_context=self.ssl_context,
        )


def get_legacy_session():
    ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    ctx.options |= 0x4  # OP_LEGACY_SERVER_CONNECT
    session = requests.session()
    session.mount("https://", CustomHttpAdapter(ctx))
    return session

url = "https://belaes.by/images/karta/SZZ.svg"
csv_columns = [
    "Белорусская АЭС",
    "Чехи",
    "Маркуны",
    "Ольховка",
    "Свирь",
    "Подольцы",
    "Гоза",
    "Ворона",
    "Вороняны",
    "Чернишки",
    "Рымдюры",
    "date",
    "time",
]
csv_file = "radiation.csv"


def fetch_record(session=None, svg_url=url):
    """Fetch and parse radiation levels from the target SVG."""
    if session is None:
        session = get_legacy_session()

    record = {}

    try:
        r = session.get(svg_url, timeout=30)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")

        id_region_tranformator = {
            "tspan5239-3-2": "Белорусская АЭС",
            "tspan5239-3": "Чехи",
            "tspan5239-1": "Маркуны",
            "tspan5239-36": "Ольховка",
            "tspan5239-0": "Свирь",
            "tspan5239": "Подольцы",
            "tspan5239-6": "Гоза",
            "tspan5239-57": "Ворона",
            "tspan5239-5": "Вороняны",
            "tspan5239-62": "Чернишки",
            "tspan5239-2": "Рымдюры",
        }

        for k, v in id_region_tranformator.items():
            radiation_level = soup.find("tspan", {"id": f"{k}"}).text.strip()
            record[v] = radiation_level

        timestamp = (
            soup.find("text", {"id": "maxTime"})
            .text.replace("  ", "")
            .split(" ")
        )
        record["date"] = timestamp[0]
        record["time"] = timestamp[1]

    except requests.exceptions.RequestException as e:
        print(f"Error while connecting... {e}")

        now = datetime.utcnow().strftime("%d.%m.%Y %H:%M")
        date, time = now.split(" ")
        record = {
            "Белорусская АЭС": "N/A",
            "Чехи": "N/A",
            "Маркуны": "N/A",
            "Ольховка": "N/A",
            "Свирь": "N/A",
            "Подольцы": "N/A",
            "Гоза": "N/A",
            "Ворона": "N/A",
            "Вороняны": "N/A",
            "Чернишки": "N/A",
            "Рымдюры": "N/A",
            "date": date,
            "time": time,
        }

    return record


def _normalize_row(record, columns):
    return tuple(
        "" if record.get(col) is None else str(record.get(col))
        for col in columns
    )


def is_duplicate_record(record, csv_path=csv_file, columns=csv_columns):
    """Return True if an identical record already exists in csv_path."""
    if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
        return False

    target = _normalize_row(record, columns)
    with open(csv_path, "r", newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        header = next(reader, None)
        if header is None:
            return False

        if header == list(columns):
            return any(tuple(row) == target for row in reader)

        col_indices = [
            header.index(col) if col in header else None for col in columns
        ]
        return any(
            tuple(
                "" if idx is None or idx >= len(row) else row[idx]
                for idx in col_indices
            )
            == target
            for row in reader
        )


def append_record(record, csv_path=csv_file, columns=csv_columns):
    """Append record to csv_path unless it already exists."""
    if is_duplicate_record(record, csv_path=csv_path, columns=columns):
        return False

    needs_header = (
        not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0
    )
    with open(csv_path, "a", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=columns)
        if needs_header:
            writer.writeheader()
        writer.writerow(record)
    return True


def main(csv_path=csv_file):
    """Fetch the latest radiation record and append it if not a duplicate."""
    record = fetch_record()
    append_record(record, csv_path=csv_path)


if __name__ == "__main__":
    main()
