# -*- coding: utf-8 -*-
"""본고딕 3종(Normal · Medium · Bold)이 이 PC 에 있는지 보고, 없으면 사용자 글꼴로 설치한다.

    python install_fonts.py            # 확인 후 없는 것만 설치
    python install_fonts.py --check    # 확인만 (없으면 종료 코드 1)

관리자 권한 없이 현재 사용자에게만 설치한다(Windows 10 1809 이상).
설치 직후에는 열려 있는 PowerPoint 를 닫았다 다시 열어야 글꼴이 보인다.
"""
import glob
import os
import shutil
import sys

FILES = {
    "SourceHanSansK-Normal.otf": "본고딕 Normal",
    "SourceHanSansK-Medium.otf": "본고딕 Medium",
    "SourceHanSansK-Bold.otf": "본고딕 Bold",
}
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def out(msg):
    """콘솔 인코딩(cp949 등)과 무관하게 UTF-8 로 출력한다."""
    try:
        sys.stdout.buffer.write((msg + "\n").encode("utf-8"))
        sys.stdout.flush()
    except AttributeError:
        print(msg)


def source_dirs():
    dirs = [os.path.join(SKILL, "assets", "fonts")]
    env = os.environ.get("DKPPT_FONT_DIR")
    if env:
        dirs.insert(0, env)
    # 스킬에 글꼴이 없는 PC(글꼴은 git 제외)에서는 저장소 안의 원본 폴더를 찾는다.
    root = SKILL
    for _ in range(4):
        root = os.path.dirname(root)
        dirs += glob.glob(os.path.join(root, "01_curriculum", "**", "08_스킬참고자료", "1_색상및글꼴", "*"),
                          recursive=True)
    return [d for d in dirs if os.path.isdir(d)]


def find_source(fname):
    for d in source_dirs():
        p = os.path.join(d, fname)
        if os.path.isfile(p):
            return p
    return None


def installed_windows():
    import winreg
    found = {}
    win_fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    user_fonts = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            key = winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
        except OSError:
            continue
        i = 0
        while True:
            try:
                name, value, _ = winreg.EnumValue(key, i)
            except OSError:
                break
            i += 1
            base = os.path.basename(str(value)).lower()
            for f in FILES:
                if base == f.lower():
                    path = value if os.path.isabs(str(value)) else os.path.join(win_fonts, str(value))
                    if os.path.isfile(path):
                        found[f] = path
    for f in FILES:  # 등록 정보 없이 파일만 있는 경우
        for d in (win_fonts, user_fonts):
            p = os.path.join(d, f)
            if f not in found and os.path.isfile(p):
                found[f] = p
    return found


def install_windows(fname, src):
    import ctypes
    import winreg
    user_fonts = os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts")
    os.makedirs(user_fonts, exist_ok=True)
    dst = os.path.join(user_fonts, fname)
    if not os.path.isfile(dst):
        shutil.copyfile(src, dst)
    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")
    reg_name = "%s (OpenType)" % os.path.splitext(fname)[0].replace("SourceHanSansK-", "Source Han Sans K ")
    winreg.SetValueEx(key, reg_name, 0, winreg.REG_SZ, dst)
    winreg.CloseKey(key)
    ctypes.windll.gdi32.AddFontResourceW(dst)
    try:  # 실행 중인 프로그램에 글꼴 목록이 바뀌었다고 알린다
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)
    except Exception:
        pass
    return dst


def installed_other():
    home = os.path.expanduser("~")
    dirs = [os.path.join(home, "Library", "Fonts"), "/Library/Fonts",
            os.path.join(home, ".fonts"), os.path.join(home, ".local", "share", "fonts"), "/usr/share/fonts"]
    found = {}
    for d in dirs:
        for f in FILES:
            hit = glob.glob(os.path.join(d, "**", f), recursive=True)
            if hit:
                found[f] = hit[0]
    return found


def install_other(fname, src):
    home = os.path.expanduser("~")
    d = os.path.join(home, "Library", "Fonts") if sys.platform == "darwin" \
        else os.path.join(home, ".local", "share", "fonts")
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, fname)
    shutil.copyfile(src, dst)
    return dst


def main():
    check_only = "--check" in sys.argv
    win = sys.platform.startswith("win")
    found = installed_windows() if win else installed_other()
    missing = [f for f in FILES if f not in found]
    for f, name in FILES.items():
        out("[%s] %s (%s)" % ("있음" if f in found else "없음", name, f))
    if not missing:
        out("글꼴 3종이 모두 설치되어 있습니다.")
        return 0
    if check_only:
        out("없는 글꼴 %d종. --check 없이 다시 실행하면 설치합니다." % len(missing))
        return 1
    failed = 0
    for f in missing:
        src = find_source(f)
        if not src:
            out("원본 파일을 찾지 못했습니다: %s (assets/fonts 에 넣거나 DKPPT_FONT_DIR 로 폴더를 알려 주세요)" % f)
            failed += 1
            continue
        try:
            dst = install_windows(f, src) if win else install_other(f, src)
            out("설치: %s -> %s" % (FILES[f], dst))
        except Exception as e:  # noqa
            out("설치 실패: %s (%r)" % (f, e))
            failed += 1
    if failed:
        out("설치하지 못한 글꼴이 %d종 있습니다. otf 파일을 더블클릭해 직접 설치해 주세요." % failed)
        return 1
    out("설치를 마쳤습니다. PowerPoint 가 열려 있으면 닫았다 다시 여세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
