# -*- coding: utf-8 -*-
"""만든 PPT 가 양식 규칙을 지켰는지 점검한다. (빌더로 만들지 않은 파일도 볼 수 있다)

    python check_deck.py out.pptx            # 사람이 읽는 보고
    python check_deck.py out.pptx --json     # 기계가 읽는 보고

보는 것
  색     슬라이드에 직접 쓴 색이 가이드라인 13색(+흰색) 안인지
  글꼴   본고딕 Normal · Medium · Bold 만 썼는지, 가짜 굵게(b=1)가 없는지
  크기   직접 그린 요소의 글자 크기가 홀수인지 / 양식 개체 틀의 크기를 바꾸지 않았는지
  배치   내지 본문 영역을 벗어났는지, 넘치는 글상자 · 표 칸이 없는지, 빈 곳이 너무 많지 않은지
  양식   회사 양식의 레이아웃만 썼는지, 로고가 아닌 그림이 들어갔는지, 비어 있는 개체 틀
종료 코드: 오류가 있으면 1, 없으면 0 (경고만 있으면 0).
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dkppt import (BODY_BOTTOM, BODY_TOP_ACTION, BODY_TOP_PLAIN, BODY_W, COVER_LAYOUTS, FONTS,  # noqa: E402
                   LAYOUT_ACTION, LAYOUT_CONTENTS, LAYOUT_PLAIN, MARGIN_L, PALETTE, PT_CM, est_lines,
                   geom_text_box)
from pptx import Presentation  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE_TYPE  # noqa: E402
from pptx.util import Emu  # noqa: E402

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P_ = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
ALLOWED = set(PALETTE.values())
ALLOWED_FONTS = set(FONTS.values())
THEME_FONT_REFS = {"+mj-lt", "+mj-ea", "+mj-cs", "+mn-lt", "+mn-ea", "+mn-cs"}
KNOWN_LAYOUTS = set(COVER_LAYOUTS.values()) | set(LAYOUT_CONTENTS.values()) | {LAYOUT_ACTION, LAYOUT_PLAIN}


def nearest(hex_):
    r, g, b = [int(hex_[i:i + 2], 16) for i in (0, 2, 4)]
    best = None
    for name, hx in PALETTE.items():
        d = sum((x - int(hx[i:i + 2], 16)) ** 2 for x, i in ((r, 0), (g, 2), (b, 4)))
        if best is None or d < best[0]:
            best = (d, name, hx)
    return "%s(%s)" % (best[1], best[2])


def cm(v):
    return Emu(v).cm if v is not None else 0.0


class Report(object):
    def __init__(self):
        self.items = []

    def add(self, level, slide, kind, msg):
        self.items.append({"level": level, "slide": slide, "kind": kind, "msg": msg})

    def err(self, slide, kind, msg):
        self.add("오류", slide, kind, msg)

    def warn(self, slide, kind, msg):
        self.add("경고", slide, kind, msg)


def check_colors(el, slide_no, name, rep, seen):
    for c in el.iter(A + "srgbClr"):
        v = (c.get("val") or "").upper()
        if v not in ALLOWED and (name, v) not in seen:
            seen.add((name, v))
            rep.err(slide_no, "색", "'%s' 에 팔레트 밖의 색 #%s -> %s 로 바꾸세요." % (name, v, nearest(v)))
    for c in el.iter(A + "schemeClr"):
        mods = [ch.tag.replace(A, "") for ch in c]
        bad = [m for m in mods if m in ("lumMod", "lumOff", "tint", "shade", "satMod", "alpha")]
        if bad and (name, "scheme") not in seen:
            seen.add((name, "scheme"))
            rep.err(slide_no, "색", "'%s' 가 테마색을 밝기 조정(%s)해서 씁니다. 13색 그대로만 쓰세요."
                    % (name, ",".join(bad)))
    for tag in ("prstClr", "sysClr", "hslClr", "scrgbClr"):
        if el.find(".//" + A + tag) is not None and (name, tag) not in seen:
            seen.add((name, tag))
            rep.err(slide_no, "색", "'%s' 에 이름색/시스템색(%s)이 있습니다. 팔레트 색으로 바꾸세요." % (name, tag))


def check_text(el, slide_no, name, rep, is_placeholder, seen):
    for tag in ("latin", "ea"):
        for f in el.iter(A + tag):
            face = f.get("typeface") or ""
            if face and face not in ALLOWED_FONTS and face not in THEME_FONT_REFS and (name, face) not in seen:
                seen.add((name, face))
                rep.err(slide_no, "글꼴", "'%s' 에 허용 밖 글꼴 '%s'. 본고딕 Normal/Medium/Bold 만 씁니다." % (name, face))
    for rpr in list(el.iter(A + "rPr")) + list(el.iter(A + "endParaRPr")) + list(el.iter(A + "defRPr")):
        if rpr.get("b") == "1" and (name, "b") not in seen:
            seen.add((name, "b"))
            rep.warn(slide_no, "글꼴", "'%s' 에 굵게(b=1). 굵기는 본고딕 Medium/Bold 글꼴로 표현하세요." % name)
        sz = rpr.get("sz")
        if not sz:
            continue
        pt = int(sz) / 100.0
        if is_placeholder:
            if (name, "phsz") not in seen:
                seen.add((name, "phsz"))
                rep.err(slide_no, "크기", "양식 개체 틀 '%s' 의 글자 크기를 %gpt 로 바꿨습니다. 기본 양식 크기는 그대로 둡니다."
                        % (name, pt))
        elif (pt != int(pt) or int(pt) % 2 == 0) and (name, pt) not in seen:
            seen.add((name, pt))
            rep.err(slide_no, "크기", "'%s' 의 글자 크기 %gpt -> 홀수(%dpt)로 맞추세요."
                    % (name, pt, max(7, int(pt) - 1 if int(pt) % 2 == 0 else int(pt))))


def para_sizes(txBody, default):
    out = []
    for p in txBody.findall(A + "p"):
        t = "".join(x.text or "" for x in p.iter(A + "t"))
        if not t.strip():
            continue
        r = p.find(".//" + A + "rPr")
        sz = int(r.get("sz")) / 100.0 if r is not None and r.get("sz") else default
        ppr = p.find(A + "pPr")
        mar = cm(int(ppr.get("marL"))) if ppr is not None and ppr.get("marL") else 0.0
        ls = 1.15
        if ppr is not None and ppr.find(A + "lnSpc/" + A + "spcPct") is not None:
            ls = int(ppr.find(A + "lnSpc/" + A + "spcPct").get("val")) / 100000.0
        out.append((t, sz, mar, ls))
    return out


def est_height(txBody, width_cm, default=11):
    h = 0.0
    for t, sz, mar, ls in para_sizes(txBody, default):
        h += est_lines(t, max(0.4, width_cm - mar), sz) * sz * PT_CM * ls * 1.18
    return h


def walk(shapes):
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            for s in walk(sh.shapes):
                yield s
        else:
            yield sh


def check(path):
    rep = Report()
    prs = Presentation(path)
    n_slides = len(prs.slides)
    if abs(cm(prs.slide_width) - 27.52) > 0.05 or abs(cm(prs.slide_height) - 19.05) > 0.05:
        rep.err(0, "양식", "슬라이드 크기가 양식(27.52 x 19.05cm)과 다릅니다.")
    for no, slide in enumerate(prs.slides, 1):
        lname = slide.slide_layout.name
        if lname not in KNOWN_LAYOUTS:
            rep.err(no, "양식", "회사 양식에 없는 레이아웃 '%s' 를 썼습니다." % lname)
        is_page = lname in (LAYOUT_ACTION, LAYOUT_PLAIN)
        top = BODY_TOP_ACTION if lname == LAYOUT_ACTION else BODY_TOP_PLAIN
        rects = []
        seen = set()
        for sh in walk(slide.shapes):
            name = sh.name
            el = sh._element
            is_ph = sh.is_placeholder
            check_colors(el, no, name, rep, seen)
            check_text(el, no, name, rep, is_ph, seen)
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                rep.warn(no, "양식", "그림 '%s' 가 있습니다. 로고는 양식에 든 것만 씁니다(로고를 따로 넣지 않았는지 확인)." % name)
            if is_ph:
                typ = str(sh.placeholder_format.type)
                if sh.has_text_frame and not sh.text_frame.text.strip() and "SLIDE_NUMBER" not in typ:
                    rep.warn(no, "양식", "비어 있는 개체 틀 '%s'. 채우거나 지우세요." % name)
                elif is_page and sh.placeholder_format.idx == 18:  # 양식 본문 틀을 쓴 장
                    rects.append((MARGIN_L, top, MARGIN_L + BODY_W, BODY_BOTTOM))
                continue
            if sh.left is None or sh.width is None:
                continue
            x, y, w, h = cm(sh.left), cm(sh.top), cm(sh.width), cm(sh.height)
            if is_page:
                geom = el.find(".//" + A + "prstGeom")
                if geom is not None and "ound" in (geom.get("prst") or "") and "Rect" in geom.get("prst"):
                    rep.err(no, "양식", "'%s' 가 모서리가 둥근 사각형(%s)입니다. 내지 사각형은 각진 것만 씁니다."
                            % (name, geom.get("prst")))
                rects.append((x, y, x + w, y + h))
                if x < MARGIN_L - 0.1 or x + w > MARGIN_L + BODY_W + 0.1 or y < top - 0.1 or y + h > BODY_BOTTOM + 0.1:
                    rep.err(no, "배치", "'%s' 가 본문 영역(x %.2f~%.2f, y %.2f~%.2f cm)을 벗어났습니다: x %.2f~%.2f, y %.2f~%.2f"
                            % (name, MARGIN_L, MARGIN_L + BODY_W, top, BODY_BOTTOM, x, x + w, y, y + h))
            if getattr(sh, "has_table", False) and sh.has_table:
                tbl = sh.table
                if tbl._tbl.tblPr.find(A + "tableStyleId") is not None:
                    rep.warn(no, "색", "표 '%s' 에 PowerPoint 표 스타일이 걸려 있습니다. 테마색이 섞일 수 있으니 직접 지정하세요." % name)
                for ri, row in enumerate(tbl.rows):
                    for ci, cell in enumerate(row.cells):
                        tc = cell._tc
                        if tc.get("hMerge") or tc.get("vMerge"):
                            continue
                        span = int(tc.get("gridSpan") or 1)
                        rs = int(tc.get("rowSpan") or 1)
                        cw = sum(cm(tbl.columns[ci + i].width) for i in range(span)) - 0.3
                        rh = sum(cm(tbl.rows[ri + i].height) for i in range(rs))
                        need = est_height(tc.find(A + "txBody"), cw, 9) + 0.12
                        if need > rh * 1.06:
                            rep.warn(no, "배치", "표 '%s' r%d c%d 칸이 넘칠 수 있습니다(필요 %.2f > %.2fcm): %s"
                                     % (name, ri, ci, need, rh, cell.text_frame.text[:16]))
            elif sh.has_text_frame and sh.text_frame.text.strip():
                bp = sh.text_frame._txBody.find(A + "bodyPr")
                li = cm(int(bp.get("lIns"))) if bp is not None and bp.get("lIns") else 0.25
                ti = cm(int(bp.get("tIns"))) if bp is not None and bp.get("tIns") else 0.13
                # 도형마다 글 영역이 다르다(화살표 · 타원은 사각형보다 좁다)
                geom = el.find(".//" + A + "prstGeom")
                prst = geom.get("prst") if geom is not None else "rect"
                adj = None
                if geom is not None:
                    gd = geom.find(A + "avLst/" + A + "gd")
                    if gd is not None and (gd.get("fmla") or "").startswith("val "):
                        adj = int(gd.get("fmla").split()[1]) / 100000.0
                gw, gh = geom_text_box(prst, w, h, adj)
                need = est_height(sh.text_frame._txBody, max(0.2, gw - 2 * li)) + 2 * ti
                if need > gh * 1.06 and h > 0.3:
                    what = "상자" if prst in ("rect", "roundRect") else "도형(%s, 글 너비 %.1fcm)" % (prst, max(0.2, gw - 2 * li))
                    rep.warn(no, "배치", "'%s' 글이 %s을/를 넘칠 수 있습니다(필요 %.1f > %.1fcm): %s"
                             % (name, what, need, gh, sh.text_frame.text.strip()[:18]))
                # 큰 숫자(21pt 이상 · 숫자 카드)는 한 줄에 들어가야 한다. 두 줄로 꺾이면 높이가 맞아도 읽기 어렵다.
                # 21 = 빌더가 숫자 카드를 내리라고 안내하는 가장 작은 크기
                if is_page:
                    for t, sz, mar, ls in para_sizes(sh.text_frame._txBody, 11):
                        if sz >= 21 and est_lines(t, max(0.2, gw - 2 * li - mar), sz) > 1:
                            rep.warn(no, "배치", "'%s' 큰 숫자 '%s'(%gpt)가 한 줄을 넘습니다. 글자 크기를 내리거나 카드를 넓히세요."
                                     % (name, t.strip()[:16], sz))
        if is_page:
            ax, ay, aw, ah = MARGIN_L, top, BODY_W, BODY_BOTTOM - top
            cell = 0.25
            nx, ny = int(aw / cell), int(ah / cell)
            hit = 0
            for iy in range(ny):
                cy = ay + (iy + 0.5) * cell
                for ix in range(nx):
                    cx = ax + (ix + 0.5) * cell
                    if any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in rects):
                        hit += 1
            cov = hit / float(max(1, nx * ny))
            if not rects:
                rep.warn(no, "배치", "내지에 본문 요소가 없습니다.")
            elif cov < 0.75:
                rep.warn(no, "배치", "본문 영역을 %d%% 만 채웠습니다. 한 장을 꽉 채우는 실무 장표 기준(75%% 이상)에 못 미칩니다." % int(cov * 100))
    return n_slides, rep


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    n, rep = check(path)
    errs = [i for i in rep.items if i["level"] == "오류"]
    warns = [i for i in rep.items if i["level"] == "경고"]
    out = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    if "--json" in sys.argv:
        out.write(json.dumps({"file": path, "slides": n, "errors": errs, "warnings": warns},
                             ensure_ascii=False, indent=1))
    else:
        out.write("%s - 슬라이드 %d장 / 오류 %d · 경고 %d\n" % (os.path.basename(path), n, len(errs), len(warns)))
        for i in errs + warns:
            out.write("  [%s] %s쪽 %s: %s\n" % (i["level"], i["slide"] or "-", i["kind"], i["msg"]))
        if not errs and not warns:
            out.write("  규칙 위반 없음.\n")
    out.flush()
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
