# 무인 정기 실행

사람이 앉아 있지 않아도 정해진 시각에 수집이 돌게 하는 곳이다. 수집이 끝날 때마다 AI가 작업 이름(자료 이름의 영문, 예: `usdkrw`) 폴더로 코드를 남긴다. 견본 작업 하나가 미리 들어 있다.

- `quotes_toscrape_com` — `.env` 로그인 샘플. 연습용 공개 사이트 `quotes.toscrape.com` 의 **로그인해야 보이는 구역**을 매주 모아 엑셀로 남긴다.

```
scheduled/
├── allowlist.json                 # .env 로그인을 허용한 도메인 · 요청 간격 · 총량
├── run_job.py                     # 작업 하나 실행 + 기록 (작업 스케줄러가 부르는 입구)
├── quotes_toscrape_com/
│   └── crawl_script.py            # .env 로그인 샘플
├── <작업 이름>/
│   └── crawl_script.py            # 수집이 끝날 때마다 남기는 수집 코드 (작업마다 한 폴더)
├── _보관/                          # 오래 쓰지 않아 옮겨 둔 작업 폴더 (지우지 않는다)
└── logs/                          # 실행 기록 (gitignore) · last_status.json = 작업별 마지막 결과
```

## 작업마다 자기 엑셀, 모으는 건 DB

- 작업마다 결과를 **자기 엑셀** `수집된자료/수집_자료이름.xlsx` 에 쓴다. 같은 엑셀을 여러 작업이 함께 쓰지 않는다.
- 여러 작업의 결과를 한곳에 모으는 것은 **수집 DB** `수집된자료/수집DB.db` 하나가 맡는다. DB는 여러 작업이 동시에 써도 차례를 기다려 처리된다.
- 그래도 같은 엑셀을 쓰는 작업이 생기면 실행 시각을 **최소 10분 엇갈리게** 잡는다. 엑셀은 동시에 저장하면 부딪힌다.
- 마지막 실행이 60일 넘은 작업은 사용자가 정하면 `_보관/` 으로 옮긴다. 지우지 않는다. 작업 스케줄러에 걸려 있으면 먼저 해제한다.

작업이 성공하면 `run_job.py` 가 `scripts/load_ledger.py` 를 불러 `수집된자료/수집DB.db` 에 값과 관측시각을 함께 쌓는다. 수집 DB 적재가 실패해도 수집은 성공으로 남고, 「내용」 에 실패 사유가 적힌다.

## 지키는 조건 넷

| | 조건 | 어디서 막나 |
|---|---|---|
| ① | `allowlist.json` 에 올린 도메인만 로그인한다 | `env_auth.get_credentials` → `NotAllowlisted` |
| ② | 본인 전용 계정만 (`account: "personal"`) — 여럿이 쓰는 구독 계정은 넣지 않는다 | `load_allowlist` |
| ③ | 사다리 A(1~3단)만. 차단·CAPTCHA·로그인 실패·robots 금지·0건이면 **넘어가지 않고 멈춘다** | `UnattendedStop` → 종료 코드 2 |
| ④ | ID/PW 는 `.env` 한 곳에만. 화면·로그·파일에 값을 남기지 않는다. AI 는 `.env` 를 열지 않는다 | `.gitignore` · `Credentials` 가림 |

사람이 있으면 「계속할까요?」 를 물을 자리에서, 무인 실행은 **멈추는 것이 기본값**이다. 기록을 남기고 다음에 사람이 앉았을 때 판단한다.

## 처음 한 번

1. 환경 셋업 — 루트 `README.md` 「처음 설치하기」 (`scripts\setup.ps1`)
2. `.env` 를 메모장으로 열고 **직접** 값을 채운다
   ```
   QUOTES_TOSCRAPE_COM_ID=아무값
   QUOTES_TOSCRAPE_COM_PW=아무값
   ```
   연습용 사이트라 아무 값이나 로그인된다. 실제 사이트 값을 AI 에게 불러 주지 않는다.
3. 손으로 한 번 돌려 본다
   ```powershell
   .venv\Scripts\python.exe scheduled\run_job.py quotes_toscrape_com
   ```
   `output\quotes.toscrape.com\명언_로그인_<시각>\crawl_result.xlsx` 가 생기고 `Goodreads` 열이 채워져 있으면 성공이다.

| 종료 코드 | 뜻 | 할 일 |
|---|---|---|
| 0 | 성공 | — |
| 2 | 중단 — 차단·로그인 실패·`.env` 키 없음 등 | `scheduled\logs\last_status.json` 의 「내용」 을 읽는다. **같은 작업을 바로 다시 돌리지 않는다** |
| 1 | 그 밖의 오류 — 사이트 구조 변경 등 | 해당 `.log` 를 열고 Claude Code 에 "이거 왜 실패했어?" |

## 어디에 걸어 두나 — 세 곳

|  | **ⓐ Windows 작업 스케줄러** | **ⓑ Claude 로컬 루틴** | **ⓒ Claude 클라우드 루틴** |
|---|---|---|---|
| 어디서 도나 | 내 PC | 내 PC (Claude 데스크톱 앱) | Anthropic 서버 |
| 매번 하는 일 | `crawl_script.py` 만 그대로 | AI 가 지시문을 읽고 매번 판단 | ⓑ와 같음 (서버에서) |
| `.env` | 읽는다 | 읽는다 | **못 읽는다** — repo 를 새로 받아 돌아서 내 PC 파일이 없다 |
| 켜 둬야 하는 것 | PC (로그인 상태) | PC + **Claude 앱** | 없음 |
| 결과 | 매번 같다 | 조금씩 다를 수 있다 | ⓑ와 같음 |
| 사이트가 바뀌면 | 멈추고 기록만 | AI 가 원인을 보고 고칠 안을 낸다 | ⓑ와 같음 |
| 사용량 | 쓰지 않는다 | 돌 때마다 | 돌 때마다 |
| 접속 위치 | 회사 PC | 회사 PC | 외부 서버 IP — 막히기 쉽다 |

**기본은 ⓐ, 깨졌을 때 손보는 건 ⓑ, ⓒ 는 로그인 자료에 쓰지 않는다.**

### ⓐ Windows 작업 스케줄러

PowerShell 창에 붙여 넣는다. `$root` 를 이 폴더 위치로, `usdkrw` 를 걸 작업 이름(`scheduled/` 아래 폴더 이름)으로 바꾼다.

```powershell
$root = "D:\AI자료수집_작업실\web-collecter"     # ← 작업실 안 web-collecter 폴더 위치
$action  = New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" `
             -Argument "scheduled\run_job.py usdkrw" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 8am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable   # 놓친 실행은 PC가 켜진 뒤 따라 돈다
Register-ScheduledTask -TaskName "AICollect_usdkrw" -Action $action -Trigger $trigger -Settings $settings `
  -Description "원/달러 환율 수집 (scheduled/README.md)"
```

| 하고 싶은 것 | 명령 |
|---|---|
| 지금 한 번 돌려 보기 | `Start-ScheduledTask -TaskName AICollect_usdkrw` |
| 마지막 결과 (0·2·1) | `(Get-ScheduledTaskInfo -TaskName AICollect_usdkrw).LastTaskResult` |
| 지우기 | `Unregister-ScheduledTask -TaskName AICollect_usdkrw -Confirm:$false` |

- `pythonw.exe` 는 검은 창 없이 돈다. 출력은 `scheduled\logs\` 에만 남는다
- 기본 설정은 **Windows 에 로그인해 있을 때만** 돈다. PC 가 꺼져 있던 시각의 실행은 `-StartWhenAvailable` 로 켜진 뒤 한 번 따라 돈다
- 등록한 뒤에는 `Start-ScheduledTask` 로 한 번 돌려 `logs\last_status.json` 에 성공 기록이 남는지 확인한다

Claude Code 에 시킬 때: **"환율 수집을 작업 스케줄러에 매주 월요일 8시로 걸어 줘"**

작업 이름은 `AICollect_` 로 시작한다. 지울 때는 Claude에게 "예약 작업 지워 줘"라고 하면 이 이름으로 이 작업실이 건 작업을 찾아 보여 주고 지운다.

### ⓑ Claude 로컬 루틴

Claude 데스크톱 앱 → **Code** → **Routines** → **New routine** → **Local** 을 고르고 아래처럼 채운다.

| 칸 | 값 |
|---|---|
| 폴더 | 작업실 폴더 (`AI자료수집_작업실`) |
| 일정 | Weekly · 월요일 8시 (ⓐ 와 겹치지 않게 둘 중 하나만) |
| 지시문 | 아래 블록 |

```
web-collecter 폴더로 이동해서 scheduled/run_job.py usdkrw 를 web-collecter/.venv 의 python 으로 실행해.

- 종료 코드 0 이면 web-collecter/scheduled/logs/last_status.json 과 결과 엑셀 행 수를 한 줄로 보고해.
- 2(중단)이면 다시 실행하지 말고, 「내용」 을 한 줄로 옮겨 보고해. 차단·CAPTCHA·로그인 실패는 고치려 하지 마.
- 1(오류)이면 기록을 읽고 원인을 찾아. 사이트 구조가 바뀐 것이면 crawl_script.py 고칠 안을
  보여 주되 파일은 고치지 마.
- .env 는 열지 말고, 값을 묻거나 출력하지 마.
```

- 앱이 켜져 있고 PC 가 깨어 있어야 돈다. 잠든 사이 놓친 실행은 깨어난 뒤 한 번 따라잡는다
- 지시문이 "보고만" 이라 파일을 고치지 않는다. 고칠지는 보고를 본 사람이 정한다

### ⓒ Claude 클라우드 루틴 — 이 샘플에는 쓰지 않는다

`/schedule` 로 거는 루틴은 Anthropic 서버에서 repo 를 새로 받아 돈다. `.env` 는 commit 하지 않으므로 서버에는 없고,
접속도 회사 PC 가 아니라 외부 서버에서 나간다. 로그인 없는 공개 자료를 모으는 작업에만 쓴다.

## 새 사이트를 무인 실행으로 만들 때

`.claude/skills/web-crawler/SKILL.md` Step 2-A 「예외 — 무인 정기 실행」 을 따른다. 요약:
사람이 있을 때 한 번 수집해 **사다리 몇 단인지** 확인 → 4단 이상이면 만들지 않음 → 본인 전용 계정 확인 →
`allowlist.json` 에 추가 → `.env` 는 사용자가 직접 채움 → `scheduled/<도메인>/crawl_script.py` 작성(이 샘플이 견본).
