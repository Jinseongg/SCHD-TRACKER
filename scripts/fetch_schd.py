import csv, io, json, urllib.error, urllib.request
from datetime import date, timedelta
from pathlib import Path

BASE = ("https://www.schwabassetmanagement.com/sites/g/files/eyrktu361/"
        "files/product_files/SCHD/SCHD_FundHoldings_{d}.CSV")
OUT = Path("snapshots.json")
LOOKBACK_DAYS = 10  # 오늘부터 며칠 전까지 거슬러 올라가며 찾을지


def fetch_latest():
    """오늘부터 하루씩 거슬러 올라가며 파일이 있는 가장 최근 날짜를 찾는다."""
    tried = []
    for i in range(LOOKBACK_DAYS + 1):
        d = date.today() - timedelta(days=i)
        req = urllib.request.Request(
            BASE.format(d=d.isoformat()),
            headers={"User-Agent": "Mozilla/5.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8-sig", errors="replace")
        except urllib.error.HTTPError as e:
            tried.append(f"{d} -> HTTP {e.code}")
            continue
        except urllib.error.URLError as e:
            tried.append(f"{d} -> {e.reason}")
            continue
        if text.startswith("As-Of-Date"):
            print(f"파일 발견: {d}")
            return text
        tried.append(f"{d} -> CSV 형식이 아님")
    raise SystemExit("파일을 찾지 못했습니다.\n" + "\n".join(tried))


def parse(text):
    snaps, names, sectors, asof = {}, {}, {}, None
    for row in csv.DictReader(io.StringIO(text)):
        t = (row.get("Symbol") or "").strip()
        sector = (row.get("Sector") or "").strip()
        if not t or not sector:  # 현금, 선물, 하단 안내문 제외
            continue
        try:
            w = float(row["Percent of Assets"])
        except (KeyError, TypeError, ValueError):
            continue
        if w <= 0:
            continue
