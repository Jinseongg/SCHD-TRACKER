import csv, io, json
from pathlib import Path

OUT = Path("snapshots.json")


def find_csvs():
    """저장소 안의 SCHD_FundHoldings_*.CSV 파일을 모두 찾는다 (폴더 위치는 상관없음)."""
    return sorted(
        p for p in Path(".").rglob("*")
        if p.is_file()
        and ".git" not in p.parts
        and p.name.lower().startswith("schd_fundholdings")
        and p.suffix.lower() == ".csv"
    )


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
    if not snaps or not asof:
        raise ValueError("종목 데이터를 읽지 못했습니다 (컬럼명 확인 필요)")
    return asof, snaps, names, sectors


def main():
    files = find_csvs()
    if not files:
        raise SystemExit("SCHD_FundHoldings_*.CSV 파일을 찾지 못했습니다. "
                         "data 폴더에 CSV를 올렸는지 확인하세요.")

    data = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    data.setdefault("names", {})
    data.setdefault("sectors", {})
    data.setdefault("snaps", {})

    # 월별로 가장 최신 날짜의 파일 하나만 사용
    best = {}
    for f in files:
        try:
            asof, snaps, names, sectors = parse(f.read_text("utf-8-sig", errors="replace"))
        except ValueError as e:
            print(f"건너뜀: {f} ({e})")
            continue
        print(f"읽음: {f} ({asof}, {len(snaps)}개 종목)")
        m = asof[:7]
        if m not in best or asof > best[m][0]:
            best[m] = (asof, snaps, names, sectors)

    if not best:
        raise SystemExit("읽을 수 있는 CSV가 없습니다.")

    for m, (asof, snaps, names, sectors) in best.items():
        old = [k for k in data["snaps"] if k[:7] == m]
        if old and max(old) > asof:   # 이미 더 최신 데이터가 있으면 유지
            continue
        for k in old:
            del data["snaps"][k]
        data["snaps"][asof] = snaps
        data["names"].update(names)
        data["sectors"].update(sectors)

    data["snaps"] = dict(sorted(data["snaps"].items()))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    print(f"저장 완료: 누적 {len(data['snaps'])}개월 ({', '.join(data['snaps'])})")


main()
