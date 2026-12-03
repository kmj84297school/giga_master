# 기가 마스터 — 기술·가정 시험 대비

교과서·유인물 사진에 펜으로 표시한 내용을 그대로 옮겨, **공부 앱(태블릿)**과 **퀴즈 앱(폰)**으로 만든 것.

- 열기(GitHub Pages): https://kmj84297school.github.io/giga_master/
  - `#study` 공부 앱, `#quiz` 퀴즈 앱, `#home` 처음 화면
  - 폰·태블릿 브라우저 메뉴에서 **홈 화면에 추가**하면 앱처럼 열리고, 인터넷이 없어도 마지막으로 받은 내용으로 열린다.
- 기록: GitHub Pages에서는 **기기마다 따로** 브라우저에 저장된다(기기끼리 연동 없음).
  같은 기기 안에서는 퀴즈에서 틀린 문제의 근거 항목이 공부 앱에 **약점**으로 뜬다.
- 예전 claude.ai 아티팩트 링크(https://claude.ai/artifact/5KB8G5haUJxhMbNwUjbYQd)는 claude.ai 계정으로 기기끼리 기록이 맞춰지는 버전이다.

## 폴더

| 위치 | 내용 |
|---|---|
| `raw/textbook/`, `raw/handout/` | 원본 사진 |
| `work/parts/*.json` | 사진 한 장마다의 판독 결과(손으로 쓴 원본) |
| `work/skip.json` | 판독은 했지만 items.json에 넣지 않는 항목과 이유 |
| `work/excluded.json` | 지운 흔적으로 보고 뺀 곳(검수 페이지에 나옴) |
| `work/qsrc/*.json` | 문제 원본(단원별, 짧은 키) |
| `work/adv/*.json` | 심화 문제 원본(단원별) — `tools/add_adv.py`가 `work/qsrc`에 붙인다 |
| `work/gen/*.json` | 사실 표(이름 ↔ 빨강 사실). `tools/gen_questions.py`가 `work/qsrc/<번호>g.json` 문제를 만든다 |
| `work/final/*.json` | 시험 직전 대비 원본: 빨간펜 문장(참)과 한 군데만 바꾼 문장(거짓). `tools/gen_final.py`가 `work/qsrc/<번호>f.json`(단원당 50문제)을 만든다 |
| `data/items.json` | 판독 항목 — 두 앱이 같이 쓴다 |
| `data/questions.json` | 문제 — `build_questions.py`가 만든다 |
| `data/units.json` | 단원 순서와 쪽 범위 |
| `web/page.html`, `web/app.js`, `web/figures.js` | 앱 원본(화면·스타일·동작·표그림) |
| `index.html`, `sw.js` | `tools/build_site.py`가 만드는 배포 파일 — 직접 고치지 않는다 |
| `manifest.webmanifest`, `icons/` | 홈 화면에 추가할 때의 이름과 아이콘 |
| `review.html`, `review/` | 판독 검수 페이지와 사진 조각 |
| `tools/` | 스크립트(아래) |

## 판독 규칙(요약)

- 교과서: 빨간 밑줄·동그라미·빨간 손글씨 → red, 파란 밑줄 → blue, 표시 없음 → 제외.
  검은 밑줄이 겹친 곳·뭉개 지운 곳은 지운 것으로 본다. 빨강·파랑이 섞이면 더 긴 색, 비슷하면 red + 검수 목록.
- 유인물: 빨간 표시 → red, `제도규칙-` 4개 절은 전부 red, 나머지는 blue.
- ☆은 등급을 바꾸지 않는다. ☆이 붙은 그 항목 하나만 `star: true`
  (제목 옆 ☆이면 그 제목을 나타내는 묶음 항목). 제목 아래 딸린 항목은 `title_star: true`로 기록만 한다.
- 읽기 어려운 손글씨는 건너뛴다(밑줄 친 내용과 같으므로). 애매한 것은 `confidence: "low"`.
- 자료에 있는 내용만 쓴다. id는 한번 정하면 바꾸지 않는다(문제 id도 마찬가지 — 기록이 id에 붙어 있다).

## 사진을 더 넣을 때 (자료 추가 절차)

1. 새 사진을 `raw/textbook/` 또는 `raw/handout/`에 넣고 Claude에게 파일 이름(순서)을 알려 준다.
2. Claude가 **새 사진만** 판독해 사진마다 `work/parts/<사진>.json`을 만든다(같은 규칙).
3. 새 항목만 이어 붙인다 — 기존 항목과 검수한 내용은 그대로 남는다.
   ```bash
   python -I tools/merge_parts.py
   ```
   새 단원(예: II단원)이 생기면 `data/units.json`에 단원과 쪽 범위를 먼저 넣는다.
4. 확실하지 않은 항목 검수
   ```bash
   python -I tools/make_review.py
   python -I tools/review_server.py
   ```
   브라우저에서 http://127.0.0.1:8765/review.html → 고친 내용은 바로 `work/review_result.json`에 저장된다.
   다 끝나면 Claude에게 “검수 끝”이라고 말한다. Claude가 먼저 바뀔 내용을 보여 주고 반영한다.
   ```bash
   python -I tools/apply_review.py --dry-run
   python -I tools/apply_review.py
   ```
5. 새 red 항목으로 문제를 쓴다(`work/qsrc/<단원>.json`에 이어서, 새 id로). 통째로 외울 표·그림이 있으면 `web/figures.js`에도 추가.
   어려운 문제(심화)는 `work/adv/<단원>.json`에 쓰고 붙인다(id는 `I-101`처럼 100번대).
   나라·시대·유형처럼 같은 종류가 여러 개인 내용은 `work/gen/<단원>.json` 사실 표에 행을 더하면
   ‘다음 설명에 해당하는 것은?’ 문제와 ㄱㄴㄷㄹ 조합 문제가 자동으로 생긴다.
   ```bash
   python -I tools/add_adv.py work/adv/I.json
   python -I tools/gen_questions.py
   python -I tools/build_questions.py
   python -I tools/validate.py --coverage
   ```
   `--coverage`: 모든 red 항목이 문제 하나 이상의 근거인지, star 항목은 3문제 이상인지까지 검사한다.
6. 배포 파일을 다시 만들고 GitHub에 올린다. 기기에 쌓인 기록은 그대로 유지된다(문제 id가 그대로라서).
   ```bash
   python -I tools/build_site.py
   git add -A
   git commit -m "사진 추가분 반영"
   git push
   ```
   1~2분 뒤 GitHub Pages에 반영된다. (아티팩트 버전도 고치려면 Claude가 `web/page.html`을 같은 아티팩트 링크로 다시 게시)

> `merge_parts.py --rebuild`는 처음부터 다시 만드는 명령이라 검수 결과가 사라진다. 검수를 반영한 뒤에는 막혀 있다(`--force`로만 가능).

## 스크립트

| 명령 | 하는 일 |
|---|---|
| `tools/crop.py` | 판독할 때 사진을 바로 세우고 확대 조각으로 자른다 |
| `tools/merge_parts.py` | 판독 결과 → `data/items.json`(새 id만 추가, 유인물↔교과서 쪽 연결) |
| `tools/make_review.py` | 검수용 사진 조각 만들기 |
| `tools/review_server.py` | 검수 페이지 서버(고친 내용 저장). `/app`으로 앱도 미리 볼 수 있다 |
| `tools/apply_review.py` | 검수 결과 반영(확인·고침·빼기·되살리기, 원본은 `work/review_applied/`에 보관) |
| `tools/build_questions.py` | 문제 원본 → `data/questions.json`(등급·출처·별표는 근거 항목에서 계산, `"adv": true`는 심화) |
| `tools/add_adv.py` | `work/adv/<단원>.json`의 심화 문제를 `work/qsrc`에 붙이기(같은 id는 바꿈) |
| `tools/gen_questions.py` | 사실 표 → 해당 찾기 문제 + ㄱㄴㄷㄹ 조합 문제(선지 ㄱ / ㄱ, ㄷ / ㄴ, ㄷ, ㄹ …). 같은 입력이면 늘 같은 결과 |
| `tools/gen_final.py` | `work/final` → 시험 직전 대비 300문제(단원당 적절하지 않은 것 15 · 가장 적절한 것 10 · ㄱㄴㄷ 17 · ㄱㄴㄷㄹ 8). 해설에 바뀐 낱말을 ‘A’가 아니라 ‘B’로 자동 표시 |
| `tools/validate.py` | 보기 5개, 정답 번호, 근거 id, 중복 id, 가릴 말 등 검사 |
| `tools/build_site.py` | `web/page.html` → GitHub Pages용 `index.html`, 오프라인용 `sw.js`(캐시 버전 자동) |

## 기출(1학기 2차, 같은 선생님) 분석 — 문제를 만들 때 따르는 형식

- 30문항 오지선다, 배점 3.9점 8개 + 3.4점 12개 + 2.8점 10개 = 100점. 문항은 교과서 단원 순서.
- 형식: ‘가장 적절한 것/적절하지 않은 것’(문장 5개 중 하나만 다름)이 가장 많고,
  ㄱㄴㄷ 3문장은 선지가 늘 ① ㄱ ② ㄴ ③ ㄱ, ㄴ ④ ㄴ, ㄷ ⑤ ㄱ, ㄴ, ㄷ,
  ㄱㄴㄷㄹ 4문장은 둘만 옳고 선지 ① ㄱ, ㄴ ② ㄱ, ㄷ ③ ㄱ, ㄹ ④ ㄴ, ㄷ ⑤ ㄷ, ㄹ.
  제시문(사례 글)을 읽고 개념 고르기, 그림 보고 추론(사랑의 삼각형 꼭짓점, 제3각법 정면도)도 나온다.
- 함정: 낱말 하나 바꾸기(증편→절편, 좌식→입식, 낮다→높다, 오른쪽→왼쪽, 앞→뒤, 부품도→구상도),
  목록 속 하나만 바꾸기(태국 음식에 카오야, 신에너지에 바이오), 시대·개월·레벨·유형 바꾸기,
  반만 맞는 문장(기억력과 창의성이 감소), 개수(총 7단계, 3가지).
- 파랑 수준의 세부 내용도 선지에 쓴다(서비스용 로봇 분류, 부생 수소, 레벨 4·5 설명, BT 분야 예).
- 시험지에 학교 저작권 표시가 있어 기출 문항 자체는 사이트에 올리지 않고, 같은 형식으로 새로 쓴다.
- 앱: 퀴즈 첫 화면 ‘실전 모의고사 30문항 · 100점’이 위 배점대로 뽑고 채점한다(questions.json의 pt).

## 시험 직전 대비 300문제

- 단원마다 50문제, 빨강 근거만. 오답 선지는 모두 빨간펜 문장에서 **한 군데만** 바꾼 것:
  낱말(증편→절편, 좌식→입식), 목록 속 하나(태국 음식에 카오야), 시기·생애 주기·나라·유형 붙이기,
  방향 뒤집기(높다↔낮다, 증가↔감소, 앞↔뒤), 짝 바꾸기(남자 굴건제복↔여자 대수 장군), 지엽 숫자(총 7단계, 120°, 15°, 1 : 10).
- ㄱㄴㄷ 정답은 ㄱ / ㄴ / ㄱ, ㄴ / ㄴ, ㄷ / ㄱ, ㄴ, ㄷ을 고르게 돌린다(기출에 ‘모두 옳음’이 3번 나옴).
- 기출처럼 그림·제시문 문제도 단원마다 들어 있다(합계 그림 31, 제시문 42):
  - 기존 제시문·그림 문제는 `work/final/<단원>.json`의 `"include"`에 id를 적으면 그대로 들어간다(`build_questions.py`가 final 표시).
  - 새 그림 문제는 `"fig"`가 있는 주제로 쓴다: `"lead"`(그림 설명)와 `"count"`(종류별 개수)를 주면 `<단원>-FG01`처럼 만든다.
    그림 종류: ondol(온돌 구조) · steps(문제 해결 7단계, 빈칸) · ortho(제3각법 배치) · paper(A0 나누기) · ml(기계 학습 3가지) — `web/app.js`의 `qFigure`.
  - 단원 합계가 50이 되도록 새로 만든 문장 문제(`-F01`~)는 앞에서부터 남은 수만큼만 쓴다. 그래서 이미 푼 문제의 id와 내용은 바뀌지 않는다.
- 연습 중 ‘‹ 이전’으로 방금 푼 문제와 해설을 다시 볼 수 있다(답은 바뀌지 않음, ← → 키도 됨).
- 앱 퀴즈 화면의 ‘시험 직전 300문제만 내기’(기본 켜짐)를 켜면 연습·틀린 문제·모의고사가 모두 이 300문제에서 나오고,
  ‘직전 대비 이어 풀기’로 단원 순서대로 25문제씩 안 푼 것부터 푼다.
- 고치는 법: `work/final/<단원>.json`의 문장을 고치고 `python -I tools/gen_final.py` → `build_questions.py` → `build_site.py`.
  거짓 문장에 `[문장, 해설]`로 해설을 직접 달 수 있다(목록 바꾸기처럼 자동 비교가 어색할 때).

## GitHub Pages 배포

- 저장소: https://github.com/kmj84297school/giga_master (`main` 브랜치)
- 저장소 **Settings → Pages → Build and deployment**에서 Source: *Deploy from a branch*, Branch: `main` / `(root)`.
- `raw/`(원본 사진)와 `review/`(검수용 사진 조각)는 용량이 커서 저장소에 올리지 않는다(`.gitignore`). 이 컴퓨터에만 있다.
- 로컬에서 미리 보기: `python -I tools/review_server.py` → http://127.0.0.1:8765/ (서비스 워커는 https에서만 켜진다)

## 기록 저장 구조

`web/app.js`의 `Remote` 객체만 연동을 맡는다. 앱의 나머지는 이 기기 저장(localStorage)만 쓴다.
claude.ai 아티팩트 안에서 열리면 아티팩트 저장소로 연동하고, GitHub Pages에서는 연동 없이 기기에만 저장한다.

- 문서: `q-<문제id>` {상자 b, 다음 출제 d, 맞힘 r, 틀림 x, 시각 t, 마지막 결과 l, ‘어려움’ 표시 시각 h}, `w-<항목id>` {약점 해제 시각 c}, `meta` {파랑 포함, 시험 날짜, mt}
- ‘어려움’(h)을 누른 문제는 맞혀도 상자 1(다음 날)보다 멀리 가지 않고, 근거 항목은 공부 앱에서 약점으로 보인다. 다음에 풀 때 표시를 떼면 h가 0이 된다.
- 심화 문제(직접 쓴 100번대 + 자동으로 만든 ㄱㄴㄷㄹ 조합)는 연습에서 앞세우고, 모의고사 20문항 중 약 70%를 차지한다. 퀴즈 첫 화면의 ‘심화 문제만 내기’로 심화만 풀 수도 있다.
- 같은 문서는 시각이 더 새로운 쪽을 쓴다.
- GitHub Pages + Firebase로 옮기려면 `Remote.start / put / refetch / wipe`를 Firestore 호출로 바꾸면 된다(문서 모양 그대로).
