"""scripts/env_auth.py — `.env` 로그인 (SKILL.md Step 2-A 의 A 경로)

로그인이 필요한 사이트에서 사용자가 매번 직접 로그인하지 않아도 되게, ID/PW 를 `.env` 한 곳에
두고 코드가 키 이름으로만 부른다. 대화 중 수집이든 사람이 없는 정기 실행이든 같은 길을 쓴다.
`.env` 에 키가 없거나 허용 목록 밖이면 B 경로 — 사용자가 직접 로그인하고 쿠키만 받는다.

에이전트는 값을 보지 않고 준비 여부만 확인한다:

    python scripts/env_auth.py check <도메인>     # ready | no-allowlist | no-env

세 겹으로 좁힌다.

  1) 허용 목록 — `scheduled/allowlist.json` 에 올린 도메인만 읽는다. `.env` 에 키가 있어도
     목록에 없으면 거절한다. 무엇을 자동으로 돌릴지는 사람이 파일로 정해 둔 것만이다.
  2) 사다리 A — 허용 목록의 `max_ladder` 는 3 이하만 받는다. 4단 이상은 통지 게이트를
     지나야 하는데 무인 실행에는 고를 사람이 없다. 막히면 넘어가지 않고 멈춘다(UnattendedStop).
  3) 본인 전용 계정 — `account` 는 "personal" 만 받는다. 공용 구독 계정은 여러 PC 로 복제된다.

값은 어디에도 싣지 않는다. Credentials 의 repr/str 은 가려져 있고, 오류 메시지는 키 이름만 말한다.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = REPO_ROOT / ".env"
ALLOWLIST_PATH = REPO_ROOT / "scheduled" / "allowlist.json"

MAX_UNATTENDED_LADDER = 3     # 사다리 A 의 끝. 그 위는 통지 게이트 뒤라 무인으로 못 간다
MIN_UNATTENDED_DELAY = 1.0    # 사람 한 명 수준 — 초당 1건 이하
LOGIN_KEYS = ("url", "username_selector", "password_selector", "submit_selector", "success_selector")


class NotAllowlisted(Exception):
    """허용 목록에 없는 도메인이다. `.env` 에 키가 있어도 읽지 않는다."""


class MissingCredentials(Exception):
    """`.env` 에 필요한 키가 없다. 메시지는 키 이름만 담는다."""


class UnattendedStop(Exception):
    """무인 실행 중 차단·CAPTCHA·로그인 실패·robots 금지를 만났다. 넘어가지 않고 멈춘다.

    사람이 있으면 통지 게이트에서 고를 일이지만, 무인 실행에는 고를 사람이 없다.
    그래서 '중단' 이 기본값이다. 기록을 남기고 다음 사람이 앉았을 때 판단한다.
    """


def env_prefix(domain: str) -> str:
    """quotes.toscrape.com → QUOTES_TOSCRAPE_COM"""
    return re.sub(r"[^A-Za-z0-9]", "_", domain.strip()).upper()


def read_dotenv(path: str | os.PathLike) -> dict[str, str]:
    """KEY=VALUE 줄만 읽는다. os.environ 은 건드리지 않는다(값이 하위 프로세스로 퍼지지 않게)."""
    path = Path(path)
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, sep, value = line.partition("=")
        key = key.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


@dataclass(frozen=True, repr=False)
class Credentials:
    domain: str
    username: str
    password: str

    def __repr__(self) -> str:
        return f"Credentials(domain={self.domain!r}, username=***, password=***)"

    __str__ = __repr__


@dataclass(frozen=True)
class AllowEntry:
    domain: str
    account: str
    max_ladder: int
    max_requests: int
    min_delay: float
    login: dict = field(default_factory=dict)
    note: str = ""


def _validate(raw: dict, where: str) -> AllowEntry:
    domain = str(raw.get("domain", "")).strip().lower()
    if not domain:
        raise ValueError(f"{where}: domain 이 비어 있습니다")
    if raw.get("account") != "personal":
        raise ValueError(f"{domain}: account 는 'personal' 만 허용합니다 — 공용 구독 계정은 무인 실행에 쓰지 않습니다")
    ladder = raw.get("max_ladder")
    if not isinstance(ladder, int) or not 1 <= ladder <= MAX_UNATTENDED_LADDER:
        raise ValueError(f"{domain}: max_ladder 는 1~{MAX_UNATTENDED_LADDER} 이어야 합니다 — 사다리 B 는 통지 게이트 뒤라 무인으로 가지 않습니다")
    max_requests = raw.get("max_requests")
    if not isinstance(max_requests, int) or max_requests < 1:
        raise ValueError(f"{domain}: max_requests 는 1 이상의 정수여야 합니다")
    min_delay = raw.get("min_delay")
    if not isinstance(min_delay, (int, float)) or min_delay < MIN_UNATTENDED_DELAY:
        raise ValueError(f"{domain}: min_delay 는 {MIN_UNATTENDED_DELAY}초 이상이어야 합니다")
    login = raw.get("login") or {}
    missing = [k for k in LOGIN_KEYS if not login.get(k)]
    if missing:
        raise ValueError(f"{domain}: login 에 {', '.join(missing)} 가 없습니다")
    return AllowEntry(domain, "personal", ladder, max_requests, float(min_delay), dict(login), str(raw.get("note", "")))


def load_allowlist(path: str | os.PathLike = ALLOWLIST_PATH) -> dict[str, AllowEntry]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    entries: dict[str, AllowEntry] = {}
    for i, raw in enumerate(data.get("domains", [])):
        entry = _validate(raw, f"domains[{i}]")
        if entry.domain in entries:
            raise ValueError(f"{entry.domain}: 허용 목록에 중복으로 올라 있습니다")
        entries[entry.domain] = entry
    return entries


def get_credentials(domain: str, *, env_path: str | os.PathLike = ENV_PATH,
                    allowlist_path: str | os.PathLike = ALLOWLIST_PATH,
                    environ: dict | None = None) -> tuple[Credentials, AllowEntry]:
    """허용 목록 확인 → 환경변수 → .env 순으로 ID/PW 를 찾는다."""
    domain = domain.strip().lower()
    entries = load_allowlist(allowlist_path)
    if domain not in entries:
        raise NotAllowlisted(
            f"{domain} 은 scheduled/allowlist.json 에 없습니다 — 무인 로그인은 허용 목록의 도메인만 합니다"
        )
    keys, found = _lookup(domain, env_path, environ)
    missing = [k for k, v in zip(keys, found) if not v]
    if missing:
        raise MissingCredentials(f".env 에 {', '.join(missing)} 가 비어 있습니다 (.env 에 값을 넣는다)")
    return Credentials(domain, found[0], found[1]), entries[domain]


def _lookup(domain: str, env_path, environ) -> tuple[tuple[str, str], list[str | None]]:
    environ = os.environ if environ is None else environ
    file_values = read_dotenv(env_path)
    prefix = env_prefix(domain)
    keys = (f"{prefix}_ID", f"{prefix}_PW")
    return keys, [environ.get(k) or file_values.get(k) for k in keys]


def check(domain: str, *, env_path: str | os.PathLike = ENV_PATH,
          allowlist_path: str | os.PathLike = ALLOWLIST_PATH, environ: dict | None = None) -> str:
    """값을 꺼내지 않고 `.env` 로그인 준비 상태만 돌려준다.

    ready        — 허용 목록 O · .env 키 O → A 경로(.env 로그인)
    no-allowlist — .env 키 O · 허용 목록 X → 로그인 폼을 정찰해 허용 목록 항목을 제안하고 사용자 확인 후 추가
    no-env       — .env 키 없음(빈 값 포함) → B 경로(사용자가 직접 로그인)
    """
    domain = domain.strip().lower()
    _, found = _lookup(domain, env_path, environ)
    if not all(found):
        return "no-env"
    return "ready" if domain in load_allowlist(allowlist_path) else "no-allowlist"


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=".env 로그인 준비 상태 확인 (값은 출력하지 않는다)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("domain")
    p.add_argument("--env", default=str(ENV_PATH))
    p.add_argument("--allowlist", default=str(ALLOWLIST_PATH))
    args = parser.parse_args(argv)
    status = check(args.domain, env_path=args.env, allowlist_path=args.allowlist)
    print(f"{args.domain}: {status}  (키 이름: {env_prefix(args.domain)}_ID / _PW)")
    return 0


def browser_login(creds: Credentials, entry: AllowEntry, *, timeout_ms: int = 20000) -> dict[str, str]:
    """허용 목록의 셀렉터로 로그인 폼을 채우고, 대상 도메인 쿠키만 dict 로 돌려준다.

    Playwright 를 쓴다(SKILL.md 절대 규칙 1 — Scrapling 또는 Playwright). 쿠키는 메모리에만 두고
    파일로 쓰지 않는다. 성공 셀렉터가 안 보이면 UnattendedStop — 다시 시도하지 않는다
    (로그인 실패를 반복하면 계정이 잠긴다).
    """
    from playwright.sync_api import sync_playwright  # lazy — 테스트는 playwright 를 물지 않는다

    login = entry.login
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(login["url"], timeout=timeout_ms)
            page.fill(login["username_selector"], creds.username)
            page.fill(login["password_selector"], creds.password)
            page.click(login["submit_selector"])
            try:
                page.wait_for_selector(login["success_selector"], timeout=timeout_ms)
            except Exception:
                raise UnattendedStop(f"{entry.domain}: 로그인 후 성공 표시가 보이지 않습니다 — 재시도하지 않고 멈춥니다") from None
            host = entry.domain
            return {
                c["name"]: c["value"]
                for c in page.context.cookies()
                if c.get("domain", "").lstrip(".").endswith(host.removeprefix("www."))
            }
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
