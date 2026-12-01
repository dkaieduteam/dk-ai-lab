# 그룹 양식 PPT skill (dkgroup-ppt-2026)

동국제강그룹 8개사의 가로형 PPT 기본 양식으로 보고용 PPT를 만드는 skill입니다.
사명만 정하면 그 회사 양식의 표지 · 목차 · 내지 · 로고를 쓰고, 문서 작성 가이드라인 13색과 본고딕 글꼴로 표와 글상자를 짜서 한 장을 꽉 채운 실무형 장표를 만듭니다.

쓸 수 있는 양식: 동국제강그룹 · 동국홀딩스 · 동국제강 · 동국씨엠 · 아주스틸 · 인터지스 · 동국시스템즈 · 페럼인프라

## 다운로드

[dkgroup-ppt-2026-skill.zip 받기 (v2)](https://github.com/dkaieduteam/dk-ai-lab/releases/download/dkgroup-ppt-2026-v2/dkgroup-ppt-2026-skill.zip)

## 설치 방법

1. `dkgroup-ppt-2026-skill.zip`을 받습니다. 압축은 풀지 않습니다.
2. 쓰고 있는 AI 서비스(ChatGPT, Claude 등)의 skill 설치 메뉴에 받은 zip 파일을 그대로 올립니다.
3. 설치가 끝나면 skill 목록에 `dkgroup-ppt-2026`이 보입니다.

skill 메뉴 위치는 서비스마다 다르고 자주 바뀝니다. 찾기 어려우면 쓰는 AI에게 「skill zip 파일 설치하는 방법 알려 줘」라고 물어보면 됩니다.

## 글꼴 설치 (PC에 본고딕이 없을 때)

만든 PPT는 본고딕(Source Han Sans K) Normal · Medium · Bold로 짜여 있습니다. PPT를 열 PC에 이 글꼴이 없으면 다른 글꼴로 바뀌어 줄바꿈과 크기가 양식과 달라 보입니다. 글꼴은 skill zip에 넣지 않고 따로 받습니다.

[본고딕 글꼴 zip 받기](https://github.com/dkaieduteam/dk-ai-lab/releases/download/dkgroup-ppt-2026-fonts-v1/source-han-sans-k-fonts.zip)

1. 위 링크로 글꼴 zip을 받아 압축을 풉니다.
2. `본고딕_글꼴` 폴더의 `.otf` 파일을 더블클릭하고, 열린 창에서 「설치」를 누릅니다. 파일 3개 모두 같은 방법으로 설치합니다.
3. PowerPoint가 열려 있었다면 닫았다가 다시 엽니다.

## 준비

- skill 설치를 지원하는 AI 서비스 (ChatGPT, Claude 등)
- 코드 실행 기능 (Python으로 회사 양식 PPT를 채웁니다)

## 사용법

1. 새 채팅에 PPT로 만들 자료(PDF · 문서 · 엑셀 · 메모)를 올립니다.
2. 「동국제강그룹 양식으로 이 자료를 보고 PPT로 만들어 줘」처럼 사명을 넣어 요청합니다. AI가 `dkgroup-ppt-2026` skill을 불러 작업합니다.
3. AI가 표지 · 목차 · 내지를 만들고, 글 넘침 · 색 · 글자 크기를 스스로 점검합니다.
4. 만든 PPT 파일을 내려받아 PowerPoint에서 열어 확인합니다.

양식 · 색 · 글자 크기 · 배치 기준은 zip 안의 `dkgroup-ppt-2026/references/` 문서에 있습니다. 기준을 바꾸려면 압축을 풀어 이 문서를 고치고, `dkgroup-ppt-2026` 폴더를 다시 zip으로 묶어 설치합니다. 회사 양식 파일이 새로 나오면 `assets/`의 같은 이름 파일을 바꿔 넣습니다.

## 글꼴 라이선스

본고딕(Source Han Sans K)은 Adobe가 SIL Open Font License 1.1로 공개한 글꼴입니다. 라이선스 전문은 글꼴 zip 안의 `LICENSE.txt`에 있습니다.

## 버전 기록

| 버전 | 날짜 | 바뀐 점 |
|---|---|---|
| v2 | 2026-12-01 | 본고딕 글꼴을 skill zip에서 빼고 글꼴 zip으로 따로 올림(skill zip 약 45MB → 약 4MB). 사용법 요청 예시를 동국제강그룹 양식으로 바꿈 |
| v1 | 2026-12-01 | 처음 게시 |
