# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 근거는 `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「재현」 · 직접 읽은 코드다. 분석 절차는 `analyze-cause`(`CLAUDE.md` 「이번 작업」)를 따랐다.

## 1. 왜 화면마다 다른가

화면 다섯 곳이 회원가를 **각자 계산**하고, 할인율 · 끝자리 규칙도 화면마다 따로 적혀 있다.

| 화면 | 코드 | 할인율 | 끝자리 처리 | 호두 깜빠뉴 4,350원 (골드) |
|---|---|---|---|---|
| 목록 회원가 칸 | `catalog/templatetags/member.py:14-18` | 설정 `MEMBER_DISCOUNT_RATES`(`:16`) | 10원 미만 **버림** (`discounted - discounted % 10`) | 4,350 × 90 ÷ 100 = 3,915 → **3,910원** |
| 상세 회원가 | `catalog/shop_views.py:17-19` | 설정(`:17`) | 버림(`:19`) | 3,915 → **3,910원** |
| 장바구니 단가 | `catalog/shop_views.py:70` | 코드에 `0.9`를 직접 적음 | `Decimal(...).quantize(Decimal("1E1"), ROUND_HALF_UP)` — 10원 단위 **반올림** | 3,915 → **3,920원**, 합계 3,920 × 2 = 7,840원 |
| 주문 완료 | `catalog/shop_views.py:92` | 코드에 `0.9`를 직접 적음 | `int(price * 0.9) // 10 * 10` — 버림 | 3,915 → 3,910원, 합계 7,820원 |
| 헤더 배너 | `templates/partials/header_extra.html:11` | 문구에 `10%`를 직접 적음 | — | 「골드 회원 10% 할인」 |

- 계산이 재현 표와 일치한다: 장바구니 3,920원 / 7,840원, 주문 7,820원, 상세 · 목록 3,910원, 배너 10%.
- **금액 차이의 원인**: 장바구니만 반올림(3,915 → 3,920, 규칙 P2는 버림)한다(`shop_views.py:70`).
- **할인율을 15%로 바꾸면**: 설정을 읽는 곳은 목록과 상세뿐이라(2곳) 장바구니 · 주문 · 배너 세 곳이 10%에 고정된다 → 측정한 `설정 반영 화면 2/5`, `15%로 바꿀 곳 4곳`(설정 1 + 화면 3)과 같다. 하드코딩은 3곳(`shop_views.py:70` · `:92` · `header_extra.html:11`), 설정 참조는 2곳이다.
- 두 증상(금액이 다르다 · 설정이 안 따라간다)은 **같은 뿌리**다: 회원가 계산이 한 곳에 없다.

## 2. 어떻게 고칠까 — 두 방법

| | 방법 A — 계산을 공용 모듈 한 곳으로 모으고 다섯 화면이 쓴다 | 방법 B — 화면마다 계산식을 두고 설정만 읽게 고친다 |
|---|---|---|
| 하는 일 | 새 파일 `catalog/pricing.py`가 할인율(설정을 읽는 유일한 곳)과 10원 미만 버림을 맡는다. 목록 필터 · 상세 · 장바구니 · 주문 · 배너가 모두 이 모듈을 쓴다 | 장바구니 · 주문의 `0.9`를 `settings.MEMBER_DISCOUNT_RATES`로 바꾸고, 배너 문구는 할인율을 컨텍스트로 받는다. 끝자리 규칙은 각 화면에 그대로 둔다 |
| 바꾸는 파일 | `catalog/pricing.py`(새) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (5개) | `catalog/shop_views.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` (3개) |
| 제약 | 지킨다 | **제약 2를 어긴다** — 화면 코드(뷰 · 템플릿 필터)에 「10원 미만 버림」 규칙이 네 군데 남는다 |
| 반올림 어긋남 | 계산이 한 곳이라 다시 생기지 않는다 | 장바구니 · 주문 · 상세 · 목록이 각자 버림을 쓰므로 한 곳을 고쳐도 다른 곳이 어긋날 수 있다 |
| 설정 참조 | 1곳, 하드코딩 0곳 | 설정 참조 4곳 |

**추천: 방법 A.** B는 파일이 둘 적지만 제약 2(화면 코드에 끝자리 처리 규칙을 직접 적지 않는다)를 어기고, 같은 어긋남이 다시 생기기 쉽다. A는 할인율을 15%로 바꾸면 설정 한 줄만 고치면 된다(고칠 곳 4 → 1).

- 일반 등급은 모든 화면에서 정가여야 한다(P1). 할인율이 0이면 정가를 그대로 돌려준다 — 버림을 적용하면 정가 2,995원이 2,990원이 된다.
- 금액 표시 형식(`won` 필터)과 화면 구성은 그대로 둔다(제약 4). 실제 할인율 설정값 `bakery/settings.py`는 바꾸지 않는다(제약 3).

## 3. 고치면 어디까지 영향이 가나

- 바꿀 파일 5개: `catalog/pricing.py`(새) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`.
- `header_extra.html`은 `templates/base.html:57`이 **모든 화면**(목록 · 상세 · 장바구니 · 주문 · 홈 · 픽업 예약)에 포함한다. `context_processors.member`도 모든 화면에서 실행된다. 그래서 이 두 파일은 「공용」이다 — 수정 뒤에는 전체 테스트를 돌려야 한다.
- `catalog/shop_views.py`는 문제 1이 지키는 상품 상세의 별점도 같은 파일(`product_detail`)에서 그린다. 같은 파일을 바꾸므로 상세의 별점(문제 1)도 확인한다.
- `templatetags/member.py`의 `member_price` 필터는 상품 목록(문제 1의 화면)의 회원가 칸이 쓴다(`product_list.html:22`). 골드일 때만 보이는 칸이다.
- 영향을 받는 기능 목록은 `harness/CONTRACT-2.md` 「영향 범위」 표에 적었다. `notes/keep-2.md`에는 아직 체크리스트가 없으므로, 3단계에서 그 기능들을 체크리스트와 테스트에 넣는다.
