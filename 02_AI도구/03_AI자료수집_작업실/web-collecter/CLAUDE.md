# 수집 지침 (web-collecter)

수집 일을 할 때 작업실 지침(상위 `CLAUDE.md`) 위에 더해진다. 부딪히면 작업실 지침의 보안·숫자·사람이 정함이 우선한다.
수집 절차는 `web-crawler` 스킬(`../.claude/skills/web-crawler/SKILL.md`)을 단계대로 따른다. 이 문서에는 그중 늘 지킬 규칙만 둔다.
경로와 명령은 이 `web-collecter` 폴더 기준이다. 설치가 안 되어 있으면 `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` (막히면 `README.md` 「에이전트용 셋업 안내」 · `AGENTS.md` 「최초 환경 셋업」).

## 1. 사이트마다 남겨 둔 수집 방법을 먼저 본다

- 정찰하기 전에 `fingerprints/<도메인>/profile.json` 과 `output/<도메인>/` 을 먼저 본다.
- 프로필이 있으면 `notes` 를 읽고 `fetcher_type`·`antibot_strategy` 를 그대로 쓰고, 정찰을 건너뛰어 수집 전략(Step 3)으로 간다. `last_used` 가 3개월을 넘었거나 사용자가 "최신 구조로"라고 하면 정찰을 더한다. 검증에 실패하면 셀렉터·엔드포인트만 다시 정찰한다.
- 수집에 성공하면 `profile.json` 을 저장·갱신한다(`notes` 를 비우지 않는다). 빠뜨리면 "파이프라인 미완료"로 보고한다.
- 수집은 `crawl_script.py` 안의 Scrapling·Playwright 로만 한다. 브라우저 도구(agent-browser·Claude in Chrome)는 정찰에만 쓴다.

<!-- BEGIN GENERATED: domain-list -->
<!-- 이 블록은 scripts/sync_domain_list.py 가 생성한다. 직접 수정하지 말 것. -->

### 알려진 도메인 (1개 profile commit됨)

`books.toscrape.com` — 이 도메인들은 정찰 없이 바로 수집 시도 가능.

<!-- END GENERATED: domain-list -->

## 2. Fetcher 선택 의사결정 트리

가벼운 것부터 올라간다. 자세한 판정과 코드는 `SKILL.md` Step 3.

1. 프로필이 있으면 그 값을 쓴다.
2. 공인 우회로(RSS·Atom · oEmbed · yt-dlp · Jina)가 있으면 그것을 쓴다.
3. **사다리 A (알리지 않고 자동)** — API 발견 → 2단 `plain_session` / 정적 HTML → 1단 `plain_get` / JS 렌더링 → 3단 `plain_dynamic`.
4. **통지 게이트** — 사다리 A로 안 되면(사이트가 막음) 멈추고 알린 뒤 사용자가 「진행 / 중단」을 고른다. '진행'이면 근거를 묻지 않고 간다.
5. **사다리 B (통지 뒤)** — 기타 WAF·단순 403 → 4단 curl_cffi 그리드 / Cloudflare → 5단 `StealthyFetcher` / Akamai·고급 WAF → 6단 Chrome CDP(4·5단 건너뜀). B 안에서 단을 올릴 때는 다시 묻지 않는다.

- 통지는 도메인마다 한 번이 아니라 이 게이트를 넘을 때마다 한 번이다. 프로필에 `consent` 기록이 있으면 알리지 않고, 프로필이 있어도 `consent` 가 없으면 알린다.
- 규모: 500건 미만은 `plain_session()` 순차 · 500건 이상은 `Spider`(`concurrent_requests=5`) · 여러 카테고리는 `Spider` 여러 세션 · 1000건 이상은 `crawldir='./crawl_data'` 로 이어 받기.

## 3. 안전 규칙

- **CAPTCHA** — 게이트에서 '진행'을 받은 뒤에는 CAPTCHA 때문에 멈추지 않는다. Cloudflare 챌린지·Turnstile 은 `StealthyFetcher(solve_cloudflare=True)` 로, 도구가 못 넘는 것(reCAPTCHA·hCaptcha 등)은 보이는 Chrome 창(`launch_chrome_cdp`)에서 사용자가 직접 풀게 하고 그 세션으로 이어 간다. 외부 CAPTCHA 풀이 서비스는 쓰지 않는다.
- **로그인** — ID/PW 는 `.env` 에만 둔다(코드·메모리·대화·다른 파일에 적지 않는다). 필요하면 `python scripts/env_auth.py check <도메인>` 으로 준비 여부만 보고 둘 중 하나로 간다.
  - A. `ready` — 코드가 `.env` 키 이름으로 로그인한다. 범위는 `scheduled/allowlist.json`: 올린 도메인 · 본인 전용 계정(`account: personal`) · 사다리 A만. 무인 실행에서 막히면 게이트로 가지 않고 `UnattendedStop` 으로 멈춘다.
  - B. `no-env` — 사용자가 브라우저에서 직접 로그인하고 쿠키만 받는다.
- **법적 위험 경고** — 저작권 침해 목적의 본문 복제(분량), 개인정보 대량 수집(성격), 명시적으로 금지된 재배포(목적)는 어느 것이 왜 걸리는지 짚어 알리고 진행 여부는 사용자가 정한다. 약관이 크롤링을 금지한다는 사실만으로는 여기 해당하지 않고 통지 게이트로 간다.
- **robots.txt** — `Disallow: /` 이거나 대상 경로를 막으면 진행 여부를 묻는다.
- **개인정보** — 수집 결과에 전화번호·주민번호·이메일 등이 섞이면 `detect_pii(data)` 로 경고하고 보고한다.
- **0건** — 수집이 0건이면 바로 멈추고 보고한다(계속 시도하면 차단 위험).

경고와 통지는 알리는 데서 끝나고 고르는 쪽은 사용자다. 근거를 묻거나 검증하지 않는다. 이 문서는 도구의 동작을 정한다. 실행하는 AI 자신의 판단 기준은 별개다(`ACCEPTABLE_USE.md`).

## 4. 스스로 정할 것 · 물을 것

- 스스로 정한다: Fetcher 종류, 셀렉터, 페이지 넘김 방식, 데이터 정제 수준, 재시도와 단 올리기(사다리 A 안에서만).
- 묻는다: 통지 게이트, 법적 위험 경고, robots.txt 제한, 상세 페이지까지 받을지(기본은 목록만), 로그인(`ready` 가 아닐 때만 · 허용 목록 추가는 제안 후 확인), 결과가 기대와 다를 때 계속할지.

## 5. 먼저 읽을 문서

스킬 경로는 `../.claude/skills/web-crawler/` 이다.

| 작업 | 문서 |
|---|---|
| 수집 전체 단계 · 프로필 조회·저장 · 로그인 · 검증 기준 | `SKILL.md` |
| 도구 역할 · 단 올리기 · 오류별 대응 · 요청 간격 | `references/crawl-operations.md` |
| Fetcher 코드 틀 | `references/fetcher-patterns.md` |
| 안티봇(Akamai·Cloudflare·SPA 세션) | `references/antibot-strategies.md` |
| 수집 실패 진단 | `references/troubleshooting.md` |
| 출력 폴더 구조 | `references/output-layout.md` |
| 무인 정기 실행 | `scheduled/README.md` |
| Scrapling 사용법 | `scripts/scrapling_reference.md` |
