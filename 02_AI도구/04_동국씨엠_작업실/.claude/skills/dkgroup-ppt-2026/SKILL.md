---
name: dkgroup-ppt-2026
description: 동국제강그룹 8개사(동국제강그룹 · 동국홀딩스 · 동국제강 · 동국씨엠 · 아주스틸 · 인터지스 · 동국시스템즈 · 페럼인프라)의 가로형 PPT 기본 양식으로 보고용 PPT(.pptx)를 만든다. 사명만 정하면 그 회사 양식(표지 · 간지 · 내지 · 로고)을 쓰고, 색은 문서 작성 가이드라인 13색, 글꼴은 본고딕 3종, 내지는 표와 글상자로 한 장을 꽉 채운 실무형 장표로 짠다. 사용자가 "dkgroup-ppt-2026"를 말하거나, 그룹사 이름과 함께 "회사 양식 PPT", "그룹 양식으로 보고서", "OO(사명) 양식으로 장표 만들어 줘", "이 자료(pdf · md · xlsx · 메모)를 회사 양식 ppt로" 처럼 그룹사 기본 양식 PPT를 요청할 때 쓴다.
---

# dkgroup-ppt-2026 — 그룹사 기본 양식 PPT

> **이 실습용 복사본 (동국씨엠 AI 활용교육)**: 동국씨엠 양식(`assets/dongkuk-cm.pptx`)만 들어 있다. 사명은 '동국씨엠'으로 쓴다. 다른 사명을 요청받으면 이 복사본에는 그 양식이 없다고 알리고 동국씨엠 양식으로 만들지 묻는다.
> 아래 명령의 `python`은 작업 폴더의 `09_사전 점검 (열지 않아도 됨)/python/python.exe`로 바꿔 실행한다(python-pptx가 들어 있다. pip 설치를 하지 않는다). `<스킬>`은 `.claude/skills/dkgroup-ppt-2026`이다.
> 결과 pptx와 `build.py`는 `01_보고서/결과물/`에 만든다. 장 수를 말하지 않으면 표지 1장, 목차 1장, 내지 2장으로 만들고 장별 간지는 넣지 않는다(대신 `deck.chapter(n)`). 화면 그림(`render_preview.py`)은 사용자가 말할 때만 뽑는다.
> 본고딕이 없으면 `install_fonts.py`로 설치한다. 막히면 `00_사전 점검.bat`을 열어 본고딕 줄의 "글꼴 설치"를 누르라고 안내한다.

사명 하나와 내용만 받으면 그 회사의 기본 양식으로 보고 PPT를 만든다.
양식 · 색 · 글꼴 · 내지 구성은 미리 분석해 `references/` 에 정리해 두었다. **원자료(양식 pptx, 가이드라인 pdf, 샘플)를 다시 열어 분석하지 않는다.** 필요한 문서만 골라 읽는다.

| 문서 | 언제 읽나 |
|---|---|
| `references/배치패턴.md` | **장표를 짜기 전에 항상.** 한 장을 꽉 채우는 틀 8가지, 표와 글상자를 맞추는 법 |
| `references/내지규칙.md` | 구성요소와 글자 크기를 정할 때. `dkppt` 메서드 표 |
| `references/색상규칙.md` | 색을 고를 때, 원자료의 색을 팔레트 색으로 바꿀 때 |
| `references/양식규칙.md` | 레이아웃 · 개체 틀 · 본문 영역 수치가 필요할 때 |
| `references/분석기록.md` | 원자료가 바뀌어 다시 분석해야 하는지 확인할 때 |

## 지켜야 할 다섯 가지

1. **색은 가이드라인 13색(+흰색)만.** 원자료에 다른 색이 있어도 가장 가까운 팔레트 색으로 바꾼다. 테마색을 밝게 · 어둡게 조정한 색, 그라데이션, 투명도도 팔레트 밖이다.
2. **글꼴은 본고딕 Normal · Medium · Bold만.** 굵기는 글꼴로 정하고 굵게(B)는 쓰지 않는다. PC에 없으면 먼저 설치한다.
3. **바탕은 회사 기본 양식.** 사명으로 양식 파일이 정해지고, 로고는 그 양식 레이아웃에 든 것만 쓴다. 로고 그림을 따로 넣지 않는다.
4. **글자 크기.** 양식 개체 틀(표지 제목 32, Main Title 19, Action title 17, 본문 틀 16/14/12, 간지 16, 작성자 8)은 그대로 둔다. 직접 그리는 내지 요소는 홀수만 쓰고(15 · 13 · 11 · 9 · 7, 숫자 카드 값은 33), 넘칠 때만 줄일 수 있다.
5. **한 장을 꽉 채운다.** 표와 글상자를 맞물려 본문 영역 끝까지 쓴다. 결론은 Action title에, 근거는 본문에.

1 ~ 4는 `scripts/dkppt.py`가 코드로 막는다(팔레트 밖 색은 오류, 짝수 크기는 홀수로 내림, 개체 틀에는 글자만 넣음). 그래서 **python-pptx를 직접 쓰지 말고 `dkppt`로 만든다.** 5는 사람이 짜야 한다.

## 순서

### 0. 사명과 기본 정보

필요한 것: **사명**(8개사 중 하나), **팀명**(표지 · 작성자 표기), 날짜(없으면 오늘), 내용 자료.
사명이 없으면 그것만 묻는다. 나머지는 자료에서 찾거나 합리적으로 정하고, 끝에 무엇을 정했는지 알린다.
8개사에 없는 사명이면 동국제강그룹 양식을 쓰고 그렇게 했다고 알린다.

### 1. 글꼴 확인

```bash
python <스킬>/scripts/install_fonts.py
```

본고딕 3종이 없으면 현재 사용자 글꼴로 설치한다(관리자 권한 불필요). 설치했다면 PowerPoint를 다시 열어야 보인다고 알린다.
`python-pptx`가 없으면 `pip install python-pptx`.

### 2. 내용을 장표 단위로 나눈다

- 표지: 양식에 부제 자리가 없다. 원본 부제는 빼고 제목만 쓴다. 제목이 한 줄(32pt, 한글 약 12자)에 들어가면 **줄바꿈 없이 한 줄로** 둔다. 길면 두 줄 안에 들어가게 줄이고, 의미가 끊기지 않는 곳에서 `\n`으로 나눈다(예: "AI 에이전트 '피클' 돌풍과\n플랫폼 생태계 재편").
- 전체: 표지 → 간지(목차) → [장별 간지] → 내지들. **표지 · 목차 · 내지는 반드시 넣는다.** 장별 간지는 선택이다. 분량과 장 수를 보고 넣을지 정한다.
- 내지 한 장 = 결론 하나. 제목(Main Title)은 주제, **Action title은 그 장의 결론을 수치와 함께 한두 줄**로 쓴다.
- `references/배치패턴.md` 의 틀 A ~ H 중 근거의 수와 종류에 맞는 것을 장마다 고른다.
- 자료가 한 장에 넘치면 장을 나누고, 모자라면 옆 장과 합친다. 반쯤 빈 장을 만들지 않는다.
- 자료에 없는 수치를 지어내지 않는다. 비어 있는 값은 "확인 필요"로 두고 끝에 알린다.

### 3. 빌드 스크립트를 쓰고 실행한다

작업 폴더에 `build.py`를 만든다. 단위는 전부 cm.

```python
import sys
sys.path.insert(0, r"<스킬>/scripts")
from dkppt import Deck, P, Rect

deck = Deck("동국시스템즈", team="OO팀", date="2026.11.30")   # author="홍길동" 을 주면 작성자_OO팀 홍길동
deck.cover("2026년 OO 결과 보고")                              # variant: white_small(기본) · white_big · white_clean · color_small · color_big · color_clean
chapters = ["추진 개요", "운영 결과", "향후 계획"]
deck.contents(chapters)                                        # 목차. 오른쪽 쪽 범위("03 – 05")는 저장할 때 자동으로 채운다
deck.contents(chapters, current=0)                             # 1장 간지(그 줄을 띠로 강조). 장별 간지를 안 넣으면 대신 deck.chapter(0)
# ↑ 이 예시는 1장만 보여 준다. 실제로는 장마다 간지(current=n) 또는 deck.chapter(n)을 넣고 그 뒤에 그 장의 내지를 만든다

pg = deck.page("추진 개요", action="20차수 800명이 수료했고 만족도는 4.6점으로 목표(4.5점)를 넘었습니다.")
rows = pg.area.rows([1, 2.2, 2], gap=0.25)                     # 비율로 나눈다. "3.2cm" 처럼 고정값도 섞을 수 있다

body = pg.label_row(rows[0], "교육 목적")                       # 왼쪽 라벨 칸 + 오른쪽 내용 영역
pg.bullets(body, ["전 그룹사 직원의 생성형 AI 활용 역량 강화", ("실습 중심 2개 과정 운영", 1)], line="mild_gray")

body = pg.label_row(rows[1], "운영 현황")
unit, tb = body.top(0.5, gap=0.05)                             # 단위 줄(9pt)은 0.5cm. 더 낮으면 넘침 경고가 난다
pg.note(unit, "(단위: 명)", align="r")
pg.table(tb, [["구분", "방식", "차수", "수료 인원"],
              ["Basic", "1박 2일", "16", "640"],
              ["Advanced", "1일", "4", "160"],
              ["합계", "", "20", "800"]], label_cols=1, total_row=True, size=11)

body = pg.label_row(rows[2], "집행 비용", style="steel")
left, right = body.cols([1.4, 1], gap=0.3)
pg.table(left, [...], style="line", highlight_cols=(3,))      # [...] 자리에 표 데이터(행 목록)를 넣는다
pg.kpi(right, "90%", "예산 집행률")

deck.save("결과.pptx")                                          # 넘침 · 채움 부족 경고를 함께 출력한다
```

핵심은 **`pg.area`를 `Rect`로 나누고, 나눈 칸에 요소를 넣는 것**이다. 좌표를 손으로 적지 않으면 끝선이 저절로 맞고 영역을 벗어나지 않는다.

`Rect` 나누기: `cols(parts, gap)` · `rows(parts, gap)` · `top(h, gap)` · `bottom(h, gap)` · `left(w, gap)` · `right(w, gap)` · `inset(dx, dy)`.
`parts`는 개수(`3`) 또는 목록(`[2, 1, "3.2cm"]`). 숫자는 비율, `"cm"`가 붙은 글자는 고정 크기다.
`top/bottom/left/right`의 첫 인자는 떼어 낼 크기(cm)라 늘 고정값이다. `0.5`와 `"0.5cm"`는 같고, 비율은 받지 않는다. 돌려주는 값은 화면 순서대로다: `top`·`left`는 `(뗀 칸, 나머지)`, `bottom`·`right`는 `(나머지, 뗀 칸)`.

**목차 쪽 범위는 빌더가 채운다.** `contents()`의 `pages`는 기본이 `"auto"`다. 저장할 때 장마다 첫 내지 ~ 끝 내지의 쪽 번호를 넣는다(한 장뿐이면 "08"). 빌더는 장의 시작을 두 가지로 안다: 장별 간지 `contents(…, current=n)`, 또는 간지 없이 그 장의 첫 내지 앞에 `deck.chapter(n)`(n은 0부터). 둘 다 없으면 쪽 범위 칸을 지운다. 내지가 하나도 없는 장이 있으면 경고한다. 쪽 번호를 손으로 적지 않는다(장을 합치거나 빼면 틀린 번호가 남는다). 쪽 범위를 빼려면 `pages=None`, 손으로 줄 때는 장마다 하나씩 목록으로 준다(`["03 – 05", "06 – 09"]`). 목차에 없는 부록 · 참고 자료 내지 앞에는 `deck.chapter(None)`을 넣는다(넣지 않으면 마지막 장의 쪽 범위에 부록까지 들어간다).

요소(자세한 기본값은 `references/내지규칙.md` §4):

| 메서드 | 쓰임 |
|---|---|
| `pg.header(rect, 글, style="navy")` | 제목 띠. `navy · steel · secondary · gray · red · line` |
| `pg.titled_box(rect, 제목, style, body_fill, body_line)` | 제목 띠 + 내용 상자. `style`은 `header`와 같다. **내용 영역 Rect를 돌려준다** |
| `pg.label_row(rect, 라벨, label_w=3.0, style, vertical=False)` | 왼쪽 라벨 칸. `navy · steel · secondary · gray · blue · red`. **오른쪽 내용 영역 Rect를 돌려준다**. 라벨이 길면 `\n`으로 나눈다(`"사업계획\n목표"`). 칸이 1.6cm 이하로 좁으면 `vertical=True`(한 글자씩 세로로) |
| `pg.text(rect, 문단들, size=11, weight, color, align, anchor, fill, line)` | 글상자 · 색 상자. 넘치면 `min_size`(9)까지 줄인다 |
| `pg.bullets(rect, 항목들, size=11)` | 목록. `"글"`=•, `("글", 1)`=‒, `("글", "h")`=소제목 |
| `pg.table(rect, data, style, col_widths, align, size=9, header_size, label_cols, total_row, highlight_cols, highlight_rows, merges, header_rows, header_h, row_h, subtotal_rows)` | 표. 머리글 `style`: `navy · steel · gray`(Mild gray) `· blue`(Table blue + Main blue 글자) `· lightgray`(Table gray) `· line`. `label_cols`=구분 열(Table blue), `subtotal_rows`=소계 행(Table gray), `total_row`=합계 행(Table yellow). 높이를 행 수로 나눠 채운다. `header_size`는 머리글 글자 크기(비우면 `size`와 같음), `header_h`는 머리글 행 높이(cm). `merges=[(r0, c0, r1, c1)]`는 0부터 세고 머리글 행도 센다. **끝 칸을 포함한다**: `(0, 1, 0, 3)`은 0행 1 · 2 · 3열 세 칸. 합쳐진 칸의 글자는 왼쪽 위 칸 것만 나오므로 나머지는 `""`로 둔다 |
| `pg.chart(rect, kind, 항목들, {"계열": [값]})` | `column · stacked · bar · line · pie` |
| `pg.bars(rect, [(이름, 값)], unit)` | 가로 막대 순위 |
| `pg.kpi(rect, 값, 설명, style, value_size=33)` · `pg.flow(rect, 단계들)` | 큰 숫자 카드 · 단계 화살표. 숫자 카드 `style`은 `navy`(남색 바탕) · `steel` · `light`(연한 파랑 바탕 + 남색 글자). 값은 한 줄에 들어가야 한다. 33pt에서 숫자 · 기호 한 글자에 약 0.6cm, 한글 한 글자에 약 1.2cm로 카드 너비를 잡는다(`1,234억` ≈ 4.4cm). 넘치면 경고가 들어갈 크기를 알려 준다 |
| `pg.note(rect, 글, align)` | 각주/단위/출처 |
| `pg.takeaway(rect, 글, style="blue")` | 아래 결론 띠. **기본으로 넣지 않는다**(아래 설명). `style`: `blue`(Table blue, 기본) · `navy` · `yellow`(Table yellow) · `gray` · `mustard`(내지 예시 4쪽 견본 색) |
| `pg.box(rect, fill, line, shape)` · `pg.rule(x1, y1, x2, y2)` | 빈 도형 · 선 |

**내지의 사각형은 모두 각진 것만 쓴다.** 상자 · 카드 · 띠 어디에도 모서리가 둥근 사각형을 쓰지 않는다. 빌더의 요소는 모두 각지게 그리고, python-pptx로 직접 도형을 넣을 때도 `ROUNDED_RECTANGLE`을 쓰지 않는다(`check_deck.py`가 오류로 잡는다).
**예외: 간지(목차)의 강조 띠는 둥근 띠 그대로 둔다.** `deck.contents(…, current=n)`이 그리는 띠다. 회사 양식 견본이 그 모양이라 양식을 따른 것이고, 내지 규칙이 아니므로 `check_deck.py`도 간지는 검사하지 않는다. 고치지 않는다.

**결론 띠(`takeaway`)는 기본으로 넣지 않는다.** 장의 결론은 Action title이 이미 말한다. 같은 말을 아래에 한 번 더 적으면 근거가 들어갈 자리만 줄어든다. Action title과 **다른 내용**(다음 조치, 시사점, 의사결정 요청)이 자료에 있을 때만 그 장에 쓴다: `main, foot = pg.area.bottom(1.0, gap=0.25)` → `pg.takeaway(foot, …)`. 자료에 없는 문장을 지어 넣지 않고, 빈 곳을 채우는 용도로도 쓰지 않는다. Action title이 없는 내지에서는 장의 결론을 싣는 자리로 쓸 수 있다.

문단 하나를 세밀하게 정할 때는 `P`: `P("글", size=13, weight="medium", color="main_blue", bullet="•", level=1, align="c")`.
한 문단 안에서 일부만 강조: `P([("전년 대비 ", {}), ("12% 감소", {"color": "main_red", "weight": "medium"})])`.
색 이름: `main_blue · main_red · text_gray · secondary_gray · mild_gray · table_gray · steel_blue · secondary_blue · mild_blue · table_blue · rusty_orange · mustard · table_yellow · white`.

글 위주로만 가는 장은 양식의 본문 틀을 쓸 수 있다: `deck.page(제목, action=…, body=["큰 항목", ("둘째 수준", 1), ("셋째 수준", 2)])`. 이 틀의 크기(16/14/12)는 양식 값이라 바꾸지 않는다.

### 4. 경고를 없앤다

`deck.save()`가 장마다 알려 준다.

- **글이 상자를 넘칩니다 / 표 칸이 넘칩니다** → 글을 줄인다 → 크기를 한 단계 내린다(11 → 9) → 구획 비율을 바꾼다 → 장을 나눈다. 이 순서로.
- **숫자 카드 값이 한 줄을 넘습니다 / 큰 숫자가 한 줄을 넘습니다** → 경고가 알려 준 `value_size`로 내리거나(홀수, 21pt까지) 카드를 넓힌다. 값이 길면("1조 3,000억 달러") 단위를 설명으로 옮긴다. 설명이 두 줄을 넘는다는 경고면 설명을 줄인다.
- **글이 도형(chevron …)을 넘칩니다** → 화살표 · 타원은 글이 들어가는 영역이 겉보기보다 좁다(화살표는 뾰족한 부분만큼 빠진다). 단계 이름을 10자 안팎으로 줄이고 설명은 화살표 아래 글상자로 내린다. 단계 수를 줄이거나 화살표 줄을 넓혀도 된다.
- **본문 영역을 N%만 채웠습니다** → 구획을 영역 끝까지 펴거나, 근거를 하나 더 싣는다. 장식 도형이나 결론 띠로 채우지 않는다. **채우려고 글자를 키우지도 않는다.** 글자가 커지면 한 줄에 들어가는 글자 수가 줄어 한글이 낱말 중간에서 끊긴다.
- **본문 영역을 벗어난 요소** → 좌표를 직접 적은 곳을 `pg.area`에서 나눈 `Rect`로 바꾼다.

줄 수 추정은 근삿값(오차 10% 안팎)이다. 경고가 없어도 칸이 빠듯한 곳은 한 번 더 본다.

### 5. 점검하고 넘긴다

```bash
python <스킬>/scripts/check_deck.py 결과.pptx
```

색 · 글꼴 · 크기 · 배치 · 양식 위반을 슬라이드 번호와 함께 알려 준다. 오류가 0이 될 때까지 `build.py`를 고쳐 다시 만든다.
넘길 때는 ① 파일 위치 ② 쓴 사명 양식과 표지 종류 ③ 스스로 정한 것(팀명 · 날짜 · 장 구성) ④ 자료에 없어 비워 둔 값 ⑤ 남은 경고를 알린다.
PowerPoint에서 한 번 열어 줄바꿈과 넘침을 눈으로 확인해 달라고 덧붙인다(글꼴 폭 추정은 실제 화면과 조금 다를 수 있다).

### 6. 화면으로 확인한다 (선택 — 사용자가 원할 때만)

`check_deck.py`는 줄바꿈을 계산으로 추정한다. 실제 화면에서만 보이는 문제가 있다: 낱말 중간에서 끊긴 줄, 글 몇 줄뿐인 큰 상자, 요소끼리 겹침. 사용자가 화면 확인을 원하면 슬라이드를 그림으로 뽑아 직접 본다.

```bash
python <스킬>/scripts/render_preview.py 결과.pptx          # 결과_미리보기/슬라이드1.PNG ...
```

- **실행 전에 사용자에게 알린다.** PowerPoint 창이 20 ~ 30초 동안 앞으로 나오고, 그동안 키보드 · 마우스를 쓰면 안 된다. 사람이 하는 [다른 이름으로 저장 → PNG → 모든 슬라이드]를 그대로 대신 누르는 방식이다(문서보안 프로그램이 PowerPoint 자동화를 막는 PC에서도 된다).
- 저장된 그림을 Read로 열어 내지를 한 장씩 본다. 볼 것:
  1. 글이 상자 · 화살표 · 표 칸 밖으로 나갔는가
  2. 낱말이 중간에서 끊겼는가(`예\n정`, `Amazo\nn`, 닫는 괄호만 다음 줄) → 열 너비를 바꾸거나, 글자를 한 단계 내리거나, 줄을 직접 나눈다. 글자를 키워서 생긴 끊김이면 원래 크기로 되돌린다
  3. 상자는 큰데 글이 서너 줄뿐인가 → 구획 비율을 바꿔 상자를 줄이거나 근거를 더 싣는다. **채우려고 글자를 키우지 않는다**(한글이 낱말 중간에서 어색하게 끊긴다)
  4. Action title과 결론 띠가 같은 말인가 → 결론 띠를 뺀다
- 고치면 `build.py`를 다시 돌리고 그림도 다시 뽑아 확인한다. 같은 파일이 PowerPoint에 열려 있으면 저장이 막히니 그 창을 먼저 닫는다.
- 스크립트가 실패하면(종료 코드 1) 사용자에게 PowerPoint에서 직접 PNG로 저장해 달라고 하고 그 폴더를 받아 같은 방법으로 본다.

## 자주 틀리는 것

- 내지를 글머리 기호 몇 줄로 끝낸다 → 표 · 수치 · 구획으로 바꿔 영역을 채운다. `references/배치패턴.md` §2.
- Action title에 제목을 한 번 더 쓴다 → 그 장의 결론을 쓴다.
- 원자료의 색(형광 노랑, 파랑 글자, 빨강)을 그대로 옮긴다 → `references/색상규칙.md` §3의 표로 바꾼다.
- 표를 PowerPoint 기본 스타일로 만든다 → `pg.table()`만 쓴다(칸마다 바탕 · 선을 직접 지정한다).
- 양식에 없는 로고 · 장식 그림을 넣는다 → 넣지 않는다. 사용자가 준 본문용 그림만 쓴다.
- 양식 개체 틀의 글자 크기를 줄여 긴 제목을 넣는다 → 제목을 줄인다.
