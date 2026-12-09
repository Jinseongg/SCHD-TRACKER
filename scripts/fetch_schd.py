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
        asof = asof or row["As-Of-Date"].strip()
        snaps[t] = round(w, 4)
        names[t] = (row.get("Name") or "").strip()
        sectors[t] = sector
    if not snaps:
        raise SystemExit("종목 데이터를 읽지 못했습니다. 컬럼명이 바뀌었는지 확인하세요.")
    return asof, snaps, names, sectors


def main():
    asof, snaps, names, sectors = parse(fetch_latest())
    if OUT.exists():
        data = json.loads(OUT.read_text("utf-8"))
    else:
        data = {}
    data.setdefault("names", {})
    data.setdefault("sectors", {})
    data.setdefault("snaps", {})

    # 월별 추적: 같은 달 데이터는 가장 최신 날짜 하나만 남긴다
    for k in [k for k in data["snaps"] if k[:7] == asof[:7]]:
        del data["snaps"][k]
    data["snaps"][asof] = snaps
    data["names"].update(names)
    data["sectors"].update(sectors)
    data["snaps"] = dict(sorted(data["snaps"].items()))

    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    print(f"{asof}: {len(snaps)}개 종목 저장 (누적 {len(data['snaps'])}개월)")


main()
