# -*- coding: utf-8 -*-
"""수집된자료/*.xlsx -> 수집된자료/수집DB.db (SQLite) 적재

엑셀은 사람이 보는 화면이고, 수집 DB는 값과 「수집 DB가 그 값을 처음 본 시각(관측시각)」을 같이 쌓는다.
같은 지표·같은 기준일이라도 값이 바뀌면(사후 수정) 새 행으로 남는다. 값이 같으면 다시 넣지 않는다.
내용이 이미 적재된 파일(같은 해시)은 다시 읽지 않는다. 여러 번 돌려도 결과가 같다.

실행 (web-collecter 폴더에서):   python scripts/load_ledger.py
  - scheduled/run_job.py 가 작업이 성공하면 자동으로 부른다

읽는 파일 — 수집된자료/ 의 모든 .xlsx (이름이 ~$ · 대체_ 로 시작하는 것은 빼고). 첫 시트 머리행으로 형식을 가린다
  지표형   A열 「날짜」 + 지표별 열 (지표_로우데이터 · 수집_작업이름.xlsx). 빈 칸과 0 은 값이 아니다(미발표)
  기사형   「링크」 열이 있는 표 (수집_시황기사.xlsx 등). 링크가 같으면 한 번만
  둘 다 아니면 건너뛴다

관측시각 = 적재한 시각. 파일 이름의 날짜나 파일 수정일은 쓰지 않는다(값을 실제로 알게 된 때와 다를 수 있다).
수집 DB를 처음 만들 때 들어간 과거 값은 모두 그 첫 적재 시각으로 기록된다.
그래서 수집 DB 시작 이전 시점의 「그때 알 수 있던 값」은 수집 DB로 가릴 수 없다 — 공표 지연만큼 밀어서 쓴다.

표
  지표값(지표, 기준일, 값, 관측시각, 출처파일)    PK (지표, 기준일, 관측시각)
  지표_최신  (뷰) 지표·기준일마다 가장 늦게 관측한 값
  시황기사(링크 PK, 수집일, 매체, 게시일시, 제목, 요약, 키워드, 방향, 관측시각)
  적재파일(해시 PK, 파일, 관측시각, 결과)

「그때 알 수 있던 값」 예: 2026-12-01 시점이면
  관측시각 <= '2026-12-01T23:59:59' 인 행 중 지표·기준일마다 관측시각이 가장 늦은 행
"""
import hashlib
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "수집된자료"
DB = SRC / "수집DB.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS 지표값 (
  지표 TEXT NOT NULL, 기준일 TEXT NOT NULL, 값 REAL NOT NULL,
  관측시각 TEXT NOT NULL, 출처파일 TEXT NOT NULL,
  PRIMARY KEY (지표, 기준일, 관측시각)
);
CREATE VIEW IF NOT EXISTS 지표_최신 AS
  SELECT v.지표, v.기준일, v.값, v.관측시각, v.출처파일 FROM 지표값 v
  WHERE v.관측시각 = (SELECT MAX(관측시각) FROM 지표값 w WHERE w.지표 = v.지표 AND w.기준일 = v.기준일);
CREATE TABLE IF NOT EXISTS 시황기사 (
  링크 TEXT PRIMARY KEY, 수집일 TEXT, 매체 TEXT, 게시일시 TEXT,
  제목 TEXT, 요약 TEXT, 키워드 TEXT, 방향 TEXT, 관측시각 TEXT
);
CREATE TABLE IF NOT EXISTS 적재파일 (
  해시 TEXT PRIMARY KEY, 파일 TEXT, 관측시각 TEXT, 결과 TEXT
);
"""


def _iso(v) -> str | None:
    if v is None or v == "":
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    return s[:10] if re.match(r"\d{4}-\d{2}-\d{2}", s) else None


def _num(v) -> float | None:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        x = float(str(v).replace(",", ""))
    except ValueError:
        return None
    return None if x == 0 else x


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_indicators(con: sqlite3.Connection, path: Path, seen_at: str) -> int:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = wb.worksheets[0].iter_rows(values_only=True)
        header = next(rows, None)
        if not header or str(header[0]).strip() != "날짜":
            return 0
        names = [str(h).strip() if h else None for h in header]
        # 한 파일 안에 같은 지표·같은 날짜가 두 번 있으면 아래쪽(나중에 적은) 값을 쓴다
        latest: dict[tuple[str, str], float] = {}
        for r in rows:
            day = _iso(r[0])
            if not day:
                continue
            for name, v in zip(names[1:], r[1:]):
                x = _num(v)
                if name and x is not None:
                    latest[(name, day)] = x
        added = 0
        for (name, day), x in latest.items():
            last = con.execute(
                "SELECT 값 FROM 지표값 WHERE 지표=? AND 기준일=? ORDER BY 관측시각 DESC LIMIT 1",
                (name, day)).fetchone()
            if last and abs(last[0] - x) < 1e-9:
                continue
            con.execute("INSERT INTO 지표값 VALUES (?,?,?,?,?)", (name, day, x, seen_at, path.name))
            added += 1
        return added
    finally:
        wb.close()


def sheet_kind(path: Path) -> str | None:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        header = next(wb.worksheets[0].iter_rows(max_row=1, values_only=True), None) or ()
    finally:
        wb.close()
    names = [str(h).strip() for h in header if h is not None]
    if "링크" in names:
        return "기사"
    if names and names[0] == "날짜":
        return "지표"
    return None


def load_articles(con: sqlite3.Connection, path: Path, seen_at: str) -> int:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = wb.worksheets[0].iter_rows(values_only=True)
        header = [str(h).strip() if h else "" for h in (next(rows, None) or [])]
        col = {h: i for i, h in enumerate(header)}
        if "링크" not in col:
            return 0

        def get(r, *keys):
            for k in keys:
                if k in col and col[k] < len(r) and r[col[k]] is not None:
                    return str(r[col[k]])
            return None

        added = 0
        for r in rows:
            link = get(r, "링크")
            if not link:
                continue
            cur = con.execute(
                "INSERT OR IGNORE INTO 시황기사 VALUES (?,?,?,?,?,?,?,?,?)",
                (link, _iso(get(r, "수집일")), get(r, "매체"), get(r, "날짜", "게시일시", "발행일시"), get(r, "제목"),
                 get(r, "RSS요약", "요약"), get(r, "키워드"), get(r, "제목방향신호", "방향", "방향태그"), seen_at))
            added += cur.rowcount
        return added
    finally:
        wb.close()


def main(argv: list[str] | None = None) -> int:
    run_at = datetime.now()
    files = sorted((p for p in SRC.glob("*.xlsx") if not p.name.startswith(("~$", "대체_"))),
                   key=lambda p: p.stat().st_mtime)

    # 여러 자동화가 같은 시각에 수집 DB에 쓰면, 먼저 쓰는 쪽이 끝날 때까지 최대 30초 기다린다
    con = sqlite3.connect(DB, timeout=30, isolation_level=None)
    con.executescript(SCHEMA)
    added_v = added_a = 0
    failed, skipped = [], []
    try:
        for i, path in enumerate(files):
            # 한 번에 여러 파일을 읽어도 순서가 보이게, 파일마다 관측시각을 1밀리초씩 뒤로 민다
            seen_at = f"{run_at:%Y-%m-%dT%H:%M:%S}.{i:03d}"
            try:
                digest = _sha256(path)
                kind = sheet_kind(path)
                if kind is None:
                    skipped.append(path.name)
                    continue
                # 파일 하나를 읽고 쓰는 동안은 수집 DB를 붙잡는다 — 다른 자동화는 이 파일이 끝날 때까지 기다린다
                con.execute("BEGIN IMMEDIATE")
                if con.execute("SELECT 1 FROM 적재파일 WHERE 해시=?", (digest,)).fetchone():
                    con.execute("COMMIT")
                    continue
                loader = load_indicators if kind == "지표" else load_articles
                n = loader(con, path, seen_at)
                con.execute("INSERT INTO 적재파일 VALUES (?,?,?,?)", (digest, path.name, seen_at, f"+{n}"))
                con.execute("COMMIT")
                if loader is load_indicators:
                    added_v += n
                else:
                    added_a += n
            except Exception as exc:  # noqa: BLE001 — 파일 하나가 못 읽혀도 나머지는 쌓는다
                if con.in_transaction:
                    con.execute("ROLLBACK")
                failed.append(f"{path.name}: {type(exc).__name__}: {exc}")
        total = con.execute("SELECT COUNT(*) FROM 지표값").fetchone()[0]
        arts = con.execute("SELECT COUNT(*) FROM 시황기사").fetchone()[0]
    finally:
        con.close()

    print(f"[수집 DB] 지표값 +{added_v} (누적 {total}) · 시황기사 +{added_a} (누적 {arts}) → {DB.name}")
    for f in failed:
        print(f"[수집 DB] 읽지 못함 — {f}", file=sys.stderr)
    if skipped:
        print(f"[수집 DB] 형식이 맞지 않아 건너뜀 — {', '.join(skipped)} (지표형: 첫 열 '날짜' / 기사형: '링크' 열)")
    if failed:
        names = ", ".join(f.split(":")[0] for f in failed)
        raise RuntimeError(f"읽지 못한 파일 {len(failed)}개: {names} (나머지는 적재됨)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
