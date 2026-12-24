# -*- coding: utf-8 -*-
"""사전 점검 공통 기능 — 과정마다 고치지 않고 그대로 복사한다 (교안-세트 skill assets/사전점검_GUI).

- 빠진 파일 : zip 을 만들 때(build_배포zip.py) 세트에 실제로 든 파일을 "파일목록.txt"에 적어 두고, 점검은 그 목록만 본다.
  공개본 · 전체본 어느 쪽이든 점검 스크립트를 손으로 고칠 일이 없다.
"""
from pathlib import Path

LIST_NAME = "파일목록.txt"


def missing_files(root: Path, here: Path):
    """(빠진 파일 목록, 목록 파일이 있는가). 목록은 세트 폴더 기준 상대경로 한 줄에 하나"""
    lst = here / LIST_NAME
    if not lst.exists():
        return [], False
    want = [l.strip() for l in lst.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    return [w for w in want if not (root / w).exists()], True
