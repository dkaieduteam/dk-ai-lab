# -*- coding: utf-8 -*-
"""만든 PPT를 PowerPoint로 열어 슬라이드를 그림(PNG)으로 저장한다. 선택 단계.

    python render_preview.py 결과.pptx                 -> 결과_미리보기/슬라이드1.PNG ...
    python render_preview.py 결과.pptx --out 폴더경로

왜 필요한가: check_deck.py 는 줄바꿈을 계산으로 추정한다. 실제 화면의 넘침 · 겹침 · 빈 곳은
그림으로 봐야 확실하다. 저장된 그림을 Read 로 열어 장마다 확인한다.

어떻게 하는가: 사람이 하는 순서 그대로다. PowerPoint 창에서 F12(다른 이름으로 저장) ->
파일 형식 PNG -> 저장 -> 모든 슬라이드 -> 확인. 문서보안 프로그램이 PowerPoint 자동화(COM)를
막는 PC에서도 되도록 화면의 단추 · 입력 칸을 직접 다룬다.

주의
- Windows + PowerPoint 가 있어야 한다. 실행하는 20 ~ 30초 동안 PowerPoint 창이 앞으로 나온다.
  그동안 키보드 · 마우스를 쓰지 않는다. 실행 전에 사용자에게 알린다.
- 원본 pptx 는 바꾸지 않는다. 예상하지 못한 창(덮어쓰기 확인 등)이 뜨면 '아니요'를 누르고 멈춘다.
- 실패하면 종료 코드 1. 그때는 사용자에게 PowerPoint 에서
  [다른 이름으로 저장 -> PNG -> 모든 슬라이드]를 부탁하고 그 폴더를 받는다.
"""
from __future__ import print_function

import ctypes
import ctypes.wintypes as W
import glob
import os
import sys
import time

if os.name != "nt":
    sys.stdout.write("Windows 에서만 됩니다.\n")
    sys.exit(1)

u = ctypes.windll.user32
k = ctypes.windll.kernel32
u.SendMessageW.restype = ctypes.c_ssize_t
u.SendMessageW.argtypes = [W.HWND, W.UINT, ctypes.c_size_t, ctypes.c_void_p]
u.PostMessageW.argtypes = [W.HWND, W.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)

WM_SETTEXT, WM_COMMAND, WM_CLOSE = 0x000C, 0x0111, 0x0010
CB_GETCOUNT, CB_GETCURSEL, CB_GETLBTEXT, CB_GETLBTEXTLEN, CB_SETCURSEL = 0x0146, 0x0147, 0x0148, 0x0149, 0x014E
CBN_SELCHANGE = 1
VK_F12, VK_MENU, VK_DOWN, VK_UP, VK_TAB = 0x7B, 0x12, 0x28, 0x26, 0x09
IDOK, IDNO = 1, 7


def say(msg):
    sys.stdout.buffer.write((msg + "\n").encode("utf-8"))
    sys.stdout.flush()


def text_of(h):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 2)
    u.GetWindowTextW(h, b, n + 2)
    return b.value


def edit_text(h):
    """다른 프로세스의 입력 칸 글은 WM_GETTEXT 로 읽는다(GetWindowText 는 빈 값을 준다)."""
    b = ctypes.create_unicode_buffer(1024)
    u.SendMessageW(h, 0x000D, 1024, ctypes.cast(b, ctypes.c_void_p))
    return b.value


def class_of(h):
    b = ctypes.create_unicode_buffer(128)
    u.GetClassNameW(h, b, 128)
    return b.value


def pid_of(h):
    p = W.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def top_windows():
    out = []
    u.EnumWindows(ENUM(lambda h, _: out.append(h) or True), 0)
    return [h for h in out if u.IsWindowVisible(h)]


def children(h):
    out = []
    u.EnumChildWindows(h, ENUM(lambda c, _: out.append(c) or True), 0)
    return out


def key(vk):
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)
    time.sleep(0.12)


class _KI(ctypes.Structure):
    _fields_ = [("wVk", W.WORD), ("wScan", W.WORD), ("dwFlags", W.DWORD), ("time", W.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class _IN(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", _KI), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", W.DWORD), ("u", _U)]


def type_text(text):
    """글자를 유니코드 입력으로 친다(한/영 입력 상태와 상관없다)."""
    for ch in text:
        for flags in (0x0004, 0x0004 | 0x0002):
            i = _IN(type=1)
            i.ki = _KI(0, ord(ch), flags, 0, 0)
            u.SendInput(1, ctypes.byref(i), ctypes.sizeof(_IN))
        time.sleep(0.008)


def front(h):
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    if u.GetForegroundWindow() != h:
        u.keybd_event(VK_MENU, 0, 0, 0)       # 다른 창이 앞에 있을 때 앞으로 가져오려면 Alt 가 필요하다
        u.SetForegroundWindow(h)
        u.keybd_event(VK_MENU, 0, 2, 0)
    time.sleep(0.5)
    return u.GetForegroundWindow() == h


def wait(fn, sec, step=0.3):
    end = time.time() + sec
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(step)
    return None


def find_deck_window(name):
    """창 제목으로 PowerPoint 창을 찾는다. 확장자 숨기기가 켜진 PC는 제목이 '결과 - PowerPoint'라
    확장자를 뺀 이름(뒤에 ' - '가 붙은 것)으로도 찾는다."""
    stem = os.path.splitext(name)[0].lower()
    for h in top_windows():
        if class_of(h) != "PPTFrameClass":
            continue
        t = text_of(h).lower()
        if name.lower() in t or t.startswith(stem + " - ") or (" " + stem + " - ") in t:
            return h
    return None


def dialogs(pid):
    return [h for h in top_windows() if class_of(h) == "#32770" and pid_of(h) == pid]


def combo_items(c):
    items = []
    for i in range(u.SendMessageW(c, CB_GETCOUNT, 0, None)):
        n = u.SendMessageW(c, CB_GETLBTEXTLEN, i, None)
        if n < 0 or n > 400:
            return []
        b = ctypes.create_unicode_buffer(n + 2)
        u.SendMessageW(c, CB_GETLBTEXT, i, ctypes.cast(b, ctypes.c_void_p))
        items.append(b.value)
    return items


def find_save_dialog(pid):
    """(대화상자, 파일 형식 콤보, PNG 순번, 파일 이름 칸) 을 찾는다."""
    for d in dialogs(pid):
        kids = children(d)
        for c in kids:
            if class_of(c) != "ComboBox":
                continue
            items = combo_items(c)
            png = [i for i, t in enumerate(items) if "*.png" in t.lower()]
            if not png:
                continue
            # 파일 이름 칸 = 보이는 Edit, 컨트롤 번호 1001 (주소 표시줄의 숨은 Edit 와 구분한다)
            edits = [e for e in kids if class_of(e) == "Edit" and u.IsWindowVisible(e)
                     and u.GetDlgCtrlID(e) == 1001]
            if edits:
                return d, c, png[0], edits[0]
    return None


def buttons(d):
    return [(c, text_of(c)) for c in children(d) if class_of(c) == "Button" and u.IsWindowVisible(c)]


def press(d, btn):
    u.PostMessageW(d, WM_COMMAND, u.GetDlgCtrlID(btn) & 0xFFFF, btn)


def fail(msg, pid=None):
    say("실패: " + msg)
    if pid:
        for d in dialogs(pid):                     # 열어 둔 창을 남기지 않는다
            names = [t for _, t in buttons(d)]
            say("  남은 창 '%s' 단추 %s" % (text_of(d), names))
    say("PowerPoint 에서 [다른 이름으로 저장 -> PNG 형식 -> 모든 슬라이드]로 직접 저장한 폴더를 알려 주세요.")
    sys.exit(1)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        say(__doc__)
        return
    src = os.path.abspath(argv[0])
    if not os.path.isfile(src):
        fail("파일이 없습니다: " + src)
    stem = os.path.splitext(os.path.basename(src))[0]
    if "--out" in argv and argv.index("--out") + 1 >= len(argv):
        fail("--out 뒤에 저장할 폴더 경로를 적어 주세요.")
    out = os.path.abspath(argv[argv.index("--out") + 1]) if "--out" in argv else \
        os.path.join(os.path.dirname(src), stem + "_미리보기")
    base, n = out, 1
    while os.path.exists(out):                     # 있는 폴더는 건드리지 않고 새 이름을 쓴다
        n += 1
        out = "%s_%d" % (base, n)

    name = os.path.basename(src)
    win = find_deck_window(name)
    opened = False
    if not win:
        os.startfile(src)
        opened = True
        win = wait(lambda: find_deck_window(name), 120, 0.5)
        if not win:
            fail("PowerPoint 창이 열리지 않았습니다.")
        time.sleep(2.0)
    pid = pid_of(win)
    if dialogs(pid):
        fail("PowerPoint 에 다른 창이 이미 떠 있습니다. 닫고 다시 실행하세요.", pid)

    if not front(win):
        fail("PowerPoint 창을 앞으로 가져오지 못했습니다.")
    if u.GetForegroundWindow() != win:
        fail("다른 창이 앞에 있어 멈췄습니다.")
    key(VK_F12)
    found = wait(lambda: find_save_dialog(pid), 15)
    if not found:
        fail("'다른 이름으로 저장' 창을 찾지 못했습니다.", pid)
    dlg, combo, png, edit = found

    # 파일 형식 = PNG. 창에 메시지만 보내면 겉모습만 바뀌고 실제 형식은 그대로라, 사람처럼 키로 고른다:
    # 파일 이름 칸 클릭 -> Tab(파일 형식 칸) -> 위/아래 화살표 -> Tab(확정).
    r = W.RECT()
    u.GetWindowRect(edit, ctypes.byref(r))
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2)
    u.mouse_event(2, 0, 0, 0, 0)
    u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(0.4)
    key(VK_TAB)
    time.sleep(0.3)
    for _ in range(80):
        cur = u.SendMessageW(combo, CB_GETCURSEL, 0, None)
        if cur == png:
            break
        key(VK_DOWN if cur < png else VK_UP)
    key(VK_TAB)
    time.sleep(0.8)
    if u.SendMessageW(combo, CB_GETCURSEL, 0, None) != png or not edit_text(edit).lower().endswith(".png"):
        u.PostMessageW(dlg, WM_CLOSE, 0, 0)
        fail("파일 형식을 PNG 로 바꾸지 못했습니다(저장 창은 닫았습니다).")

    # 저장 위치는 글자를 직접 쳐서 넣는다(메시지로 넣으면 창이 예전 이름으로 저장한다).
    u.SetCursorPos((r.left + r.right) // 2, (r.top + r.bottom) // 2)
    u.mouse_event(2, 0, 0, 0, 0)
    u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(0.3)
    u.keybd_event(0x11, 0, 0, 0)
    key(0x41)                                      # Ctrl+A
    u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)
    type_text(out)
    time.sleep(0.5)
    if edit_text(edit) != out:
        u.PostMessageW(dlg, WM_CLOSE, 0, 0)
        fail("저장 위치를 입력하지 못했습니다(저장 창은 닫았습니다).")
    save = [b for b, _ in buttons(dlg) if u.GetDlgCtrlID(b) == IDOK]
    if not save:
        fail("저장 단추를 찾지 못했습니다.", pid)
    press(dlg, save[0])

    # 뒤따르는 창: '내보낼 슬라이드를 선택하세요' -> 모든 슬라이드, 완료 알림 -> 확인
    end = time.time() + 90
    chose_all = False
    done = False
    last = [0, time.time()]
    while time.time() < end:
        time.sleep(0.5)
        ds = [d for d in dialogs(pid) if d != dlg]
        if not ds:
            if done:
                break
            if chose_all:                           # 완료 알림이 안 뜨는 경우: 그림 수가 5초 동안 그대로면 끝
                cnt = len(glob.glob(os.path.join(out, "*.[pP][nN][gG]")))
                if cnt and cnt == last[0] and time.time() - last[1] > 5:
                    break
                if cnt != last[0]:
                    last = [cnt, time.time()]
            continue
        d = ds[0]
        bs = buttons(d)
        names = [t for _, t in bs]
        all_btn = [b for b, t in bs if t.replace("&", "").startswith(("모든 슬라이드", "All Slides", "Every Slide"))]
        if all_btn and not chose_all:
            press(d, all_btn[0])
            chose_all = True
            continue
        if any(u.GetDlgCtrlID(b) == IDNO for b, _ in bs):          # 덮어쓰기 등 예/아니요 질문 -> 아니요, 중단
            press(d, [b for b, _ in bs if u.GetDlgCtrlID(b) == IDNO][0])
            time.sleep(0.5)
            u.PostMessageW(dlg, WM_CLOSE, 0, 0)
            fail("예상하지 못한 확인 창이 떠서 '아니요'를 누르고 멈췄습니다: %s %s" % (text_of(d), names))
        if len(bs) == 1 and chose_all:                              # 완료 알림
            press(d, bs[0][0])
            done = True
            continue
        fail("모르는 창이 떴습니다: '%s' 단추 %s" % (text_of(d), names), pid)

    files = sorted(glob.glob(os.path.join(out, "*.[pP][nN][gG]")),
                   key=lambda p: int("".join(ch for ch in os.path.basename(p) if ch.isdigit()) or 0))
    if not files:
        fail("그림이 저장되지 않았습니다: " + out, pid)
    if opened:
        u.PostMessageW(win, WM_CLOSE, 0, 0)        # 이 스크립트가 연 창만 닫는다
    say("저장: %s (%d장)" % (out, len(files)))
    for f in files:
        say("  " + f)


if __name__ == "__main__":
    main(sys.argv[1:])
