# -*- coding: utf-8 -*-
"""교육 전 사전 점검 — 보고PPT작업의 "00_사전 점검.bat"이 부른다.

실습 폴더는 건드리지 않는다. 실습 폴더(파일 · 회사 양식 8개가 열리는지) · Claude 데스크톱 앱(설치 · 실행 · 로그인)
· PowerPoint · 본고딕 글꼴 · Python과 PPT 실습 부품(python-pptx · openpyxl) · 크롬/엣지 · 인터넷 연결을 본다.
없는 프로그램은 그 줄의 "설치 시작"(Install-Tools.cmd) · "글꼴 설치"(Install-Font.cmd)나 공식 내려받기 링크로 안내한다.
결과는 화면과 "사전 점검 결과.txt"(보고PPT작업 바로 아래)에 남긴다.
--gui 를 붙이면 점검 창(Ready-Check.ps1)이 읽는 줄(@@ JSON)을 함께 찍는다. 약속 = 교안-세트 skill assets/사전점검_GUI/README.md
틀 = 03_AI를 활용한 자료수집 세트의 점검.py (Claude 앱 · Python · 인터넷 점검은 같은 방식)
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
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                        # -I 로 돌아도 같은 폴더의 공통점검.py 를 찾게
import 공통점검 as common                                             # 교안-세트 skill 틀 그대로 (고치지 않음)

ROOT = HERE.parent                                                   # 보고PPT작업
TEMPLATES = ROOT / "01_템플릿"
TEMPLATE_COUNT = 8                                                   # 그룹사 8곳 PPT 기본양식
INSTALL = HERE / "Install-Tools.cmd"                                 # 없는 것만 설치하는 창 (Python → PPT 실습 부품)
FONT_INSTALL = HERE / "Install-Font.cmd"                             # 본고딕 3종 설치 창 (세트 안 "글꼴" 폴더 → 사용자 글꼴)
FONT_DIR = HERE / "글꼴"
NO_WINDOW = 0x08000000
LAD = Path(os.environ.get("LOCALAPPDATA", ""))
APP_URL = "https://claude.com/download"                              # Claude 공식 내려받기 페이지
PY_URL = "https://www.python.org/downloads/windows/"
FONT_WEIGHTS = ("Medium", "Bold", "Normal")                          # 회사 양식이 쓰는 본고딕 굵기 (많이 쓰는 순)

lines, fails, warns = [], [], []
PLACE_NOTE = []
GUI = "--gui" in sys.argv[1:]
# 점검 창의 항목 key (준비점검_설정.json 항목과 같다). 제목 앞부분으로 고른다
KEYS = [("압축", "place"), ("폴더 위치", "place"), ("Claude 데스크톱 앱", "app"), ("Claude 앱 실행", "run"),
        ("Claude 로그인", "login"), ("PowerPoint", "ppt"), ("본고딕", "font"),
        ("Python", "python"), ("PPT 실습 부품", "lib"), ("크롬", "browser"), ("인터넷", "net")]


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


def reg_values(sub):
    """HKLM · HKCU 의 같은 키에 든 (이름, 값) 목록"""
    out = []
    try:
        import winreg
    except Exception:
        return out
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, sub) as k:
                i = 0
                while True:
                    try:
                        n, v, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    out.append((n, v))
                    i += 1
        except OSError:
            continue
    return out


def app_path(exe):
    """App Paths 에 등록된 실행 파일 경로 (없으면 None)"""
    for n, v in reg_values(rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}"):
        if n == "" and isinstance(v, str):
            p = Path(os.path.expandvars(v.strip('"')))
            if p.exists():
                return p
    return None


# ---------- 실습 폴더 ----------
def check_place():
    p = str(ROOT).lower()
    if "\\temp\\" in p or "\\appdata\\local\\temp" in p or ".zip" in p:
        say(False, "압축 풀기", f"압축 파일 안에서 실행됨 ({ROOT})",
            "zip 파일을 마우스 오른쪽 → “압축 풀기”로 바탕화면에 푼 뒤, 푼 폴더에서 다시 실행하세요")
        return False
    longest = max((len(str(f)) for f in ROOT.rglob("*")), default=0)
    if longest > 240:
        say(False, "폴더 위치", f"경로가 너무 깁니다 (가장 긴 경로 {longest}자)",
            "보고PPT작업 폴더를 바탕화면이나 C:\\ 바로 아래로 옮기세요")
        return False
    PLACE_NOTE.append(str(ROOT))
    return True


def template_ok(f: Path) -> bool:
    """PowerPoint 파일(zip 구조)이 정상으로 열리는가. 회사 문서보안(DRM)으로 잠긴 파일은 zip 으로 열리지 않는다"""
    try:
        with zipfile.ZipFile(f) as z:
            return "ppt/presentation.xml" in z.namelist()
    except Exception:
        return False


def check_files():
    """zip 을 만들 때 적어 둔 파일목록.txt 와 비교하고(공통점검.py), 회사 양식 8개가 열리는지 본다"""
    miss, has_list = common.missing_files(ROOT, HERE)
    if miss:
        more = f" 외 {len(miss) - 5}개" if len(miss) > 5 else ""
        say(False, "압축 풀기 · 실습 파일", "빠진 파일 : " + ", ".join(miss[:5]) + more,
            "처음 받은 zip을 다시 풀어 주세요")
        return
    pptx = sorted(TEMPLATES.glob("*.pptx")) if TEMPLATES.exists() else []
    if len(pptx) < TEMPLATE_COUNT:
        say(False, "압축 풀기 · 회사 양식 파일", f"01_템플릿 폴더의 회사 양식이 {len(pptx)}개뿐입니다 ({TEMPLATE_COUNT}개여야 함)",
            "처음 받은 zip을 다시 풀어 주세요")
        return
    locked = [f.name for f in pptx if not template_ok(f)]
    if locked:
        more = f" 외 {len(locked) - 3}개" if len(locked) > 3 else ""
        say(False, "압축 풀기 · 회사 양식 파일", "열 수 없는 파일 : " + ", ".join(locked[:3]) + more,
            "회사 문서보안(DRM)이 파일을 잠갔을 수 있습니다. zip을 다시 풀고, 같으면 보조강사에게 알려 주세요")
        return
    p = str(ROOT).lower()
    if "onedrive" in p or "dropbox" in p or "google drive" in p:
        say(None, "폴더 위치", f"동기화 폴더 안에 있음 ({ROOT})",
            "실습 자료가 클라우드로 함께 올라갑니다. 바탕화면이나 C:\\ 바로 아래에 다시 풀어 주세요")
        return
    if (ROOT / ".claude" / "skills" / "dk-ppt-2026").exists():
        say(None, "폴더 위치", "이미 실습한 폴더입니다 (만든 skill이 들어 있음)",
            "처음 받은 zip을 새 폴더에 다시 풀어 그 폴더로 실습하세요")
        return
    say(True, "압축 풀기 · 폴더 위치", PLACE_NOTE[0] + (" · 실습 파일" if has_list else "") + f" · 회사 양식 {len(pptx)}개 열림")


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
        "“설치 페이지 열기” → Windows용 내려받기 → 설치 파일 실행 → 설치 끝나면 교육용 계정으로 로그인",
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
    여러 곳에 있으면 앱이 지금 쓰는 곳 = 가장 최근에 고친 파일로 판정한다.
    토큰 값은 읽어서 출력하지 않고, 들어 있는지만 본다. 어느 계정(교육용 Team인지)인지는 보지 않는다"""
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
        say(True, "Claude 로그인", "로그인 기록 있음 (앱을 열면 바로 사용 가능 · 교육용 Team 계정인지는 앱 왼쪽 아래에서 확인)")
    else:
        say(None, "Claude 로그인", "로그인 기록을 찾지 못함",
            "Claude 앱을 열어 교육용 Team 계정으로 로그인한 뒤 다시 점검하세요")


# ---------- PowerPoint ----------
def check_ppt():
    exe = app_path("POWERPNT.EXE")
    if not exe:
        pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
        for base in pf:
            for g in glob.glob(str(Path(base) / "Microsoft Office" / "**" / "POWERPNT.EXE"), recursive=True):
                exe = Path(g)
                break
            if exe:
                break
    if exe:
        say(True, "PowerPoint", "설치됨")
    else:
        say(None, "PowerPoint", "설치를 찾지 못함",
            "만든 보고서를 PowerPoint로 열어 양식을 점검합니다. 회사 IT 담당에 Office 설치를 요청해 주세요")


def check_font():
    """회사 양식은 본고딕(Source Han Sans K) Medium · Bold · Normal 을 쓴다. 없으면 PowerPoint가 다른 글꼴로 바꿔 보여 줘 양식 점검이 어긋난다.
    글꼴 등록부(HKLM · HKCU ...\\Fonts)의 이름으로 본다. 없으면 "글꼴 설치"(Install-Font.cmd)로 세트 안 "글꼴" 폴더의 3종을 설치한다"""
    names = [n for n, _ in reg_values(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")]
    have = [w for w in FONT_WEIGHTS
            if any(("본고딕" in n or "Source Han Sans K" in n or "SourceHanSansK" in n) and w in n for n in names)]
    miss = [w for w in FONT_WEIGHTS if w not in have]
    title = "본고딕 글꼴(회사 양식 글꼴)"
    if not miss:
        say(True, title, "설치됨 (" + " · ".join(have) + ")")
        return
    detail = f"일부만 설치됨 (없음 : {' · '.join(miss)})" if have else "설치를 찾지 못함"
    if all((FONT_DIR / f"SourceHanSansK-{w}.otf").is_file() for w in miss):
        say(None, title, detail,
            "“글꼴 설치”를 누르면 본고딕을 바로 설치합니다 (관리자 권한 · 인터넷 필요 없음, 1분 안). "
            "PowerPoint가 열려 있으면 닫았다 다시 여세요", link=("글꼴 설치", str(FONT_INSTALL)))
    else:
        say(None, title, detail,
            "세트의 글꼴 파일이 빠졌습니다. 원본 zip을 다시 풀거나 보조강사에게 알려 주세요. 실습은 진행됩니다")


# ---------- Python ----------
def find_python():
    """PC 에 설치한 Python 3.10 이상 (AI가 PPT 파일을 만들 때 쓰는 것. 점검용으로 세트에 든 python 은 세지 않는다).
    돌려주는 값 = (버전, 실행 명령)"""
    cands = [["py", "-3"], ["python"], ["python3"]]
    cands += [[g] for g in sorted(glob.glob(str(LAD / "Programs" / "Python" / "Python3*" / "python.exe")), reverse=True)]
    code = "import sys; print(sys.version.split()[0]); raise SystemExit(0 if sys.version_info >= (3, 10) else 3)"
    for c in cands:
        try:
            r = run(c + ["-c", code], timeout=30)
        except Exception:
            continue
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip().splitlines()[-1], c
    return None, None


def check_python():
    install = ("설치 시작", str(INSTALL))
    ver, cmd = find_python()
    if ver:
        say(True, "Python 3.10 이상", f"설치됨 (버전 {ver})")
    else:
        say(None, "Python 3.10 이상", "설치를 찾지 못함",
            f"“설치 시작”을 누르면 Python과 PPT 실습 부품을 차례로 설치합니다. 자동 설치가 막히면 {PY_URL} 에서 "
            "직접 설치(첫 화면의 “Add python.exe to PATH” 체크)",
            link=install)
        say(None, "PPT 실습 부품(python-pptx · openpyxl)", "Python이 없어 확인하지 않음",
            "“설치 시작”을 누르면 Python부터 차례로 설치합니다 (처음 한 번 3~5분)", link=install)
        return False
    try:
        r = run(cmd + ["-c", "import pptx, openpyxl; print(pptx.__version__, openpyxl.__version__)"], timeout=60)
        libs = r.stdout.strip().split() if r.returncode == 0 else []
    except Exception:
        libs = []
    if len(libs) == 2:
        say(True, "PPT 실습 부품(python-pptx · openpyxl)", f"설치됨 (python-pptx {libs[0]} · openpyxl {libs[1]})")
        return True
    say(None, "PPT 실습 부품(python-pptx · openpyxl)", "설치되어 있지 않음",
        "“설치 시작”을 누르면 설치합니다 (1~2분)", link=install)
    return False


# ---------- 브라우저 ----------
def check_browser():
    """자료 수집 북마클릿을 크롬(없으면 엣지)에 등록한다. 크롬을 새로 설치하라고 하지 않는다"""
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
    chrome = app_path("chrome.exe") or next(
        (p for p in [Path(b) / "Google" / "Chrome" / "Application" / "chrome.exe" for b in pf]
         + [LAD / "Google" / "Chrome" / "Application" / "chrome.exe"] if p.exists()), None)
    edge = app_path("msedge.exe") or next(
        (p for p in [Path(b) / "Microsoft" / "Edge" / "Application" / "msedge.exe" for b in pf] if p.exists()), None)
    if chrome:
        say(True, "크롬 또는 엣지", "크롬 설치됨" + (" · 엣지도 있음" if edge else ""))
    elif edge:
        say(True, "크롬 또는 엣지", "엣지로 진행 (크롬은 새로 설치하지 않아도 됩니다)")
    else:
        say(None, "크롬 또는 엣지", "크롬 · 엣지를 찾지 못함", "자료 수집에 브라우저 북마크 기능을 씁니다. 보조강사에게 알려 주세요")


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


def check_net(lib_ok):
    """Claude · Gemini 노트북 · Google 로그인 · skill 저장소(GitHub)는 늘, 설치 주소는 PPT 실습 부품이 없을 때만 본다"""
    must = {"claude.ai": "Claude", "api.anthropic.com": "Claude", "notebook.google.com": "Gemini 노트북",
            "accounts.google.com": "Google 로그인", "github.com": "skill 저장소"}
    setup = [] if lib_ok else ["www.python.org", "pypi.org", "files.pythonhosted.org"]
    hosts = list(must) + setup
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        res = dict(zip(hosts, ex.map(reachable, hosts)))
    bad_must = [h for h in must if not res[h]]
    bad_setup = [h for h in setup if not res[h]]
    fix = "막힌 주소를 회사 IT 담당에 접속 허용 요청해 주세요"
    if bad_must:
        say(False, "인터넷 연결", "막힌 주소 : " + ", ".join(f"{h}({must[h]})" for h in bad_must) +
            (" · 설치 주소 " + ", ".join(bad_setup) if bad_setup else ""), fix)
    elif bad_setup:
        say(None, "인터넷 연결", "부품 설치 주소가 막힘 : " + ", ".join(bad_setup), fix)
    else:
        say(True, "인터넷 연결", "Claude · Gemini 노트북 · Google 로그인 · skill 저장소" + (" · 부품 설치 주소" if setup else "") + " 연결됨")


def guard(title, fn, *args, default=False):
    """점검 하나가 예상 못 한 오류로 멈춰도 그 줄은 "확인"으로 남기고 다음 점검을 이어 간다"""
    try:
        return fn(*args)
    except Exception as e:
        say(None, title, f"점검 중 오류 ({type(e).__name__})", "“다시 점검”을 눌러 보고, 그래도 같으면 보조강사에게 알려 주세요")
        return default


def main():
    print("\n  회사 양식 PPT 보고서 만들기 사전 점검을 시작합니다 (실습 폴더는 바꾸지 않습니다).\n", flush=True)
    refresh_path()
    guard("압축 풀기 · 폴더 위치", lambda: check_place() and check_files())
    app_ok = guard("Claude 데스크톱 앱", check_app)
    guard("Claude 앱 실행", check_running, app_ok)
    guard("Claude 로그인", check_login, app_ok)
    guard("PowerPoint", check_ppt)
    guard("본고딕 글꼴(회사 양식 글꼴)", check_font)
    lib_ok = guard("Python 3.10 이상", check_python)
    guard("크롬 또는 엣지", check_browser)
    guard("인터넷 연결", check_net, lib_ok)
    if fails:
        tail = f"실패 {len(fails)}개 : " + ", ".join(fails)
    elif warns:
        tail = "“확인” 항목만 안내대로 해 주세요 : " + ", ".join(warns)
    else:
        tail = "모두 통과했습니다."
    out = ["회사 양식 PPT 보고서 만들기 사전 점검 결과", f"점검 시각 : {datetime.datetime.now():%Y-%m-%d %H:%M}",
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
