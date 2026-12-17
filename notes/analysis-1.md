# 문제 1 원인 분석 — 상품 목록이 상품 수에 비례해 느려진다

코드는 고치지 않았다. 근거는 `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「재현」 · 직접 읽은 코드다.

## 1. 왜 느린가

### 요청이 지나가는 길

`/products/` → `catalog/urls.py:9` → `catalog/views.py:27` `product_list` → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성들

1. 뷰는 상품 쿼리셋을 **한 번**만 만든다(`views.py:29`). 이때 종류(`category`)도, 재료 · 재고 · 리뷰도 함께 가져오지 않는다.
2. 템플릿은 상품마다 한 줄씩 돌면서 아래를 읽는다. 읽을 때마다 DB를 따로 부른다.

| 템플릿 줄 | 읽는 것 | 코드 | 상품 1개당 쿼리 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 종류 FK를 그때 가져온다(`select_related` 없음) | 1 |
| `product_list.html:23` | `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` — 항상 새 쿼리 | 1 |
| `product_list.html:24` | `product.stock_total` | `models.py:62` `self.stocks.filter(...).aggregate(...)` | 1 |
| `product_list.html:27` | `product.rating_summary` (조건식 안 1번 + 출력 1번) | `models.py:68` `self.reviews.filter(...).aggregate(...)` | 2 |
| | | 합계 | **5** |

3. 상품과 상관없이 나가는 쿼리: 상품 목록 쿼리 1 + 종류 필터 바(`category_nav()`, `views.py:37`) 1 = 2. `?category=`를 고르면 `get_object_or_404(Category)`(`views.py:33`)가 1 더해진다.

### 코드로 계산한 쿼리 수 = 잰 숫자

| 화면 | 상품 수 | 계산 | 코드로 계산 | 잰 값(`harness/results/1/measure-repro.json`) |
|---|---|---|---|---|
| 케이크 | 20 | 20 × 5 + 2 + 1 | 103 | 103 |
| 식빵·하드빵 | 120 | 120 × 5 + 2 + 1 | 603 | 603 |
| 전체 | 600 | 600 × 5 + 2 | 3,002 | 3,002 |

세 화면 모두 정확히 맞는다. 그래서 이것이 원인이다: **목록의 한 줄마다 DB를 5번 다시 부르는 N+1이다**(쿼리 ÷ 상품이 5.15 → 5.03 → 5.00으로 5에 수렴하는 까닭도 같다). 시간(15 → 87 → 436ms)도 쿼리 수를 따라 늘어난다.

- 재현 표 아래 줄에 처음 적은 「상품 수 × 5 + 2」는 종류를 고른 화면(+3)과 맞지 않아서 이번에 고쳐 적었다.
- 같은 화면의 회원가 칸(`product_list.html:22`, `catalog/templatetags/member.py`)은 쿼리를 내지 않는다(문제 2, 이번에 건드리지 않는다).

## 2. 어떻게 고칠까 — 두 방법

공통 목표: 목록을 열 때의 쿼리 수가 상품 수와 무관하게 5개 안팎(상품+종류 1, 종류 바 1, 재료 · 재고 · 리뷰 묶음 조회 3).

| | 방법 A — 뷰에서 묶어 가져오고, 모델 속성이 그것을 읽는다 | 방법 B — 뷰가 계산해 상품에 붙이고, 템플릿이 그 값을 쓴다 |
|---|---|---|
| 하는 일 | `views.py`에서 `select_related("category")` + 재료 · (영업 매장) 재고 · (숨기지 않은) 리뷰를 `prefetch_related`로 한 번씩 가져온다. `models.py`의 세 속성은 묶어 온 값이 있으면 그것으로 계산하고, 없으면 지금처럼 DB를 부른다 | `views.py`가 상품 id별 재료 · 재고 합 · 별점을 쿼리 3번으로 계산해 상품마다 붙인다. `product_list.html`의 세 칸이 속성 대신 붙인 값을 읽는다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개) | `catalog/views.py` · `templates/catalog/product_list.html` (2개) |
| 화면 값 | 같은 속성 · 같은 반올림(`ROUND_HALF_UP`) · 같은 정렬을 그대로 쓴다 | R3 · R4 · R5 계산을 뷰에 **한 벌 더** 쓴다(모델에 있는 규칙과 둘이 된다) |
| 상세 화면 | `rating_summary`가 묶음이 없어도 동작하므로 상세는 그대로 | 상세는 모델 속성을 계속 쓰므로 목록 계산과 규칙이 갈라질 수 있다 |
| 위험 | 묶어 온 값과 폴백 두 길을 모두 지켜야 한다. 휴업 매장 · 숨김 리뷰를 묶음 조회에서 빼는 것을 놓치면 R4 · R5가 깨진다 | 규칙이 두 곳이 되어 나중에 한쪽만 고쳐진다. 템플릿 변경이 문제 2의 회원가 칸과 같은 줄 근처다 |

**추천: 방법 A.** 바꾸는 파일 수는 둘 다 2개로 같지만, A는 화면 값을 만드는 규칙(R3 · R4 · R5)이 모델 한 곳에만 있고 템플릿 · 상세 화면은 그대로다. 제약 1(한 화면에 모두) · 제약 2(결과를 저장해 두지 않음)도 지킨다 — 요청마다 새로 가져오므로 R7(재고 · 리뷰 변경이 다음 요청에 바로 보임)도 그대로다.

주의(모델 속성은 `.filter()` · `.order_by()`가 항상 새 쿼리를 내므로, 그냥 `prefetch_related("ingredients")`만 하면 쿼리가 줄지 않는다): 묶어 온 값을 속성이 따로 읽게 해야 한다.

## 3. 고치면 어디까지 영향이 가나

- 바꿀 파일: `catalog/views.py`(`product_list`) · `catalog/models.py`(`Product.ingredient_names` · `stock_total` · `rating_summary`).
- `rating_summary`는 **상품 상세**(`templates/catalog/product_detail.html:21`, 뷰 `catalog/shop_views.py:14`)도 쓴다. 모델 속성을 바꾸므로 상세의 별점이 영향을 받는다. `ingredient_names` · `stock_total`은 목록만 쓴다(`grep`으로 확인: 템플릿 · 뷰 · 예약 앱에 다른 사용처 없음).
- 홈(`views.py:16`), 장바구니 · 주문(`shop_views.py`), 예약 앱(`reservations/views.py:21`)은 위 속성을 읽지 않는다. 같은 `Product` 모델을 쓰지만 영향 없음.
- 영향 기능 목록은 `harness/CONTRACT-1.md` 「영향 범위」 표에 화면의 말로 적었다. `notes/keep-1.md`에는 예시 한 줄(재고 · 품절)뿐이므로, 아래 기능을 체크리스트에 더해야 한다: R1 · R2 · R3 · R5(목록 · 상세) · R6 · R7, 종류 필터, 목록의 종류 칸.
