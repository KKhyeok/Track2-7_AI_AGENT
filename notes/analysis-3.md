# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

코드는 고치지 않았다. 근거는 `docs/request-3.md` · `docs/rules-3.md` · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「재현」 표(`harness/results/3/measure-repro.json`) · 직접 열어 본 코드다.

## 1. 코드 따라가기

| 순서 | 읽은 곳 | 내용 |
|---|---|---|
| 1 | `bakery/urls.py:5` → `reservations/urls.py:8` | `/reservations/new/` → `views.reservation_new` (서버 창 「뷰」 이름과 같다) |
| 2 | `reservations/views.py:20-27` | GET: 입력 칸과 「예약 현황」 표(`daily_status()`)만 그린다. 규칙 판단 없음 |
| 3 | `reservations/views.py:29-39` | POST: 입력 해석(매장 · 상품 · 수량 · 날짜 · 시각). 틀리면 400 |
| 4 | `reservations/views.py:41-44` | `now`(서울 시각) · `pickup_at`(서울 시각의 aware datetime) · `setting`(매장 픽업 설정) |
| 5 | `reservations/views.py:47-70` | 규칙 판단: if/elif 사슬이 곧 안내 우선순위 — 수량(RP5, 47) → 날짜 범위(RP4, 49) → 휴무(RP1, 51) → 영업시간(RP2, 58) → 2시간(RP3, 60) → 한도(RP6, 63-70) |
| 6 | `reservations/views.py:72-84` | 안내가 있으면 저장 없이 되돌림, 없으면 예약 1건 + 알림 1건 저장 후 `done.html` |
| 7 | `reservations/models.py:8-30` | `PickupSetting.closed_weekday`는 「0=월 … 6=일」(14행 help_text). `DailyCapacity.daily_limit`은 매장 · 상품별 하루 한도. `Reservation.pickup_at`은 DateTimeField |
| 8 | `reservations/status.py:21-40` | 「예약 현황」 표: 픽업 **날짜**(서울 시각, 25행)별로 더한다. 표시 전용(3행 설명) — 판단은 하지 않는다 |
| 9 | `bakery/settings.py:59-61` | `TIME_ZONE = "Asia/Seoul"` · `USE_TZ = True` |

## 2. 원인 후보와 거르기 — 결과를 코드에서 읽은 대로 계산해 1단계의 세 가지(실제로는 다섯 줄)에 맞춘다

### 원인 A — 휴무 요일을 다른 요일 번호 체계로 비교한다 (`reservations/views.py:51`)

`int(pickup_date.strftime("%w")) == setting.closed_weekday` — `%w`는 **일요일 = 0, 월요일 = 1 … 토요일 = 6**이고, `closed_weekday`는 **월요일 = 0 … 일요일 = 6**(`models.py:14`)이다. 같은 숫자를 서로 다른 뜻으로 비교한다.

| 입력 | 코드가 읽은 값 | 계산 | 화면 결과(1단계) |
|---|---|---|---|
| 12-07(월) 11:00, 본점(휴무 0) | `%w` = 1, closed_weekday = 0 | 1 ≠ 0 → 휴무 아님, 나머지 규칙 통과, 한도 0 + 2 ≤ 12 | 「예약 완료: 확인 번호 P00001」 (규칙은 거절) |
| 12-06(일) 11:00, 본점 | `%w` = 0 = closed_weekday 0 → 휴무로 걸림, 안내 문구는 `WEEKDAYS[0]` = 「월」 | 「선택한 날(월요일)은 본점 휴무일입니다.」 | 요청서 고객센터 문의와 글자까지 같다 (규칙은 예약 완료) |

다른 매장도 같다: 강남점(휴무 6 = 일요일)은 `%w == 6`인 **토요일**을 막고 일요일을 받는다. 판교점(휴무 1 = 화요일)은 월요일을 막는다. 같은 비교 한 줄이 원인이라서 매장마다 하루씩 어긋난다. → 월요일 접수 · 일요일 거절 두 증상이 한 원인이다.

### 원인 B — 하루 한도를 정확히 같은 시각의 예약만 더한다 (`reservations/views.py:65-68`)

`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)` — 날짜가 아니라 **픽업 일시가 같은** 예약만 더한다(`pickup_at`은 DateTimeField라서 `==` 비교). 규칙 RP6은 「그날 하루 … 픽업 시각이 달라도 같은 날이면 더한다」.

| 입력 | 코드가 읽은 값 | 계산 | 화면 결과(1단계) |
|---|---|---|---|
| 12-02 11:00에 10개 있고 12:00에 3개 (한도 12) | 12:00 일시의 예약 = 0 → already = 0 | 0 + 3 ≤ 12 → 통과 | 「예약 완료: 확인 번호 P00002」 (규칙은 「남은 수량 2개」로 거절) |
| 같은 날 12:00에 2개 | already = 0 | 0 + 2 ≤ 12 | 「예약 완료」 (규칙도 완료 — 우연히 같음) |
| 12-03 11:00에 10개, 12-02 12:00에 10개 | already = 0 | 0 + 10 ≤ 12 | 「예약 완료」 (규칙도 완료 — 우연히 같음) |

같은 시각(예: 12:00 두 번)이면 합산하므로 한도가 걸리는 경우도 있다. 그래서 요청서의 「20개나 잡힌 날」은 서로 다른 시각의 예약이 쌓인 날이다. 「예약 현황」 표(`status.py:25`)는 이미 서울 날짜로 묶어 더하므로, 표의 합계가 한도를 넘어 「over」로 보이는 행이 생긴다.

### 두 증상은 같은 원인인가

아니다. 서로 다른 두 줄(51행 휴무 비교 · 65-68행 한도 합산 조건)에 있고, 한쪽을 고쳐도 다른 쪽 결과는 변하지 않는다(휴무 비교는 요일 번호 체계, 한도는 일시 비교 대 날짜 비교). 다만 둘 다 같은 함수 `reservation_new` 안에 있고 같은 파일이다.

### 버린 후보

| 후보 | 버린 이유 |
|---|---|
| 시간대 문제(서울 ↔ UTC로 요일이 하루 밀림) | `pickup_date`는 입력된 날짜 그대로(`views.py:34`)에서 요일을 읽고 시각 변환을 거치지 않는다. 월요일이 통과한 것과 일요일이 월요일로 안내된 것은 하루 밀림이 아니라 `%w`의 일요일 = 0 때문이다 |
| 설정 값 오류(`closed_weekday` 데이터가 잘못됨) | `reservations/seeding.py:13`은 본점 휴무 0(월)으로 모델 설명(0=월)과 일치. 데이터가 맞아서 코드가 틀린 것이다 |
| 우선순위 사슬이 휴무를 가려서 안 걸림 | 휴무(51행)는 수량 · 날짜 범위 뒤라서 둘을 통과한 입력에서는 실제로 비교가 실행된다 — 1단계 입력은 모두 통과 |
| `daily_status()`가 한도 판단을 대신함 | `status.py:3` 주석대로 표시 전용이라 판단하지 않는다 |

## 3. 고칠 방법 두 가지 견주기

| | 방법 가 — `reservations/views.py`만 고친다 | 방법 나 — `reservations/status.py`에 공용 계산 함수를 만들고 views가 쓴다 |
|---|---|---|
| 내용 | 51행을 `pickup_date.weekday() == setting.closed_weekday`로, 65-68행을 「픽업 날짜(서울 날짜)가 같은 예약」(하루의 시작 ≤ `pickup_at` < 다음 날 시작, 또는 `pickup_at__date`)으로 합산 | 「그날 매장 · 상품 예약 합계」 함수를 `status.py`에 두고 표 · 판단이 함께 쓴다 |
| 바꾸는 파일 | 1개 | 2개(`views.py` · `status.py`) — 표시용 모듈에 판단 코드가 들어옴 |
| 화면 값 | 안내 문구 · 우선순위 · 저장은 그대로 | `daily_status()`의 반환 모양을 건드리면 「예약 현황」 표가 영향받음(위험) |
| 제약 | 제약 1 · 2 · 3 모두 지킴 | 같은 이유로 지키되 표를 건드릴 위험이 더해짐 |
| 위험 | 한도 합산 날짜 경계가 서울 시각 기준이어야 함(08:00 서울 = 전날 UTC) | 위 위험 + 표시 전용이라는 `status.py`의 역할 변경 |

추천: **방법 가**. 두 줄 모두 `views.py` 안에서 해결되고 바꾸는 파일이 하나이며, 「예약 현황」 표와 안내 문구는 그대로다. 합산 조건은 서울 시각 날짜 기준으로 고쳐야 한다(`status.py:25`가 이미 같은 기준) — 특정 날짜 상수 없이 `pickup_date`로 일반적으로 쓴다.

## 4. 범위와 영향

- 수정 파일: `reservations/views.py` (바꿀 곳 — 51행 휴무 비교, 65-68행 한도 합산 조건)
- 건드리지 않을 파일: `reservations/status.py` · `reservations/models.py` · `reservations/seeding.py` · `templates/reservations/*` · `bakery/settings.py` · `catalog/` 전체 · `reservations/tests/flow.py` 등 테스트 도구
- 바꿀 코드를 쓰는 곳(검색): `reservation_new`를 부르는 곳은 `reservations/urls.py:8` 하나뿐이고, 화면은 `/reservations/new/`(`nav_extra.html:2`의 「픽업 예약」 메뉴로 연다) 하나다. 결과 화면은 `templates/reservations/done.html`(성공)과 `new.html`(`#result-message`, 거절). 휴무 · 한도 판단을 따로 계산하는 다른 곳은 없다(`status.py`는 합계 표시만).
- 함께 영향받는 화면: 없다(공용 함수가 아니다). 「예약 현황」 표는 같은 데이터를 읽지만 `status.py`를 바꾸지 않으므로 코드는 영향이 없고, 고친 뒤에 저장되는 예약이 달라질 뿐이다.
- 영향을 받는 기능: 같은 함수의 규칙 판단 사슬 전체(안내 우선순위가 if/elif 한 줄 흐름이라서) — 휴무 요일(C1), 하루 한도(RP6 · C2), 예약 저장 · 알림(OK), 영업시간(RP2) · 2시간(RP3)은 휴무 판단의 `else:` 안에 들어 있어 들여쓰기가 바뀌면 영향받고, 수량(RP5) · 날짜 범위(RP4)는 사슬의 앞쪽이다. 안내 우선순위(PRIO)는 사슬 순서에 달려 있다.
- `notes/keep-3.md`에 없는 영향 기능: 없다(「예약 현황」 표는 코드가 안 바뀌므로 기능으로 올리지 않았다 — 추측: 수정 뒤에 표 합계가 한도를 넘는 행이 안 생기는 것은 눈으로 확인할 수 있으나 이번 지킬 기능으로 두지 않는다).
