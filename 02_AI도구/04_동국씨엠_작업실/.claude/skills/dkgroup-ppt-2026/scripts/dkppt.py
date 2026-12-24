# -*- coding: utf-8 -*-
"""dkppt - 동국제강그룹 회사 양식 PPT 빌더 (dkgroup-ppt-2026 스킬 전용).

회사별 기본 양식(assets/*.pptx)을 열어 표지 · 간지 · 내지를 추가한다.
규칙은 코드에 박아 두었다. 색은 PALETTE 13색 + 흰색만, 글꼴은 본고딕 3종만,
직접 그리는 요소의 글자 크기는 홀수만 나온다. 기본 양식 개체 틀(제목 등)의 크기는 건드리지 않는다.

    from dkppt import Deck, P
    deck = Deck("동국시스템즈", team="OO팀", date="2026.11.30")
    deck.cover("보고서 제목")
    pg = deck.page("Main Title", action="핵심 메시지 한두 줄")
    left, right = pg.area.cols([1, 1], gap=0.4)
    ...
    deck.save("out.pptx")

단위는 전부 cm. 자세한 사용법은 SKILL.md, 수치 근거는 references/ 참고.
"""
import math
import os
import re
from copy import deepcopy

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE, PP_PLACEHOLDER
from pptx.oxml.ns import qn
from pptx.util import Cm, Emu, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(os.path.dirname(HERE), "assets")

# ----------------------------------------------------------------------------
# 색 - 문서 작성 가이드라인 p13 의 13색. 이 밖의 색은 쓰지 않는다(흰색은 바탕·반전 글자용).
# ----------------------------------------------------------------------------
PALETTE = {
    "main_blue": "002452",       # 0, 36, 82
    "main_red": "C51F2A",        # 197, 31, 42
    "text_gray": "262626",       # 38, 38, 38
    "secondary_gray": "757575",  # 117, 117, 117
    "mild_gray": "B6B6B6",       # 182, 182, 182
    "table_gray": "E9E9E9",      # 233, 233, 233
    "steel_blue": "4B6580",      # 75, 101, 128
    "secondary_blue": "8BA2BB",  # 139, 162, 187
    "mild_blue": "B7D0D4",       # 183, 208, 212
    "table_blue": "D4E3E5",      # 212, 227, 229
    "rusty_orange": "D55633",    # 213, 86, 51
    "mustard": "E9B86E",         # 233, 184, 110
    "table_yellow": "FBF1E2",    # 251, 241, 226
    "white": "FFFFFF",
}
DARK = {"main_blue", "main_red", "text_gray", "secondary_gray", "steel_blue", "rusty_orange", "secondary_blue"}
SERIES_COLORS = ["main_blue", "steel_blue", "secondary_blue", "mild_blue", "mild_gray", "mustard", "rusty_orange"]

FONTS = {"normal": "본고딕 Normal", "medium": "본고딕 Medium", "bold": "본고딕 Bold"}

COMPANIES = {
    "dongkuk-steel-group": ["동국제강그룹", "그룹", "DK그룹", "dongkuk steel group"],
    "dongkuk-holdings": ["동국홀딩스", "홀딩스", "dongkuk holdings"],
    "dongkuk-steel": ["동국제강", "제강", "dongkuk steel"],
    "dongkuk-cm": ["동국씨엠", "동국CM", "씨엠", "dongkuk cm"],
    "aju-steel": ["아주스틸", "aju steel"],
    "intergis": ["인터지스", "intergis"],
    "dongkuk-systems": ["동국시스템즈", "시스템즈", "dongkuk systems"],
    "ferrum-infra": ["페럼인프라", "페럼", "ferrum infra"],
}

COVER_LAYOUTS = {
    "white_small": "White_Small K 버전",
    "white_big": "White_Big K 버전",
    "white_clean": "White_Clean 버전",
    "color_small": "Color_Small K 버전",
    "color_big": "Color_Big K 버전",
    "color_clean": "Color_Clean 버전",
}
LAYOUT_CONTENTS = {1: "간지 1", 2: "간지 2"}
LAYOUT_ACTION = "내지 (Action title 사용)"
LAYOUT_PLAIN = "내지 (Action Title 미사용)"

# 슬라이드 27.52 x 19.05 cm (A4 가로). 내지에서 본문을 놓을 수 있는 영역.
SLIDE_W, SLIDE_H = 27.52, 19.05
MARGIN_L, BODY_W = 0.75, 26.0
BODY_TOP_ACTION = 3.75   # Action title(2줄) 아래
BODY_TOP_PLAIN = 1.95    # Main title 구분선 아래
BODY_BOTTOM = 17.95      # 하단 로고 · 작성자 · 쪽번호 위

PT_CM = 0.03528


# ----------------------------------------------------------------------------
# 작은 도구
# ----------------------------------------------------------------------------
def say(msg):
    """콘솔 인코딩(cp949 등)과 무관하게 UTF-8 로 출력한다."""
    import sys
    try:
        sys.stdout.buffer.write((str(msg) + "\n").encode("utf-8"))
        sys.stdout.flush()
    except AttributeError:
        print(msg)


def color(name):
    """팔레트 이름 또는 팔레트에 있는 hex 만 통과시킨다."""
    if name is None:
        return None
    key = str(name).strip()
    if key in PALETTE:
        return PALETTE[key]
    hx = key.lstrip("#").upper()
    if hx in PALETTE.values():
        return hx
    raise ValueError(
        "팔레트 밖의 색입니다: %r. 쓸 수 있는 색: %s" % (name, ", ".join(PALETTE))
    )


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def odd(size):
    """직접 그리는 요소의 글자 크기를 홀수 정수로 맞춘다. 짝수는 1 내린다(12 -> 11). 최소 7."""
    n = int(math.floor(float(size) + 1e-6))
    if n % 2 == 0:
        n -= 1
    return max(7, n)


def resolve_company(name):
    key = str(name)
    for junk in ("주식회사", "(주)", "㈜"):
        key = key.replace(junk, "")
    key = re.sub(r"\s", "", key).lower()
    for slug, aliases in COMPANIES.items():
        if key == slug:
            return slug
        for a in aliases:
            if key == re.sub(r"\s", "", a).lower():
                return slug
    raise ValueError(
        "양식이 없는 사명입니다: %r. 가능한 사명: %s"
        % (name, ", ".join(a[0] for a in COMPANIES.values()))
    )


def _char_em(ch):
    if ch == " ":
        return 0.28
    o = ord(ch)
    if o >= 0x1100:
        return 1.0
    if ch in "ilI.,:;'|!()[]":
        return 0.3
    if ch.isupper() or ch in "mwMW@%":
        return 0.68
    return 0.54


def text_em(s):
    return sum(_char_em(c) for c in s)


def est_lines(text, width_cm, size_pt):
    """줄 수 추정. 본고딕 기준 근삿값이라 10% 안팎 오차가 있다."""
    per = max(1.0, width_cm / (size_pt * PT_CM))
    n = 0
    for seg in str(text).split("\n"):
        n += max(1, int(math.ceil(text_em(seg) / per - 1e-6)))
    return n


ARROW_DEPTH = 0.7  # 화살표(chevron · pentagon) 뾰족한 부분의 최대 깊이(cm)


def geom_text_box(prst, w, h, adj=None):
    """도형 안에서 글이 실제로 들어가는 너비 · 높이(cm).

    PowerPoint는 도형 종류마다 글 영역을 따로 정한다. 화살표는 뾰족한 부분만큼,
    타원은 약 30%만큼 글 영역이 좁다. 사각형 너비로 줄 수를 세면 넘침을 놓친다.
    prst: OOXML 도형 이름(rect · chevron · homePlate · ellipse …). adj: 조정값(0 ~ 1), 없으면 기본값.
    """
    ss = min(w, h)
    if prst == "chevron":
        d = ss * (0.5 if adj is None else adj)
        return (w - 2 * d if w - 2 * d > 0 else w), h
    if prst == "homePlate":
        d = ss * (0.5 if adj is None else adj)
        return w - d / 2.0, h
    if prst == "ellipse":
        return w * 0.7071, h * 0.7071
    if prst in ("triangle", "flowChartMerge"):
        return w * 0.5, h * 0.5
    return w, h


_PRST = {"rect": "rect", "round": "rect", "oval": "ellipse", "chevron": "chevron", "pentagon": "homePlate",
         "triangle_down": "flowChartMerge", "triangle_right": "triangle"}


class Rect(object):
    """cm 단위 사각형. 장표를 격자로 나눌 때 쓴다."""

    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = float(x), float(y), float(w), float(h)

    def __repr__(self):
        return "Rect(%.2f, %.2f, %.2f, %.2f)" % (self.x, self.y, self.w, self.h)

    @property
    def r(self):
        return self.x + self.w

    @property
    def b(self):
        return self.y + self.h

    def inset(self, dx, dy=None):
        dy = dx if dy is None else dy
        return Rect(self.x + dx, self.y + dy, self.w - 2 * dx, self.h - 2 * dy)

    @staticmethod
    def _split(total, parts, gap):
        if isinstance(parts, int):
            parts = [1] * parts
        fixed = 0.0
        ratio = 0.0
        for p in parts:
            if isinstance(p, str):
                fixed += float(p.lower().replace("cm", ""))
            else:
                ratio += float(p)
        free = total - fixed - gap * (len(parts) - 1)
        if free < -1e-6:
            raise ValueError("고정 크기 합이 영역보다 큽니다: %s" % (parts,))
        out = []
        for p in parts:
            if isinstance(p, str):
                out.append(float(p.lower().replace("cm", "")))
            else:
                out.append(free * float(p) / ratio if ratio else 0.0)
        return out

    def cols(self, parts, gap=0.3):
        """가로로 나눈다. parts: 개수(int) 또는 [비율, "3.2cm"(고정), ...]."""
        ws = self._split(self.w, parts, gap)
        out, x = [], self.x
        for w in ws:
            out.append(Rect(x, self.y, w, self.h))
            x += w + gap
        return out

    def rows(self, parts, gap=0.3):
        """세로로 나눈다. parts: 개수(int) 또는 [비율, "1.2cm"(고정), ...]."""
        hs = self._split(self.h, parts, gap)
        out, y = [], self.y
        for h in hs:
            out.append(Rect(self.x, y, self.w, h))
            y += h + gap
        return out

    @staticmethod
    def _cm(v):
        """0.5 와 "0.5cm" 를 둘 다 받는다(top/bottom/left/right 의 뗄 크기는 늘 cm 고정값)."""
        return float(v.lower().replace("cm", "")) if isinstance(v, str) else float(v)

    def top(self, h, gap=0.2):
        h = self._cm(h)
        return Rect(self.x, self.y, self.w, h), Rect(self.x, self.y + h + gap, self.w, self.h - h - gap)

    def bottom(self, h, gap=0.2):
        h = self._cm(h)
        return Rect(self.x, self.y, self.w, self.h - h - gap), Rect(self.x, self.b - h, self.w, h)

    def left(self, w, gap=0.2):
        w = self._cm(w)
        return Rect(self.x, self.y, w, self.h), Rect(self.x + w + gap, self.y, self.w - w - gap, self.h)

    def right(self, w, gap=0.2):
        w = self._cm(w)
        return Rect(self.x, self.y, self.w - w - gap, self.h), Rect(self.r - w, self.y, w, self.h)


class P(object):
    """문단 하나. text 는 문자열 또는 [(조각, {"color":..,"weight":..}), ...] (부분 강조).

    bullet: None | "•" | "‒" | "▐" | "※" 등.  level: 들여쓰기 단계(0~2).
    size 를 비우면 text()/bullets() 의 size 를 따른다.
    """

    def __init__(self, text, size=None, weight=None, color=None, bullet=None, level=0,
                 align=None, space_before=0):
        self.text = text
        self.size = size
        self.weight = weight
        self.color = color
        self.bullet = bullet
        self.level = level
        self.align = align
        self.space_before = space_before

    @property
    def plain(self):
        if isinstance(self.text, (list, tuple)):
            return "".join(t[0] if isinstance(t, (list, tuple)) else str(t) for t in self.text)
        return str(self.text)


def _as_paras(paras):
    if isinstance(paras, (str, P)):
        paras = [paras]
    return [p if isinstance(p, P) else P(p) for p in paras]


# ----------------------------------------------------------------------------
# XML 도우미
# ----------------------------------------------------------------------------
_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _sub(parent, tag, **attrs):
    el = etree.SubElement(parent, qn(tag))
    for k, v in attrs.items():
        el.set(k, str(v))
    return el


def _solid(parent, hex_):
    f = _sub(parent, "a:solidFill")
    _sub(f, "a:srgbClr", val=hex_)
    return f


def _set_run_font(rPr, weight, size_pt, hex_):
    for child in list(rPr):
        rPr.remove(child)
    rPr.set("lang", "ko-KR")
    rPr.set("altLang", "en-US")
    rPr.set("sz", str(int(size_pt * 100)))
    rPr.set("b", "0")
    _solid(rPr, hex_)
    face = FONTS[weight]
    _sub(rPr, "a:latin", typeface=face)
    _sub(rPr, "a:ea", typeface=face)


def _fill_txbody(txBody, paras, size, weight, col, align, line_spacing, indent_step=0.42):
    for p in txBody.findall(qn("a:p")):
        txBody.remove(p)
    for para in paras:
        psize = odd(para.size if para.size else size)
        pweight = para.weight or weight
        pcol = color(para.color or col)
        p = _sub(txBody, "a:p")
        pPr = _sub(p, "a:pPr")
        al = para.align or align
        pPr.set("algn", {"l": "l", "c": "ctr", "ctr": "ctr", "r": "r", "j": "just"}.get(al, "l"))
        hang = psize * PT_CM * 1.05
        base = para.level * indent_step
        if para.bullet:
            pPr.set("marL", str(int(Cm(base + hang))))
            pPr.set("indent", str(-int(Cm(hang))))
        else:
            pPr.set("marL", str(int(Cm(base))))
            pPr.set("indent", "0")
        ln = _sub(pPr, "a:lnSpc")
        _sub(ln, "a:spcPct", val=int(line_spacing * 100000))
        sb = _sub(pPr, "a:spcBef")
        _sub(sb, "a:spcPts", val=int(para.space_before * 100))
        if para.bullet:
            bc = _sub(pPr, "a:buClr")
            _sub(bc, "a:srgbClr", val=PALETTE["main_blue"] if para.bullet == "▐" else pcol)
            _sub(pPr, "a:buFont", typeface=FONTS["normal"])
            _sub(pPr, "a:buChar", char=para.bullet)
        else:
            _sub(pPr, "a:buNone")
        pieces = para.text if isinstance(para.text, (list, tuple)) else [para.text]
        for piece in pieces:
            if isinstance(piece, (list, tuple)):
                t, opt = piece[0], (piece[1] if len(piece) > 1 else {})
            else:
                t, opt = piece, {}
            segs = str(t).split("\n")
            for i, seg in enumerate(segs):
                if i:
                    _sub(p, "a:br")
                r = _sub(p, "a:r")
                rPr = _sub(r, "a:rPr")
                _set_run_font(rPr, opt.get("weight", pweight), odd(opt.get("size", psize)),
                              color(opt.get("color", pcol)))
                tt = _sub(r, "a:t")
                tt.text = seg
        end = _sub(p, "a:endParaRPr")
        _set_run_font(end, pweight, psize, pcol)


def _est_paras_height(paras, width_cm, size, line_spacing, indent_step=0.42):
    h = 0.0
    for para in paras:
        psize = odd(para.size if para.size else size)
        w = width_cm - para.level * indent_step - (psize * PT_CM * 1.05 if para.bullet else 0)
        lines = est_lines(para.plain, max(0.5, w), psize)
        h += lines * psize * PT_CM * line_spacing * 1.18 + para.space_before * PT_CM
    return h


# ----------------------------------------------------------------------------
# Deck
# ----------------------------------------------------------------------------
class Deck(object):
    def __init__(self, company, team, author=None, date=None, template=None):
        """company: 사명(8개사 중 하나). team: 작성 팀명. date: "2026.11.30" 꼴(표지용)."""
        self.slug = resolve_company(company)
        self.company = COMPANIES[self.slug][0]
        self.team = team
        self.author = author
        self.date = date
        path = template or os.path.join(TEMPLATE_DIR, self.slug + ".pptx")
        if not os.path.exists(path):
            raise IOError("양식 파일이 없습니다: " + path)
        self.prs = Presentation(path)
        self._layouts = {l.name: l for l in self.prs.slide_layouts}
        self._drop_sample_slides()
        self.pages = []
        self.warnings = []
        self._cur_chapter = None   # 지금 만드는 내지가 속한 장(0부터). 쪽 범위 자동 채우기용
        self._auto_pages = []
        self._page_warnings = []   # 쪽 범위 경고(저장할 때마다 다시 만든다)

    # -- 내부 -----------------------------------------------------------------
    def _drop_sample_slides(self):
        lst = self.prs.slides._sldIdLst
        for sld in list(lst):
            self.prs.part.drop_rel(sld.rId)
            lst.remove(sld)

    def _layout(self, name):
        if name not in self._layouts:
            raise KeyError("양식에 없는 레이아웃: %r (있는 것: %s)" % (name, list(self._layouts)))
        return self._layouts[name]

    def _ph(self, slide, idx):
        for ph in slide.placeholders:
            if ph.placeholder_format.idx == idx:
                return ph
        return None

    @staticmethod
    def _set_ph_text(ph, text):
        """개체 틀에는 글자만 넣는다. 크기 · 글꼴 · 색은 양식(레이아웃)에서 내려온다."""
        tf = ph.text_frame
        lines = str(text).split("\n")
        tf.text = lines[0]
        for ln in lines[1:]:
            tf.add_paragraph().text = ln

    def footer_text(self):
        t = "작성자_" + self.team
        if self.author:
            t += " " + self.author
        return t

    def _add_footer(self, slide, layout):
        """python-pptx 는 바닥글 · 쪽번호 틀을 자동으로 만들지 않아 레이아웃 것을 이어 붙인다."""
        tree = slide.shapes._spTree
        next_id = max([int(e.get("id")) for e in tree.iter(qn("p:cNvPr"))] + [1]) + 1
        for ph in layout.placeholders:
            typ = ph.placeholder_format.type
            if typ not in (PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.SLIDE_NUMBER):
                continue
            src = ph._element
            sp = etree.SubElement(tree, qn("p:sp"))
            nv = _sub(sp, "p:nvSpPr")
            _sub(nv, "p:cNvPr", id=next_id, name=src.find(".//" + qn("p:cNvPr")).get("name"))
            next_id += 1
            c = _sub(nv, "p:cNvSpPr")
            _sub(c, "a:spLocks", noGrp="1")
            nvpr = _sub(nv, "p:nvPr")
            nvpr.append(deepcopy(src.find(".//" + qn("p:ph"))))
            _sub(sp, "p:spPr")
            tx = _sub(sp, "p:txBody")
            _sub(tx, "a:bodyPr")
            _sub(tx, "a:lstStyle")
            p = _sub(tx, "a:p")
            if typ == PP_PLACEHOLDER.FOOTER:
                r = _sub(p, "a:r")
                _sub(r, "a:rPr", lang="ko-KR", altLang="en-US")
                _sub(r, "a:t").text = self.footer_text()
            else:
                f = _sub(p, "a:fld", id="{34650854-40C0-43E7-BFE1-FF212316D624}", type="slidenum")
                _sub(f, "a:rPr", lang="ko-KR", altLang="en-US")
                _sub(f, "a:t").text = "‹#›"

    # -- 표지 -----------------------------------------------------------------
    def cover(self, title, variant="white_small", org=None):
        """표지. title 은 최대 2줄. 한 줄(한글 약 12자)에 들어가면 \\n 없이 한 줄로 둔다.
        부제 자리는 없다. 아래 줄은 '사명 팀명 I 날짜' 로 자동 구성."""
        slide = self.prs.slides.add_slide(self._layout(COVER_LAYOUTS[variant]))
        self._set_ph_text(self._ph(slide, 0), title)
        sub = org or ("%s %s" % (self.company, self.team))
        if self.date:
            sub += " I " + self.date
        self._set_ph_text(self._ph(slide, 13), sub)
        if est_lines(title, 14.5, 32) > 2:
            self.warnings.append("표지 제목이 2줄을 넘을 수 있습니다: %r" % title)
        return slide

    # -- 간지(목차) -----------------------------------------------------------
    def chapter(self, n):
        """이후 내지를 n장(0부터)으로 묶는다. 장별 간지 없이 목차만 넣을 때 쪽 범위를 자동으로 채우려고 쓴다.
        contents(current=n)을 넣으면 이 호출은 필요 없다(간지가 장의 시작을 알려 준다).
        chapter(None): 이후 내지는 어느 장에도 넣지 않는다(목차에 없는 부록 · 참고 자료 앞).
        장 번호가 목차 항목 수를 넘는지는 저장할 때 확인한다(목차보다 먼저 불러도 잡힌다)."""
        if n is not None and not _is_int(n):
            raise TypeError("chapter() 장 번호는 0, 1, 2 같은 정수로 주세요(부록 앞은 None): %r" % (n,))
        self._cur_chapter = n

    def contents(self, items, current=None, pages="auto", variant=1):
        """목차 겸 간지. current(0부터)를 주면 그 줄을 띠로 강조한다(장 사이 간지로 재사용).

        pages: 오른쪽 쪽 범위 칸.
          "auto"(기본) — 저장할 때 장마다 첫 내지 ~ 끝 내지 쪽 번호를 채운다("03 – 05").
                         장의 시작은 contents(current=n) 또는 chapter(n)으로 알린다.
                         장 구분이 하나도 없으면 칸을 지운다.
          목록 — 그대로 넣는다.  None — 칸을 지운다.
        """
        if isinstance(pages, str) and pages != "auto":
            raise ValueError('pages 는 "auto", None, 또는 장마다 하나씩 든 목록(["03 – 05", "06 – 09"])으로 주세요: %r'
                             % pages)
        if isinstance(items, str) or not items:
            raise ValueError("목차 항목은 장 제목 목록으로 한 개 이상 주세요(예: [\"추진 배경\", \"추진 계획\"]): %r"
                             % (items,))
        items = list(items)
        if current is not None and not _is_int(current):
            raise TypeError("contents() current 는 강조할 줄 번호(0부터 세는 정수)로 주세요: %r" % (current,))
        if pages is not None and pages != "auto" and len(pages) != len(items):
            self.warnings.append("목차 쪽 범위 목록이 %d개라 목차 항목 수(%d개)와 다릅니다. 장마다 하나씩 주세요."
                                 % (len(pages), len(items)))
        band = current is not None and 0 <= current < len(items)
        if current is not None:
            if not band:
                self.warnings.append("간지 current=%d 가 목차 항목 수(%d개)를 벗어나 강조하지 않았습니다(0부터 셉니다)."
                                     % (current, len(items)))
            self._cur_chapter = current
        if len(items) > 6:
            self.warnings.append("간지 항목이 6개를 넘으면 틀을 벗어납니다(%d개)." % len(items))
        slide = self.prs.slides.add_slide(self._layout(LAYOUT_CONTENTS[variant]))
        if band:
            # 16pt, 줄간격 200%. PowerPoint의 줄 높이는 글자 크기의 1.2배가 기준이라
            # 한 줄 간격은 16 × 1.2 × 2 = 38.4pt(1.355cm)다. 실제 화면에서 잰 값과 같다.
            pitch = 16 * 1.2 * 2.0 * PT_CM
            sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Cm(2.73), Cm(6.63 + pitch * current),
                                        Cm(18.45), Cm(1.25))
            sh.adjustments[0] = 0.5
            _style_shape(sh, "steel_blue", None)
            tree = slide.shapes._spTree
            tree.remove(sh._element)
            tree.insert(2, sh._element)  # 글자 뒤로

        def fill(idx, texts):
            ph = self._ph(slide, idx)
            if ph is None:
                return
            if texts is None:
                ph._element.getparent().remove(ph._element)
                return
            tf = ph.text_frame
            tf.text = str(texts[0])
            for t in texts[1:]:
                tf.add_paragraph().text = str(t)
            if band and current < len(texts):
                for r in tf.paragraphs[current].runs:
                    rPr = r._r.get_or_add_rPr()
                    f = _sub(rPr, "a:solidFill")
                    _sub(f, "a:schemeClr", val="bg1")
                    rPr.remove(f)
                    rPr.insert(0, f)

        fill(17, ["%02d" % (i + 1) for i in range(len(items))])
        fill(13, items)
        if pages == "auto":
            # 쪽 번호는 다 만든 뒤에 정해진다. 칸을 지웠다가 다시 살릴 수 있게 원래 자리를 기억해 둔다.
            ph = self._ph(slide, 14)
            if ph is not None:
                self._auto_pages.append((ph._element, ph._element.getparent(), len(items), fill))
        else:
            fill(14, pages)
        return slide

    def _fill_auto_pages(self):
        """저장 직전: 장별 내지 쪽 번호로 목차 · 간지의 쪽 범위 칸을 채운다."""
        if not self._auto_pages:
            return
        first = int(self.prs.part._element.get("firstSlideNum", "1"))
        order = {id(s._element): i for i, s in enumerate(self.prs.slides)}
        spans = {}
        for pg in self.pages:
            if pg.chapter is None:
                continue
            no = order[id(pg.slide._element)] + first
            lo, hi = spans.get(pg.chapter, (no, no))
            spans[pg.chapter] = (min(lo, no), max(hi, no))
        # 저장할 때마다 처음부터 다시 계산한다(저장 뒤 내지를 더 넣고 다시 저장해도 맞는 값 · 맞는 경고).
        self._page_warnings = []
        missing, n_max = set(), 0
        for el, parent, n, fill in self._auto_pages:
            n_max = max(n_max, n)
            attached = el.getparent() is not None
            if not spans:
                if attached:
                    parent.remove(el)  # 장 구분이 없으면 칸을 뺀다(자리는 기억해 둔다)
                continue
            if not attached:
                parent.append(el)      # 지난 저장 때 뺀 칸을 되살린다
            missing.update(i + 1 for i in range(n) if i not in spans)
            fill(14, [("%02d – %02d" % spans[i] if spans[i][0] != spans[i][1] else "%02d" % spans[i][0])
                      if i in spans else "" for i in range(n)])
        if missing:  # 목차 · 간지가 여러 장이어도 한 번만 알린다
            self._page_warnings.append("목차 쪽 범위: %s장에 속한 내지가 없습니다. 장의 시작에 "
                                       "contents(current=n) 또는 chapter(n)을 넣었는지 확인하세요."
                                       % ", ".join(map(str, sorted(missing))))
        extra = sorted(k for k in spans if not 0 <= k < n_max)
        if extra:
            self._page_warnings.append("목차 쪽 범위: chapter(%s)의 장 번호가 목차 항목 수(%d개)를 벗어나 그 내지는 쪽 범위에서 "
                                       "빠졌습니다(장 번호는 0부터 셉니다)." % (", ".join(map(str, extra)), n_max))

    # -- 내지 -----------------------------------------------------------------
    def page(self, title, action=None, body=None):
        """내지 한 장. action 을 주면 'Action title 사용' 레이아웃(최대 2줄)."""
        layout = self._layout(LAYOUT_ACTION if action else LAYOUT_PLAIN)
        slide = self.prs.slides.add_slide(layout)
        self._set_ph_text(self._ph(slide, 19), title)
        if action:
            self._set_ph_text(self._ph(slide, 0), action)
            if est_lines(action, 25.5, 17) > 2:
                self.warnings.append("Action title 이 2줄을 넘습니다: %r" % action[:30])
        ph18 = self._ph(slide, 18)
        if ph18 is not None:
            if body:
                tf = ph18.text_frame
                first = True
                for item in body:
                    t, lv = (item, 0) if isinstance(item, str) else item
                    para = tf.paragraphs[0] if first else tf.add_paragraph()
                    para.text = t
                    para.level = lv
                    first = False
            else:
                ph18._element.getparent().remove(ph18._element)
        self._add_footer(slide, layout)
        top = BODY_TOP_ACTION if action else BODY_TOP_PLAIN
        pg = Page(self, slide, Rect(MARGIN_L, top, BODY_W, BODY_BOTTOM - top), title)
        if body:  # 양식 본문 틀을 쓴 장은 틀이 영역을 채운 것으로 본다
            pg._rects.append(pg.area)
        pg.chapter = self._cur_chapter
        self.pages.append(pg)
        return pg

    # -- 저장 -----------------------------------------------------------------
    def report(self):
        out = list(self.warnings) + list(self._page_warnings)
        # 쪽 번호는 check_deck.py 와 같은 슬라이드 번호("N쪽")로 보여 준다.
        first = int(self.prs.part._element.get("firstSlideNum", "1"))
        order = {id(s._element): i for i, s in enumerate(self.prs.slides)}
        for pg in self.pages:
            no = order.get(id(pg.slide._element), -1) + first
            for w in pg.warnings:
                out.append("[%d쪽 '%s'] %s" % (no, pg.title[:20], w))
            cov = pg.coverage()
            if cov < 0.75:
                out.append("[%d쪽 '%s'] 본문 영역을 %d%% 만 채웠습니다. 실무 장표는 꽉 채웁니다(75%% 이상)."
                           % (no, pg.title[:20], int(cov * 100)))
        return out

    def save(self, path):
        self._fill_auto_pages()
        self.prs.save(path)
        rep = self.report()
        say("저장: %s (슬라이드 %d장)" % (path, len(self.prs.slides)))
        if rep:
            say("확인할 점 %d건:" % len(rep))
            for r in rep:
                say("  - " + r)
        else:
            say("빌더 자체 점검: 이상 없음. check_deck.py 로 한 번 더 확인하세요.")
        return rep


def _style_shape(sh, fill, line, line_w=0.75, dash=None):
    """도형의 테마 스타일 참조(p:style)를 지우고 팔레트 색만 남긴다."""
    st = sh._element.find(qn("p:style"))
    if st is not None:
        sh._element.remove(st)
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = _rgb(color(fill))
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = _rgb(color(line))
        sh.line.width = Pt(line_w)
        if dash:
            ln = sh._element.find(".//" + qn("a:ln"))
            _sub(ln, "a:prstDash", val=dash)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False


def _rgb(hex_):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(hex_)


# ----------------------------------------------------------------------------
# Page - 내지 위에 구성요소를 올린다
# ----------------------------------------------------------------------------
class Page(object):
    def __init__(self, deck, slide, area, title):
        self.deck = deck
        self.slide = slide
        self.area = area
        self.title = title
        self.warnings = []
        self._rects = []

    # -- 점검용 ---------------------------------------------------------------
    def _mark(self, rect):
        self._rects.append(rect)
        a = self.area
        if rect.x < a.x - 0.05 or rect.r > a.r + 0.05 or rect.y < a.y - 0.05 or rect.b > a.b + 0.05:
            self.warnings.append("본문 영역을 벗어난 요소: %r (영역 %r)" % (rect, a))

    def coverage(self, cell=0.25):
        a = self.area
        nx, ny = int(a.w / cell), int(a.h / cell)
        if not nx or not ny:
            return 1.0
        hit = 0
        for iy in range(ny):
            cy = a.y + (iy + 0.5) * cell
            for ix in range(nx):
                cx = a.x + (ix + 0.5) * cell
                for r in self._rects:
                    if r.x <= cx <= r.r and r.y <= cy <= r.b:
                        hit += 1
                        break
        return hit / float(nx * ny)

    # -- 기본 요소 -------------------------------------------------------------
    @staticmethod
    def _arrow_adj(rect):
        ss = max(0.1, min(rect.w, rect.h))
        return min(0.5, ARROW_DEPTH / ss)

    def box(self, rect, fill=None, line=None, line_w=0.75, shape="rect", dash=None):
        """빈 상자. shape: rect | oval | chevron | pentagon | triangle_down | triangle_right

        내지의 사각형은 모두 각진 것만 쓴다. 모서리가 둥근 사각형은 그리지 않는다
        (shape="round" 를 줘도 각진 사각형으로 그린다)."""
        kind = {
            "rect": MSO_SHAPE.RECTANGLE, "round": MSO_SHAPE.RECTANGLE, "oval": MSO_SHAPE.OVAL,
            "chevron": MSO_SHAPE.CHEVRON, "pentagon": MSO_SHAPE.PENTAGON,
            "triangle_down": MSO_SHAPE.FLOWCHART_MERGE, "triangle_right": MSO_SHAPE.ISOSCELES_TRIANGLE,
        }[shape]
        sh = self.slide.shapes.add_shape(kind, Cm(rect.x), Cm(rect.y), Cm(rect.w), Cm(rect.h))
        if shape in ("chevron", "pentagon"):  # 뾰족한 부분을 얕게 잡아 글 자리를 남긴다
            sh.adjustments[0] = self._arrow_adj(rect)
        if shape == "triangle_right":
            sh.rotation = 90
        _style_shape(sh, fill, line, line_w, dash)
        self._mark(rect)
        return sh

    def text(self, rect, paras, size=11, weight="normal", color="text_gray", align="l", anchor="t",
             line_spacing=1.15, inset=(0.15, 0.08), fill=None, line=None, line_w=0.75, shape="rect",
             fit=True, min_size=9):
        """글상자. fill/line 을 주면 색 상자 안의 글이 된다.

        fit=True 면 넘칠 때 크기를 2pt 씩 min_size 까지 내린다(내지 요소 크기는 상황에 따라 조정 가능).
        그래도 넘치면 warnings 에 남는다 - 글을 줄이거나 영역을 다시 나눈다.
        """
        paras = _as_paras(paras)
        size = odd(size)
        if fill in DARK and color == "text_gray":
            color = "white"
        # 도형마다 글이 들어가는 영역이 다르다(화살표 · 타원은 사각형보다 좁다)
        adj = self._arrow_adj(rect) if shape in ("chevron", "pentagon") else None
        geo_w, geo_h = geom_text_box(_PRST.get(shape, "rect"), rect.w, rect.h, adj) if (fill or line) else (rect.w, rect.h)
        inner_w = max(0.2, geo_w - 2 * inset[0])
        inner_h = geo_h - 2 * inset[1]
        while True:
            need = _est_paras_height(paras, inner_w, size, line_spacing)
            if need <= inner_h or not fit or size - 2 < min_size:
                break
            shrink = [p for p in paras if p.size]
            size -= 2
            for p in shrink:
                p.size = max(min_size, odd(p.size) - 2)
        if need > inner_h * 1.03:
            where = "상자" if shape in ("rect", "round") else "도형(%s, 글 너비 %.1fcm)" % (shape, inner_w)
            self.warnings.append("글이 %s을/를 넘칩니다(필요 %.1fcm > 높이 %.1fcm, %dpt): %r"
                                 % (where, need, inner_h, size, paras[0].plain[:24]))
        if fill or line:
            sh = self.box(rect, fill, line, line_w, shape)
        else:
            sh = self.slide.shapes.add_textbox(Cm(rect.x), Cm(rect.y), Cm(rect.w), Cm(rect.h))
            self._mark(rect)
        tf = sh.text_frame
        tf.word_wrap = True
        bp = tf._txBody.find(qn("a:bodyPr"))
        for ch in list(bp):
            bp.remove(ch)
        bp.set("lIns", str(int(Cm(inset[0]))))
        bp.set("rIns", str(int(Cm(inset[0]))))
        bp.set("tIns", str(int(Cm(inset[1]))))
        bp.set("bIns", str(int(Cm(inset[1]))))
        bp.set("anchor", {"t": "t", "m": "ctr", "ctr": "ctr", "c": "ctr", "b": "b"}[anchor])
        bp.set("wrap", "square")
        _sub(bp, "a:noAutofit")
        _fill_txbody(tf._txBody, paras, size, weight, color, align, line_spacing)
        return sh

    def bullets(self, rect, items, size=11, bullet="•", sub_bullet="‒", head_weight="medium", **kw):
        """항목 목록. items: 문자열 | (문자열, 단계) | P.  단계 0=•, 1=‒, "h"=소제목(Medium, 불릿 없음)."""
        paras = []
        for it in items:
            if isinstance(it, P):
                paras.append(it)
                continue
            t, lv = (it, 0) if isinstance(it, str) else it
            if lv == "h":
                paras.append(P(t, size=size + 2, weight=head_weight, color="main_blue",
                               space_before=4 if paras else 0))
            elif lv == 0:
                paras.append(P(t, bullet=bullet, level=0, space_before=2))
            else:
                paras.append(P(t, bullet=sub_bullet, level=int(lv)))
        return self.text(rect, paras, size=size, **kw)

    def rule(self, x1, y1, x2, y2, color_="mild_gray", weight=0.75, dash=None):
        """선. 수평 · 수직 구분선용."""
        ln = self.slide.shapes.add_connector(1, Cm(x1), Cm(y1), Cm(x2), Cm(y2))
        st = ln._element.find(qn("p:style"))
        if st is not None:
            ln._element.remove(st)
        ln.line.color.rgb = _rgb(color(color_))
        ln.line.width = Pt(weight)
        if dash:
            _sub(ln._element.find(".//" + qn("a:ln")), "a:prstDash", val=dash)
        return ln

    # -- 조합 요소 -------------------------------------------------------------
    def header(self, rect, text, style="navy", size=13, align="l"):
        """소제목 띠. style: navy | steel | secondary | gray | red | line(띠 없이 ▐ + 밑줄)."""
        if style == "line":
            sh = self.text(rect, [P(text, bullet="▐", weight="medium", color="main_blue")],
                           size=size, anchor="m", fit=False)
            self.rule(rect.x, rect.b, rect.r, rect.b, "mild_gray", 0.75)
            return sh
        fill, fg = {
            "navy": ("main_blue", "white"), "steel": ("steel_blue", "white"),
            "secondary": ("secondary_blue", "white"), "gray": ("table_gray", "text_gray"),
            "red": ("main_red", "white"),
        }[style]
        return self.text(rect, [P(text)], size=size, weight="medium", color=fg, align=align,
                         anchor="m", fill=fill, inset=(0.25, 0.05), fit=False)

    def titled_box(self, rect, title, style="navy", head_h=0.8, body_fill=None, body_line="mild_gray",
                   size=13, gap=0.0):
        """제목 띠 + 내용 상자. 내용 영역(Rect)을 돌려주니 그 안에 text/bullets/table 을 놓는다."""
        head, body = rect.top(head_h, gap)
        self.header(head, title, style=style, size=size)
        self.box(body, fill=body_fill, line=body_line)
        return body.inset(0.15, 0.12)

    def label_row(self, rect, label, label_w=3.0, style="navy", size=13, gap=0.2, vertical=False):
        """왼쪽 라벨 칸 + 오른쪽 내용 영역. 내용 영역(Rect)을 돌려준다.
        style: navy | steel | secondary | gray | blue | red.

        '사업계획 목표 | 표', '추진과제 | 상자들' 처럼 줄 단위로 쌓는 실무 장표의 기본 틀.
        """
        lab, body = rect.left(label_w, gap)
        fill, fg = {
            "navy": ("main_blue", "white"), "steel": ("steel_blue", "white"),
            "secondary": ("secondary_blue", "white"), "gray": ("table_gray", "text_gray"),
            "blue": ("table_blue", "main_blue"), "red": ("main_red", "white"),
        }[style]
        # 세로쓰기는 한 글자씩 쌓는다. 줄바꿈 · 띄어쓰기가 섞이면 빈 줄이 생기므로 먼저 뺀다.
        txt = "\n".join("".join(str(label).split())) if vertical else label
        self.text(lab, [P(txt)], size=size, weight="medium", color=fg, align="c", anchor="m",
                  fill=fill, fit=True, min_size=9)
        return body

    def kpi(self, rect, value, caption=None, style="navy", value_size=33):
        """큰 숫자 카드. 값은 한 줄에 들어가야 한다(두 줄로 꺾인 큰 숫자는 읽기 어렵다).

        넘침은 두 가지를 본다: ① 값이 카드 너비에서 한 줄을 넘는가 ② 값 + 설명이 카드 높이를 넘는가(text 가 확인).
        넘치면 경고에 한 줄에 들어가는 value_size 를 함께 알려 준다. 크기를 자동으로 줄이지는 않는다.
        """
        fill, fg, sub = {"navy": ("main_blue", "white", "mild_blue"),
                         "steel": ("steel_blue", "white", "table_blue"),
                         "light": ("table_blue", "main_blue", "steel_blue")}[style]
        value_size = odd(value_size)
        inner_w = rect.w - 2 * 0.15
        if est_lines(value, inner_w, value_size) > 1:
            fit = next((s for s in range(value_size - 2, 20, -2) if est_lines(value, inner_w, s) == 1), None)
            hint = ("value_size=%d 이하로 내리거나" % fit) if fit else "값을 줄이거나(예: 단위를 설명으로 옮김)"
            self.warnings.append("숫자 카드 값이 한 줄을 넘습니다(너비 %.1fcm, %dpt): %r → %s 카드를 넓히세요."
                                 % (rect.w, value_size, str(value)[:20], hint))
        if caption and est_lines(caption, inner_w, 9) > 2:
            self.warnings.append("숫자 카드 설명이 두 줄을 넘습니다: %r → 설명을 줄이세요." % str(caption)[:24])
        paras = [P(value, size=value_size, weight="bold", color=fg, align="c")]
        if caption:
            paras.append(P(caption, size=9, color=sub, align="c", space_before=2))
        return self.text(rect, paras, size=value_size, anchor="m", fill=fill, shape="rect",
                         fit=False, line_spacing=1.0)

    def takeaway(self, rect, text, style="blue", size=13):
        """장표 맨 아래 결론 · 시사점 띠. 기본으로 넣지 않는다.

        장의 결론은 Action title이 말한다. Action title과 다른 내용(다음 조치 · 시사점 ·
        의사결정 요청)이 자료에 있을 때만 쓴다. 빈 곳을 채우는 용도로 쓰지 않는다."""
        fill, fg = {"blue": ("table_blue", "main_blue"), "navy": ("main_blue", "white"),
                    "yellow": ("table_yellow", "text_gray"), "gray": ("table_gray", "text_gray"),
                    "mustard": ("mustard", "text_gray")}[style]  # mustard = 내지 예시 4쪽 견본의 결론 띠 색
        return self.text(rect, _as_paras(text), size=size, weight="medium", color=fg, align="c",
                         anchor="m", fill=fill, min_size=9)

    def note(self, rect, text, size=9, align="l", color_="secondary_gray"):
        """각주 · 출처 · 단위 표기. 예: '※ VAT 별도', '(단위: 백만원)' (align='r')."""
        return self.text(rect, _as_paras(text), size=size, color=color_, align=align, anchor="m",
                         fit=False, inset=(0.05, 0.02))

    def flow(self, rect, steps, style="steel", size=11, gap=0.15):
        """가로 단계 흐름(오각형 화살표). steps: 문자열 목록."""
        fills = {"navy": "main_blue", "steel": "steel_blue", "secondary": "secondary_blue"}[style]
        out = []
        for i, (r, s) in enumerate(zip(rect.cols(len(steps), gap), steps)):
            out.append(self.text(r, [P(s)], size=size, weight="medium", color="white", align="c",
                                 anchor="m", fill=fills, shape="pentagon" if i == 0 else "chevron",
                                 inset=(0.1, 0.05), min_size=9))  # 좌우 여백은 화살표 모양이 이미 잡는다
        return out

    def bars(self, rect, items, label_w=3.6, value_w=1.5, size=9, emphasis=3, unit="", max_value=None):
        """가로 막대 순위. items: [(이름, 값), ...]. 위에서 emphasis 개는 Main blue, 나머지는 연한 색."""
        n = len(items)
        top = max_value or max(v for _, v in items) or 1
        rows = rect.rows(n, gap=0.12)
        track_w = rect.w - label_w - value_w - 0.3
        for i, (r, (name, v)) in enumerate(zip(rows, items)):
            self.text(Rect(r.x, r.y, label_w, r.h), [P(name)], size=size, align="r", anchor="m", fit=False)
            bh = min(r.h * 0.62, 0.7)
            by = r.y + (r.h - bh) / 2
            bx = r.x + label_w + 0.15
            self.box(Rect(bx, by, track_w, bh), fill="table_gray")
            c = "main_blue" if i < emphasis else ("secondary_blue" if i < emphasis * 2 else "mild_gray")
            self.box(Rect(bx, by, max(0.05, track_w * float(v) / top), bh), fill=c)
            self.text(Rect(bx + track_w + 0.15, r.y, value_w, r.h), [P("%s%s" % (_fmt(v), unit))],
                      size=size, weight="medium", color="main_blue" if i < emphasis else "secondary_gray",
                      anchor="m", fit=False)
        self._mark(rect)

    # -- 표 -------------------------------------------------------------------
    def table(self, rect, data, style="navy", header_rows=1, col_widths=None, align=None, size=9,
              header_size=None, label_cols=0, total_row=False, highlight_cols=(), highlight_rows=(),
              merges=(), row_h=None, header_h=None, fit_rows=True, subtotal_rows=()):
        """표. rect 높이를 행 수로 나눠 꽉 채운다(fit_rows). 표 스타일 · 테두리는 모두 직접 지정한다.

        data: 행 목록(헤더 포함). 셀은 문자열 또는 P.
        style: 머리글 바탕. navy | steel | gray(Mild gray + Main blue 글자) | blue(Table blue + Main blue 글자)
               | lightgray(Table gray + Text gray 글자) | line(머리글 바탕 없이 굵은 위아래 선).
        subtotal_rows: 소계 행 번호(0부터, 머리글 포함). Table gray 바탕 + Medium.
        col_widths: 비율 목록(고정은 "2.5cm").  align: 열별 "l"/"c"/"r" (기본: 첫 열 l, 숫자 r, 그 외 c).
        label_cols: 왼쪽 몇 열을 구분 열(Table blue)로 칠할지.  total_row: 마지막 행을 합계(Table yellow)로.
        highlight_cols/rows: 강조(Table yellow) 열 · 행 번호.  merges: [(r0, c0, r1, c1), ...].
        """
        nrows, ncols = len(data), max(len(r) for r in data)
        size = odd(size)
        hsize = odd(header_size or size)
        gf = self.slide.shapes.add_table(nrows, ncols, Cm(rect.x), Cm(rect.y), Cm(rect.w), Cm(rect.h))
        tbl = gf.table
        tblPr = tbl._tbl.tblPr
        for k in ("firstRow", "bandRow", "firstCol", "lastRow", "lastCol", "bandCol"):
            tblPr.set(k, "0")
        for ch in list(tblPr):
            tblPr.remove(ch)

        ws = Rect._split(rect.w, col_widths or ncols, 0)
        for c, w in enumerate(ws):
            tbl.columns[c].width = Cm(w)
        if row_h:
            hs = [row_h] * nrows
        else:
            hh = header_h or None
            if hh and fit_rows:
                rest = (rect.h - hh * header_rows) / max(1, nrows - header_rows)
                hs = [hh] * header_rows + [rest] * (nrows - header_rows)
            else:
                hs = [rect.h / nrows] * nrows
        for r, h in enumerate(hs):
            tbl.rows[r].height = Cm(h)

        head_fill, head_fg = {"navy": ("main_blue", "white"), "steel": ("steel_blue", "white"),
                              "gray": ("mild_gray", "main_blue"), "blue": ("table_blue", "main_blue"),
                              "lightgray": ("table_gray", "text_gray"), "line": (None, "main_blue")}[style]
        thin, thick = ("mild_gray", 0.25), ("text_gray", 0.75)
        skip = set()
        for (r0, c0, r1, c1) in merges:
            tbl.cell(r0, c0).merge(tbl.cell(r1, c1))
            for rr in range(r0, r1 + 1):
                for cc in range(c0, c1 + 1):
                    if (rr, cc) != (r0, c0):
                        skip.add((rr, cc))

        for r in range(nrows):
            is_head = r < header_rows
            is_total = total_row and r == nrows - 1
            for c in range(ncols):
                cell = tbl.cell(r, c)
                raw = data[r][c] if c < len(data[r]) else ""
                para = raw if isinstance(raw, P) else P("" if raw is None else str(raw))
                if is_head:
                    fill, fg, wt, al, sz = head_fill, head_fg, "medium", "c", hsize
                else:
                    fill, fg, wt, sz = None, "text_gray", "normal", size
                    if align:
                        al = align[c]
                    elif c == 0:
                        al = "l"
                    elif _is_number(para.plain):
                        al = "r"
                    else:
                        al = "c"
                    if c < label_cols:
                        fill, wt = "table_blue", "medium"
                    if r in subtotal_rows:
                        fill, wt = "table_gray", "medium"
                    if c in highlight_cols or r in highlight_rows:
                        fill = "table_yellow"
                    if is_total:
                        fill, wt = "table_yellow", "medium"
                top = thick if r == 0 or r == header_rows else thin
                bot = thick if r == nrows - 1 else thin
                left = None if c == 0 else (("white", 0.25) if is_head and head_fill else thin)
                right = None if c == ncols - 1 else (("white", 0.25) if is_head and head_fill else thin)
                _cell_format(cell, fill, left, right, top, bot)
                if (r, c) in skip:
                    continue
                if para.align is None:
                    para.align = al
                _fill_txbody(cell._tc.txBody, [para], sz, para.weight or wt, para.color or fg, al, 1.05)
                span = 1
                gs = cell._tc.get("gridSpan")
                if gs:
                    span = int(gs)
                cw = sum(ws[c:c + span]) - 0.3
                rs = int(cell._tc.get("rowSpan") or 1)
                need = est_lines(para.plain, max(0.4, cw), odd(para.size or sz)) * odd(para.size or sz) \
                    * PT_CM * 1.05 * 1.18 + 0.12
                if need > sum(hs[r:r + rs]) * 1.04:
                    self.warnings.append("표 칸이 넘칩니다(r%d c%d, 필요 %.2fcm > %.2fcm): %r"
                                         % (r, c, need, sum(hs[r:r + rs]), para.plain[:18]))
        self._mark(rect)
        return gf

    # -- 차트 -----------------------------------------------------------------
    def chart(self, rect, kind, categories, series, size=9, legend=None, labels=True, number_format="#,##0",
              colors=None):
        """기본 차트. kind: column | stacked | bar | line | pie.  series: {"이름": [값...], ...}.

        색은 팔레트 순서(SERIES_COLORS)로 칠한다. pie 는 조각마다 색을 준다.
        """
        ct = {"column": XL_CHART_TYPE.COLUMN_CLUSTERED, "stacked": XL_CHART_TYPE.COLUMN_STACKED,
              "bar": XL_CHART_TYPE.BAR_CLUSTERED, "line": XL_CHART_TYPE.LINE_MARKERS,
              "pie": XL_CHART_TYPE.PIE}[kind]
        cd = CategoryChartData()
        cd.categories = list(categories)
        for name, vals in series.items():
            cd.add_series(name, list(vals))
        gf = self.slide.shapes.add_chart(ct, Cm(rect.x), Cm(rect.y), Cm(rect.w), Cm(rect.h), cd)
        ch = gf.chart
        size = odd(size)
        ch.font.size = Pt(size)
        ch.font.name = FONTS["normal"]
        ch.font.color.rgb = _rgb(PALETTE["text_gray"])
        for d in ch._chartSpace.iter(qn("a:defRPr")):
            if d.find(qn("a:ea")) is None:
                _sub(d, "a:ea", typeface=FONTS["normal"])
        cols = [color(c) for c in (colors or SERIES_COLORS)]
        plot = ch.plots[0]
        if kind == "pie":
            ser = plot.series[0]
            for i in range(len(categories)):
                pt = ser.points[i]
                pt.format.fill.solid()
                pt.format.fill.fore_color.rgb = _rgb(cols[i % len(cols)])
        else:
            for i, ser in enumerate(plot.series):
                c = _rgb(cols[i % len(cols)])
                if kind == "line":
                    ser.format.line.color.rgb = c
                    ser.format.line.width = Pt(2.25)
                    ser.marker.format.fill.solid()
                    ser.marker.format.fill.fore_color.rgb = c
                    ser.marker.format.line.color.rgb = c
                    ser.smooth = False
                else:
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = c
            va = ch.value_axis
            va.has_major_gridlines = True
            va.major_gridlines.format.line.color.rgb = _rgb(PALETTE["table_gray"])
            va.major_gridlines.format.line.width = Pt(0.5)
            va.format.line.fill.background()
            va.tick_labels.number_format = number_format
            va.tick_labels.number_format_is_linked = False
            ch.category_axis.format.line.color.rgb = _rgb(PALETTE["mild_gray"])
            if kind in ("column", "stacked", "bar"):
                plot.gap_width = 80
        if labels:
            plot.has_data_labels = True
            dl = plot.data_labels
            dl.number_format = number_format
            dl.number_format_is_linked = False
            dl.font.size = Pt(size)
            dl.font.name = FONTS["normal"]
            dl.font.color.rgb = _rgb(PALETTE["text_gray"] if kind != "stacked" else PALETTE["white"])
        want_legend = legend if legend is not None else (len(series) > 1 or kind == "pie")
        ch.has_legend = bool(want_legend)
        if want_legend:
            ch.legend.position = XL_LEGEND_POSITION.BOTTOM
            ch.legend.include_in_layout = False
            ch.legend.font.size = Pt(size)
            ch.legend.font.name = FONTS["normal"]
        ch.has_title = False
        self._mark(rect)
        return gf


def _fmt(v):
    if isinstance(v, float) and not v.is_integer():
        return ("%.2f" % v).rstrip("0").rstrip(".")
    try:
        return "{:,}".format(int(v))
    except (TypeError, ValueError):
        return str(v)


def _is_number(s):
    s = s.strip()
    return bool(s) and bool(re.match(r"^[\s△▲▼+\-−(]*[\d,]+(\.\d+)?\s*[%)\w가-힣]{0,3}$", s)) \
        and bool(re.search(r"\d", s))


def _cell_format(cell, fill, left, right, top, bottom, mar=(0.15, 0.04)):
    """셀 테두리 · 바탕 · 여백을 XML 로 직접 쓴다(표 스타일에 기대지 않는다)."""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    for ch in list(tcPr):
        tcPr.remove(ch)
    tcPr.set("marL", str(int(Cm(mar[0]))))
    tcPr.set("marR", str(int(Cm(mar[0]))))
    tcPr.set("marT", str(int(Cm(mar[1]))))
    tcPr.set("marB", str(int(Cm(mar[1]))))
    tcPr.set("anchor", "ctr")
    for tag, spec in (("a:lnL", left), ("a:lnR", right), ("a:lnT", top), ("a:lnB", bottom)):
        ln = _sub(tcPr, tag)
        if spec is None:
            ln.set("w", "0")
            _sub(ln, "a:noFill")
        else:
            ln.set("w", str(int(Pt(spec[1]))))
            ln.set("cap", "flat")
            ln.set("cmpd", "sng")
            ln.set("algn", "ctr")
            _solid(ln, color(spec[0]))
            _sub(ln, "a:prstDash", val="solid")
    if fill:
        _solid(tcPr, color(fill))
    else:
        _sub(tcPr, "a:noFill")
