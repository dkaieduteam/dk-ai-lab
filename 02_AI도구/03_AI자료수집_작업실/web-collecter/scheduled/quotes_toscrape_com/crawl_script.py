"""무인 정기 실행 샘플 — quotes.toscrape.com 로그인 구역

크롤링 연습용 공개 사이트다. 로그인해야 명언마다 Goodreads 링크가 보이므로
'.env 로그인 → 수집 → 엑셀' 한 바퀴를 사람 없이 돌리는 예시로 쓴다.

실행 (직접):   .venv\\Scripts\\python.exe scheduled\\quotes_toscrape_com\\crawl_script.py
실행 (기록):   .venv\\Scripts\\python.exe scheduled\\run_job.py quotes_toscrape_com

무인 실행 규칙 (scripts/env_auth.py)
  - 로그인 정보는 .env 에서만 읽고, 값은 화면·로그·파일에 남기지 않는다
  - 사다리 1단(plain_session)만 쓴다. 차단·CAPTCHA·로그인 실패·robots 금지는 UnattendedStop 으로 멈춘다
  - 요청 간격·총량은 scheduled/allowlist.json 의 min_delay·max_requests 를 따른다
"""
import json
import sys
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

from env_auth import UnattendedStop, browser_login, get_credentials  # noqa: E402
from export_excel import export_to_excel  # noqa: E402
from utils import (  # noqa: E402
    RateLimiter, check_robots, detect_pii, detect_softblock, plain_session, setup_logger,
)

DOMAIN = "quotes.toscrape.com"
BASE = f"https://{DOMAIN}"
ITEM = "div.quote"
LOGGED_IN = "a[href='/logout']"
MAX_PAGES = 10
LOGIN_REQUESTS = 3   # 로그인 폼 열기 · 제출 · 이동 — 총량에서 미리 뺀다


def main() -> int:
    log = setup_logger("scheduled.quotes")
    creds, entry = get_credentials(DOMAIN)

    robots = check_robots(f"{BASE}/page/1/")
    if not robots["allowed"]:
        raise UnattendedStop(f"robots.txt 가 수집 경로를 막고 있습니다 ({robots['robots_url']})")
    delay = max(entry.min_delay, robots["crawl_delay"] or 0)
    limiter = RateLimiter(delay=delay, max_requests=entry.max_requests - LOGIN_REQUESTS)

    cookies = browser_login(creds, entry)
    log.info(f"로그인 확인 — 쿠키 이름: {', '.join(sorted(cookies)) or '(없음)'}")

    rows = []
    with plain_session() as session:
        for n in range(1, MAX_PAGES + 1):
            limiter.wait()
            page = session.get(f"{BASE}/page/{n}/", cookies=cookies)
            if n == 1:
                verdict = detect_softblock(page.html_content, status=page.status,
                                           selector_hit=bool(page.css(ITEM)), min_size=1000)
                if verdict["blocked"]:
                    raise UnattendedStop(f"차단 신호 — {verdict['verdict']}: {verdict['signals']}")
                if not page.css(LOGGED_IN):
                    raise UnattendedStop("로그인 상태가 수집 페이지에 반영되지 않았습니다")
            quotes = page.css(ITEM)
            if not quotes:
                break
            for q in quotes:
                rows.append({
                    "페이지": n,
                    "명언": q.css("span.text::text").get("").strip(),
                    "저자": q.css("small.author::text").get("").strip(),
                    "태그": ", ".join(q.css("a.tag::text").getall()),
                    "Goodreads": q.css("a[href*='goodreads']::attr(href)").get(""),
                })
            log.info(f"{n}쪽 — {len(quotes)}건")
            if not page.css("li.next a"):
                break

    if not rows:
        raise UnattendedStop("수집 0건 — 계속 시도하지 않고 멈춥니다")
    linked = sum(1 for r in rows if r["Goodreads"])
    if linked == 0:
        raise UnattendedStop("Goodreads 링크가 0건 — 로그인 구역이 보이지 않았습니다")
    for warning in detect_pii(rows):
        log.warning(f"PII 경고: {warning}")

    out = REPO / "output" / DOMAIN / f"명언_로그인_{datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "raw_data.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    export_to_excel(rows, str(out / "crawl_result.xlsx"))
    log.info(f"완료 — {len(rows)}건 (Goodreads 링크 {linked}건) · 요청 {limiter.request_count + LOGIN_REQUESTS}회 → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
