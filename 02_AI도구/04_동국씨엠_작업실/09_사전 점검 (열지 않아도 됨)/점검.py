# -*- coding: utf-8 -*-
"""교육 전 사전 점검 — 동국씨엠_작업실의 "00_사전 점검.bat"이 부른다.

실습 폴더와 PC 설정은 바꾸지 않는다. 실습 폴더(파일 · 위치) · 실습 프로그램(들어 있는 python.exe와 부품) · 회사 양식 PPT skill과 동국씨엠 양식
· 같은 이름의 예전 skill · Claude 데스크톱 앱(설치 · 실행 · 로그인) · 본고딕 3종 · PowerPoint · 인터넷(claude.ai, Gemini Notebook)을 본다.
없는 것은 그 줄의 "설치 페이지 열기" · "글꼴 설치"(Install-Font.cmd)로 안내한다. 링크 주소는 준비점검_설정.json "링크"에서 읽는다.
결과는 화면과 "사전 점검 결과.txt"(동국씨엠_작업실 바로 아래)에 남긴다.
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
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                        # -I 로 돌아도 같은 폴더의 공통점검.py 를 찾게
import 공통점검 as common                                             # 교안-세트 skill 틀 그대로 (고치지 않음)

ROOT = HERE.parent                                                   # 동국씨엠_작업실
SKILL = ROOT / ".claude" / "skills" / "dkgroup-ppt-2026"
SKILL_FILES = ["SKILL.md", "assets/dongkuk-cm.pptx", "scripts/dkppt.py", "scripts/check_deck.py"]
PRACTICE = ["CLAUDE.md", "01_보고서/업무메모.txt", "01_보고서/예비_보고개요.md", "02_품의서/품의서 만들기.bat",
            "03_출장복명/출장정산_규칙.md", "04_조별경진"]                  # 파일목록.txt 가 없을 때만 본다
PY = HERE / "python" / "python.exe"                                  # 실습 프로그램이 쓰는 휴대용 Python (PC 에 설치하지 않는다)
OLD_SKILLS = ("trip-report", "dkgroup-ppt-2026")                     # 개인 skill 폴더에 같은 이름이 있으면 그쪽이 먼저 쓰인다
FONT_INSTALL = HERE / "Install-Font.cmd"                             # 본고딕 3종 설치 창 (skill 복사본 assets/fonts → 사용자 글꼴)
FONT_DIR = SKILL / "assets" / "fonts"                                # zip 안 본고딕 3종 자리 (install_fonts.py 가 찾는 곳과 같다)
NO_WINDOW = 0x08000000
LAD = Path(os.environ.get("LOCALAPPDATA", ""))
FONT_WEIGHTS = ("Normal", "Medium", "Bold")                          # 동국씨엠 양식이 쓰는 본고딕 3종


def load_links():
    """준비점검_설정.json 의 "링크" → {key: (이름, 주소)}. 주소가 빈 것도 넣는다 (빈 주소 = 준비 중)"""
    try:
        cfg = json.loads((HERE / "준비점검_설정.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    return {str(l.get("key", "")): (str(l.get("이름") or l.get("구분") or ""), str(l.get("주소") or ""))
            for l in cfg.get("링크") or [] if isinstance(l, dict)}


LINKS = load_links()
APP_URL = LINKS.get("app", ("", ""))[1] or "https://claude.com/download"

lines, fails, warns = [], [], []
PLACE_NOTE = []
GUI = "--gui" in sys.argv[1:]
# 점검 창의 항목 key (준비점검_설정.json 항목과 같다). 제목 앞부분으로 고른다
KEYS = [("압축", "place"), ("폴더 위치", "place"), ("실습 프로그램", "program"), ("회사 양식", "skill"), ("같은 이름", "old"),
        ("Claude 데스크톱 앱", "app"), ("Claude 앱 실행", "run"), ("Claude 로그인", "login"), ("본고딕", "font"),
        ("PowerPoint", "ppt"), ("인터넷", "net")]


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
            "동국씨엠_작업실 폴더를 바탕화면이나 C:\\ 바로 아래로 옮기세요")
        return False
    PLACE_NOTE.append(str(ROOT))
    return True


def check_files():
    """zip 을 만들 때 적어 둔 파일목록.txt 와 비교한다(공통점검.py). 목록이 없으면 실습에 꼭 쓰는 파일만 본다"""
    miss, has_list = common.missing_files(ROOT, HERE)
    miss = [m for m in miss if not m.startswith(".claude/")]          # skill 은 아래 "회사 양식 PPT skill" 줄이 따로 본다
    if not has_list:
        miss = [m for m in PRACTICE if not (ROOT / m).exists()]
    if miss:
        more = f" 외 {len(miss) - 5}개" if len(miss) > 5 else ""
        say(False, "압축 풀기 · 실습 파일", "빠진 파일 : " + ", ".join(miss[:5]) + more,
            "처음 받은 zip을 다시 풀어 주세요. 그래도 같으면 보조강사에게 알려 주세요")
        return
    p = str(ROOT).lower()
    if "onedrive" in p or "dropbox" in p or "google drive" in p:
        say(None, "폴더 위치", f"동기화 폴더 안에 있음 ({ROOT})",
            "실습 자료가 클라우드로 함께 올라갑니다. C:\\ 바로 아래에 폴더를 만들어 다시 풀어 주세요")
        return
    say(True, "압축 풀기 · 폴더 위치", PLACE_NOTE[0] + " · 실습 파일" + (" (목록 대조)" if has_list else ""))


def check_program():
    """들어 있는 python.exe 가 실행되고, PPT · 엑셀 부품을 읽는가"""
    title = "실습 프로그램"
    if not PY.is_file():
        say(False, title, "python.exe 가 없음", "처음 받은 zip을 다시 풀어 주세요. 그래도 같으면 보조강사에게 알려 주세요")
        return
    code = ("print('start')\nfor m in ('pptx', 'openpyxl', 'PIL.Image', 'lxml.etree'):\n"
            "    try: __import__(m)\n    except Exception: print('no', m)\nprint('end')")
    try:
        r = run([PY, "-I", "-B", "-c", code], timeout=90)
        out = r.stdout.split("\n") if r.returncode == 0 else []
    except Exception:
        out = []
    out = [l.strip() for l in out]
    if "start" not in out or "end" not in out:
        say(False, title, "python.exe 가 실행되지 않음", "보안 프로그램이 막았을 수 있습니다. 보조강사에게 알려 주세요")
        return
    bad = [l[3:] for l in out if l.startswith("no ")]
    if bad:
        say(False, title, "읽지 못한 부품 : " + ", ".join(bad), "처음 받은 zip을 다시 풀어 주세요. 그래도 같으면 보조강사에게 알려 주세요")
        return
    say(True, title, "실행 확인 (Python을 따로 설치하지 않아도 됨)")


def pptx_ok(f: Path) -> bool:
    """PowerPoint 파일(zip 구조)이 정상으로 열리는가. 회사 문서보안(DRM)으로 잠긴 파일은 zip 으로 열리지 않는다"""
    try:
        with zipfile.ZipFile(f) as z:
            return "ppt/presentation.xml" in z.namelist()
    except Exception:
        return False


def check_skill():
    """보고서 실습에서 쓰는 skill(.claude/skills/dkgroup-ppt-2026)과 동국씨엠 양식(assets/dongkuk-cm.pptx)"""
    title = "회사 양식 PPT skill · 동국씨엠 양식"
    rel = ".claude\\skills\\dkgroup-ppt-2026"
    miss = [f for f in SKILL_FILES if not (SKILL / f).is_file()]
    if miss:
        hidden = "" if (ROOT / ".claude").exists() else " (숨김 폴더 .claude 가 통째로 없음)"
        say(False, title, f"{rel} 에 없는 파일 : " + ", ".join(miss) + hidden,
            "처음 받은 zip을 마우스 오른쪽 → “압축 풀기”(Windows 기본)로 다시 푸세요")
        return
    if not pptx_ok(SKILL / "assets" / "dongkuk-cm.pptx"):
        say(False, title, "동국씨엠 양식(dongkuk-cm.pptx)을 열 수 없음",
            "zip을 다시 풀어 주세요. 그래도 같으면 보조강사에게 알려 주세요 (문서보안 확인)")
        return
    say(True, title, f"{rel} · 동국씨엠 양식 열림")


def check_old_skills():
    """개인 skill 폴더(%USERPROFILE%\\.claude\\skills)에 실습과 같은 이름의 skill 이 있는가. 옮기거나 지우지 않고 알리기만 한다"""
    title = "같은 이름의 예전 skill"
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path(os.environ.get("USERPROFILE") or Path.home()) / ".claude") / "skills"
    found = [n for n in OLD_SKILLS if (home / n / "SKILL.md").is_file()]
    if found:
        say(None, title, f"{home} 에 있음 : " + ", ".join(found),
            "실습 skill 대신 쓰일 수 있습니다. 교육 당일 보조강사에게 알려 주세요")
    else:
        say(True, title, "없음")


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
    say(False, "Claude 데스크톱 앱", "설치를 찾지 못함",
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
    여러 곳에 있으면 앱이 지금 쓰는 곳 = 가장 최근에 고친 파일로 본다.
    토큰 값은 읽어서 출력하지 않고, 들어 있는지만 본다. 어느 계정(교육용인지)인지는 보지 않는다"""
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
        say(True, "Claude 로그인", "로그인 기록 있음 (교육용 계정인지는 앱 왼쪽 아래에서 확인)")
    else:
        say(None, "Claude 로그인", "로그인 기록을 찾지 못함",
            "Claude 앱을 열어 교육용 계정으로 로그인한 뒤 다시 점검하세요")


# ---------- PowerPoint · 글꼴 ----------
def check_font():
    """동국씨엠 양식은 본고딕(Source Han Sans K) Normal · Medium · Bold 를 쓴다. 없으면 PowerPoint가 다른 글꼴로 바꿔 보여 준다.
    글꼴 등록부(HKLM · HKCU ...\\Fonts)의 이름으로 본다. 글꼴 3종은 zip 안 skill 의 assets/fonts/ 에 들어 있고,
    없으면 "글꼴 설치"(Install-Font.cmd)로 사용자 글꼴에 설치한다"""
    names = [n for n, _ in reg_values(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")]
    have = [w for w in FONT_WEIGHTS
            if any(("본고딕" in n or "Source Han Sans K" in n or "SourceHanSansK" in n) and w in n for n in names)]
    miss = [w for w in FONT_WEIGHTS if w not in have]
    title = "본고딕 글꼴 3종"
    if not miss:
        say(True, title, "설치됨 (" + " · ".join(have) + ")")
        return
    detail = f"일부만 설치됨 (없음 : {' · '.join(miss)})" if have else "설치를 찾지 못함"
    if all((FONT_DIR / f"SourceHanSansK-{w}.otf").is_file() for w in miss):
        say(None, title, detail,
            "“글꼴 설치”를 누르세요. PowerPoint가 열려 있으면 닫았다 다시 여세요", link=("글꼴 설치", str(FONT_INSTALL)))
    else:
        say(None, title, detail,
            "zip을 다시 풀어 주세요. 글꼴이 없어도 실습은 진행됩니다")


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
            "만든 PPT를 열 때 씁니다. 회사 IT 담당에 Office 설치를 요청해 주세요")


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


def check_net():
    """Claude(claude.ai · api.anthropic.com)는 꼭 필요하다. Gemini Notebook(notebooklm.google.com)이 막히면 예비_보고개요.md 로 실습한다"""
    must, sub = ["claude.ai", "api.anthropic.com"], "notebooklm.google.com"
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = dict(zip(must + [sub], ex.map(reachable, must + [sub])))
    bad = [h for h in must if not res[h]]
    if bad:
        say(False, "인터넷 연결", "막힌 주소 : " + ", ".join(bad + ([] if res[sub] else [sub])),
            "와이파이를 확인하세요. 그래도 같으면 회사 IT 담당에 접속 허용을 요청해 주세요")
    elif not res[sub]:
        say(None, "인터넷 연결", "claude.ai 연결됨 · Gemini Notebook 주소가 막힘 : " + sub,
            "교육장 와이파이로 다시 점검하세요. 그래도 막히면 “예비_보고개요.md”로 진행합니다")
    else:
        say(True, "인터넷 연결", "claude.ai · Gemini Notebook 연결됨")


def guard(title, fn, *args, default=False):
    """점검 하나가 예상 못 한 오류로 멈춰도 그 줄은 "확인"으로 남기고 다음 점검을 이어 간다"""
    try:
        return fn(*args)
    except Exception as e:
        say(None, title, f"점검 중 오류 ({type(e).__name__})", "“다시 점검”을 눌러 보고, 그래도 같으면 보조강사에게 알려 주세요")
        return default


def main():
    name = "동국씨엠 AI 활용교육"
    print(f"\n  {name} 사전 점검을 시작합니다 (실습 폴더는 바꾸지 않습니다).\n", flush=True)
    if guard("압축 풀기 · 폴더 위치", check_place):
        guard("압축 풀기 · 폴더 위치", check_files)
    guard("실습 프로그램", check_program)
    guard("회사 양식 PPT skill · 동국씨엠 양식", check_skill)
    guard("같은 이름의 예전 skill", check_old_skills)
    app_ok = guard("Claude 데스크톱 앱", check_app)
    guard("Claude 앱 실행", check_running, app_ok)
    guard("Claude 로그인", check_login, app_ok)
    guard("본고딕 글꼴 3종", check_font)
    guard("PowerPoint", check_ppt)
    guard("인터넷 연결", check_net)
    if fails:
        tail = f"실패 {len(fails)}개 : " + ", ".join(fails)
    elif warns:
        tail = "“확인” 항목만 안내대로 해 주세요 : " + ", ".join(warns)
    else:
        tail = "모두 통과했습니다."
    out = [f"{name} 사전 점검 결과", f"점검 시각 : {datetime.datetime.now():%Y-%m-%d %H:%M}",
           f"PC : {os.environ.get('COMPUTERNAME', '')}", ""] + lines + ["", tail, "", "자료 · 내려받기"]
    out += [f"  {n} : {u or '준비 중'}" for n, u in LINKS.values()]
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
