# -*- coding: utf-8 -*-
"""교육 전 사전 점검 — AI자료수집_작업실의 "00_사전 점검.bat"이 부른다.

실습 폴더는 건드리지 않는다. 작업실 파일 · Claude 데스크톱 앱(설치 · 실행 · 로그인) · 수집 도구(Python · Node.js ·
web-crawler 환경) · 인터넷 연결을 본다. 없는 프로그램은 그 줄의 "설치 시작"(Install-Tools.cmd)이나 공식 내려받기 링크로 안내한다.
결과는 화면과 "사전 점검 결과.txt"(AI자료수집_작업실 바로 아래)에 남긴다.
--gui 를 붙이면 점검 창(Ready-Check.ps1)이 읽는 줄(@@ JSON)을 함께 찍는다. 약속 = 교안-세트 skill assets/사전점검_GUI/README.md
"""
import concurrent.futures
import datetime
import glob
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                        # -I 로 돌아도 같은 폴더의 공통점검.py 를 찾게
import 공통점검 as common                                             # 교안-세트 skill 틀 그대로 (고치지 않음)

ROOT = HERE.parent                                                   # AI자료수집_작업실
WC = ROOT / "web-collecter"
VENV_PY = WC / ".venv" / "Scripts" / "python.exe"
INSTALL = HERE / "Install-Tools.cmd"                                 # 없는 것만 차례로 설치하는 창 (Python → Node.js → 수집 도구)
NO_WINDOW = 0x08000000
LAD = Path(os.environ.get("LOCALAPPDATA", ""))
APP_URL = "https://claude.com/download"                              # Claude 공식 내려받기 페이지
PY_URL = "https://www.python.org/downloads/windows/"
NODE_URL = "https://nodejs.org/ko/download"

lines, fails, warns = [], [], []
PLACE_NOTE = []
GUI = "--gui" in sys.argv[1:]
# 점검 창의 항목 key (준비점검_설정.json 항목과 같다). 제목 앞부분으로 고른다
KEYS = [("압축", "place"), ("폴더 위치", "place"), ("Claude 데스크톱 앱", "app"), ("Claude 앱 실행", "run"),
        ("Claude 로그인", "login"), ("Python", "python"), ("Node.js", "node"), ("수집 도구", "tools"), ("인터넷", "net")]


def gui(**m):
    if GUI:
        print("@@ " + json.dumps(m, ensure_ascii=False), flush=True)


def say(ok, title, detail="", fix="", link=None):
    """link = (보일 글자, 주소 또는 세트 안 파일). 점검 창은 그 줄 오른쪽에 누르면 열리는 링크로, 결과 파일은 한 줄로 남긴다"""
    mark = {True: "통과", False: "실패", None: "확인"}[ok]
    out = [f"[{mark}] {title}" + (f" — {detail}" if detail else "")]
    if fix:
        out.append(f"        → {fix}")
    if link:
        out.append(f"        → {link[0]} : {link[1]}")
    lines.extend(out)
    (fails if ok is False else warns if ok is None else []).append(title)
    for l in out:
        print(l, flush=True)
    key = next((k for w, k in KEYS if title.startswith(w)), title)
    extra = {"link": {"text": link[0], "url": link[1]}} if link else {}
    gui(key=key, s={True: "ok", False: "no", None: "warn"}[ok], d=detail, fix=fix, **extra)


def run(args, cwd=ROOT, timeout=60):
    return subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=NO_WINDOW)


def ps(cmd, timeout=60):
    try:
        return run(["powershell", "-NoProfile", "-Command", cmd], timeout=timeout).stdout
    except Exception:
        return ""


def refresh_path():
    """점검 창이 열린 뒤 설치한 프로그램도 찾게, PATH 를 레지스트리(사용자 + 시스템)에서 다시 읽는다"""
    try:
        import winreg
        parts = []
        for hive, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                          (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(hive, sub) as k:
                    parts.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
            except OSError:
                pass
        if parts:
            os.environ["PATH"] = ";".join(parts)
    except Exception:
        pass


# ---------- 작업실 ----------
def check_place():
    p = str(ROOT).lower()
    if "\\temp\\" in p or "\\appdata\\local\\temp" in p or ".zip" in p:
        say(False, "압축 풀기", f"압축 파일 안에서 실행됨 ({ROOT})",
            "zip 파일을 마우스 오른쪽 → “압축 풀기”로 D:\\ 바로 아래에 푼 뒤, 푼 폴더에서 다시 실행하세요")
        return False
    longest = max((len(str(f)) for f in ROOT.rglob("*")), default=0)
    if longest > 240:
        say(False, "폴더 위치", f"경로가 너무 깁니다 (가장 긴 경로 {longest}자)",
            "AI자료수집_작업실 폴더를 D:\\ 바로 아래(D:\\AI자료수집_작업실)로 옮기세요")
        return False
    PLACE_NOTE.append(str(ROOT))
    return True


def check_files():
    """zip 을 만들 때 적어 둔 파일목록.txt 와 비교한다 (공통점검.py)"""
    miss, has_list = common.missing_files(ROOT, HERE)
    if miss:
        more = f" 외 {len(miss) - 5}개" if len(miss) > 5 else ""
        say(False, "압축 풀기 · 실습 파일", "빠진 파일 : " + ", ".join(miss[:5]) + more,
            "처음 받은 zip을 다시 풀어 주세요")
        return
    p = str(ROOT).lower()
    if "onedrive" in p or "dropbox" in p or "google drive" in p:
        say(None, "폴더 위치", f"동기화 폴더 안에 있음 ({ROOT})",
            "인증키 · 수집 자료가 함께 올라갑니다. D:\\AI자료수집_작업실 에 다시 풀어 주세요")
        return
    say(True, "압축 풀기 · 폴더 위치", PLACE_NOTE[0] + (" · 실습 파일 확인" if has_list else ""))


# ---------- Claude ----------
def check_app():
    """Claude 데스크톱 앱 본체(Microsoft Store 패키지 Claude 또는 설치 파일 버전)가 있을 때만 설치됨으로 본다.
    Claude Code CLI(%USERPROFILE%\\.local\\bin\\claude.exe)는 데스크톱 앱이 아니므로 세지 않는다"""
    pkg = ps("Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Ok' } | "
             "Select-Object -First 1 -ExpandProperty Version").strip()
    exe = next((e for e in (LAD / "AnthropicClaude" / "claude.exe", LAD / "Programs" / "Claude" / "Claude.exe") if e.exists()), None)
    if pkg or exe:
        say(True, "Claude 데스크톱 앱", "설치됨" + (f" (버전 {pkg})" if pkg else ""))
        return True
    say(None, "Claude 데스크톱 앱", "설치를 찾지 못함",
        "“설치 페이지 열기” → Windows용 내려받기 → 설치 파일 실행 → 설치 끝나면 로그인",
        link=("설치 페이지 열기", APP_URL))
    return False


def check_running(app_ok):
    if not app_ok:
        say(None, "Claude 앱 실행", "앱이 없어 확인하지 않음", "Claude 데스크톱 앱을 설치한 뒤 다시 점검하세요")
        return
    n = ps("@(Get-Process -Name claude -ErrorAction SilentlyContinue | Where-Object { $_.Path -and "
           "($_.Path -like '*\\WindowsApps\\Claude_*' -or $_.Path -like '*\\AnthropicClaude\\*' -or $_.Path -like '*\\Programs\\Claude\\*') }).Count").strip()
    if n.isdigit() and int(n) > 0:
        say(True, "Claude 앱 실행", "실행 중")
    else:
        say(None, "Claude 앱 실행", "실행되어 있지 않음",
            "시작 메뉴에서 Claude 앱을 열어 두고 “다시 점검”을 누르세요")


def check_login(app_ok):
    """앱이 로그인하면 config.json 에 로그인 토큰 캐시(oauth:tokenCache…)를 둔다.
    config.json 위치는 설치 방식 · 버전마다 다르다:
      %APPDATA%\\Claude · Packages\\Claude_*\\LocalCache\\Roaming\\Claude · %LOCALAPPDATA%\\Claude-Data\\claude_*
    여러 곳에 있으면 앱이 지금 쓰는 곳 = 가장 최근에 고친 파일로 판정한다(옮기기 전 옛 파일이 남아 있을 수 있음).
    토큰 값은 읽어서 출력하지 않고, 들어 있는지만 본다"""
    if not app_ok:
        say(None, "Claude 로그인", "앱이 없어 확인하지 않음", "Claude 데스크톱 앱을 설치하고 로그인한 뒤 다시 점검하세요")
        return
    cands = [Path(os.environ.get("APPDATA", "")) / "Claude" / "config.json"]
    cands += [Path(p) for p in glob.glob(str(LAD / "Packages" / "Claude_*" / "LocalCache" / "Roaming" / "Claude" / "config.json"))]
    cands += [Path(p) for p in glob.glob(str(LAD / "Claude-Data" / "*" / "config.json"))]
    found = []
    for c in cands:
        try:
            found.append((c.stat().st_mtime, c))
        except OSError:
            continue
    logged = False
    for _, c in sorted(found, key=lambda t: t[0], reverse=True)[:1]:
        try:
            d = json.loads(c.read_text(encoding="utf-8"))
        except Exception:
            continue
        logged = isinstance(d, dict) and any(
            k.startswith("oauth:tokenCache") and isinstance(v, str) and len(v) > 20 for k, v in d.items())
    if logged:
        say(True, "Claude 로그인", "로그인됨")
    else:
        say(None, "Claude 로그인", "로그인 기록을 찾지 못함",
            "Claude 앱을 열어 실습할 계정으로 로그인한 뒤 다시 점검하세요")


# ---------- 수집 도구 ----------
def find_python():
    """PC 에 설치한 Python 3.10 이상 (수집 도구가 쓰는 것. 점검용으로 세트에 든 python 은 세지 않는다)"""
    cands = [["py", "-3"], ["python"], ["python3"]]
    cands += [[g] for g in sorted(glob.glob(str(LAD / "Programs" / "Python" / "Python3*" / "python.exe")), reverse=True)]
    code = "import sys; print(sys.version.split()[0]); raise SystemExit(0 if sys.version_info >= (3, 10) else 3)"
    for c in cands:
        try:
            r = run(c + ["-c", code], timeout=30)
        except Exception:
            continue
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().splitlines()[-1]
    return None


def find_node():
    for c in (["node"], [LAD / "Programs" / "nodejs" / "node.exe"],
              [Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "nodejs" / "node.exe"]):
        try:
            r = run(c + ["--version"], timeout=30)
            if r.returncode == 0:
                return r.stdout.strip()
        except Exception:
            continue
    return None


def check_tools():
    install = ("설치 시작", str(INSTALL))
    py = find_python()
    if py:
        say(True, "Python 3.10 이상", f"설치됨 (버전 {py})")
    else:
        say(None, "Python 3.10 이상", "설치를 찾지 못함",
            f"“설치 시작”을 누르면 Python · Node.js · 수집 도구를 차례로 설치합니다. 자동 설치가 막히면 {PY_URL} 에서 직접 설치",
            link=install)
    node = find_node()
    if node:
        say(True, "Node.js", f"설치됨 (버전 {node})")
    else:
        say(None, "Node.js", "설치를 찾지 못함",
            f"“설치 시작”으로 관리자 권한 없이 설치합니다. 자동 설치가 막히면 {NODE_URL} 에서 직접 설치",
            link=install)
    core = False
    if VENV_PY.exists():
        try:
            r = run([VENV_PY, "-c", "import scrapling.fetchers, openpyxl, playwright"], cwd=WC, timeout=90)
            core = r.returncode == 0 and bool(glob.glob(str(LAD / "ms-playwright" / "chromium*")))
        except Exception:
            core = False
    ab = False
    for c in (["agent-browser.cmd", "--version"], ["agent-browser", "--version"]):
        try:
            if run(c, timeout=60).returncode == 0:
                ab = True
                break
        except Exception:
            continue
    if core and ab:
        say(True, "수집 도구(web-crawler) 환경 구성", "수집 패키지 · 브라우저 · agent-browser 모두 설치됨")
    elif core:
        say(None, "수집 도구(web-crawler) 환경 구성", "당일 실습은 됩니다. 처음 보는 사이트를 살펴보는 agent-browser만 없음",
            "“설치 시작”을 누르면 마저 설치합니다", link=install)
    elif not py:
        say(None, "수집 도구(web-crawler) 환경 구성", "Python이 없어 설치하지 못함",
            "“설치 시작”을 누르면 Python부터 차례로 설치합니다 (처음 한 번 10~15분)", link=install)
    else:
        say(None, "수집 도구(web-crawler) 환경 구성", "처음 받은 작업실에는 없습니다",
            "“설치 시작”을 누르면 수집 패키지 · 브라우저 · agent-browser를 설치합니다 (처음 한 번 10~15분)", link=install)
    return core and ab


# ---------- 인터넷 ----------
def reachable(host):
    req = urllib.request.Request(f"https://{host}/", method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    try:
        urllib.request.urlopen(req, timeout=8).close()
        return True
    except urllib.error.HTTPError:
        return True                                                  # 응답이 왔으면 연결은 된다 (403 · 405 등)
    except Exception:
        return False


def check_net(tools_ok):
    """Claude 주소는 늘, 설치 주소는 수집 도구가 아직 다 안 깔렸을 때만 본다. 실습 사이트는 막혀도 대체 파일로 진행하므로 보지 않는다"""
    must = ["claude.ai", "api.anthropic.com"]
    setup = [] if tools_ok else ["www.python.org", "pypi.org", "files.pythonhosted.org", "nodejs.org", "registry.npmjs.org"]
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        res = dict(zip(must + setup, ex.map(reachable, must + setup)))
    bad_must = [h for h in must if not res[h]]
    bad_setup = [h for h in setup if not res[h]]
    fix = "막힌 주소를 회사 IT 담당에 접속 허용 요청해 주세요"
    if bad_must:
        say(False, "인터넷 연결", "Claude 주소가 막힘 : " + ", ".join(bad_must + bad_setup), fix)
    elif bad_setup:
        say(None, "인터넷 연결", "도구 설치 주소가 막힘 : " + ", ".join(bad_setup), fix)
    else:
        say(True, "인터넷 연결", "Claude" + (" · 도구 설치 주소" if setup else "") + " 연결됨")


def guard(title, fn, *args, default=False):
    """점검 하나가 예상 못 한 오류로 멈춰도 그 줄은 "확인"으로 남기고 다음 점검을 이어 간다"""
    try:
        return fn(*args)
    except Exception as e:
        say(None, title, f"점검 중 오류 ({type(e).__name__})", "“다시 점검”을 눌러 보고, 그래도 같으면 보조강사에게 알려 주세요")
        return default


def main():
    print("\n  AI를 활용한 자료수집 사전 점검을 시작합니다 (실습 폴더는 바꾸지 않습니다).\n", flush=True)
    refresh_path()
    guard("압축 풀기 · 폴더 위치", lambda: check_place() and check_files())
    app_ok = guard("Claude 데스크톱 앱", check_app)
    guard("Claude 앱 실행", check_running, app_ok)
    guard("Claude 로그인", check_login, app_ok)
    tools_ok = guard("수집 도구(web-crawler) 환경 구성", check_tools)
    guard("인터넷 연결", check_net, tools_ok)
    if fails:
        tail = f"실패 {len(fails)}개 : " + ", ".join(fails)
    elif warns:
        tail = "“확인” 항목만 안내대로 해 주세요 : " + ", ".join(warns)
    else:
        tail = "모두 통과했습니다."
    out = ["AI를 활용한 자료수집 사전 점검 결과", f"점검 시각 : {datetime.datetime.now():%Y-%m-%d %H:%M}",
           f"PC : {os.environ.get('COMPUTERNAME', '')}", ""] + lines + ["", tail]
    try:
        g = json.loads((HERE / "준비점검_설정.json").read_text(encoding="utf-8")).get("교안") or {}
        if g.get("주소"):
            out += ["", f"교안 : {g.get('이름', '')} {g['주소']}".replace("  ", " ")]
    except Exception:
        pass
    try:
        (ROOT / "사전 점검 결과.txt").write_text("\r\n".join(out) + "\r\n", encoding="utf-8-sig", newline="")
        saved = "  결과를 “사전 점검 결과.txt”에 저장했습니다."
    except Exception:
        saved = ""
    gui(done=True, tail=tail, result="사전 점검 결과.txt" if saved else "")
    print("\n  " + tail + "\n" + saved + "\n")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
