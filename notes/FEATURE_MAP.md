# 기능–코드–테스트 매핑

기능마다 한 행이다. 고칠 때마다 바뀐 파일을 코드 칸에서 찾아 그 기능의 테스트만 먼저 돌리고(`manage.py test <라벨>`), 바뀐 파일이 이 표에 없거나 「공용」이면 전부 돌린다. 끝에는 늘 `check.py all`을 돌린다(CLAUDE.md 「공통 규칙」).

- 코드 칸: 그 기능을 구현한 파일(`파일:함수`). 「(새)」는 이번 수정으로 생기는 파일이다. 「(공용)」은 모든 화면이 실행하는 코드라 바뀌면 전체를 돌린다.
- 테스트 칸: `T-ID → 테스트 이름`. 한 기능에 테스트가 여럿이면 ` / `로 잇는다. 테스트 위 주석의 ID와 이 표가 어긋나면 `test_2_ids.py` · `test_3_ids.py`가 알려 준다.
- 이 표는 두 담당이 직접 쓰지 않는다. 메인 대화가 보고를 받아 한 번에 고쳐 쓴다.

## 문제 1 · 상품 목록 (CATALOG) — `catalog.tests.test_1_features` · `test_1_problem`

| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_listed | CONTRACT-1 R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_order_by_category_then_name | CONTRACT-1 R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지, 더 있으면 「외 N개」 | catalog/models.py:Product.ingredient_names · catalog/models.py:ProductQuerySet.for_list | T-CATALOG-003-FUNC-001 → test_r3_ingredients_sorted_and_truncated | CONTRACT-1 R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」 | catalog/models.py:Product.stock_total · catalog/models.py:ProductQuerySet.for_list | T-CATALOG-004-FUNC-001 → test_r4_stock_open_stores_only | CONTRACT-1 R4 |
| F-CATALOG-005 | 목록의 별점은 숨김 리뷰를 뺀 평균과 리뷰 수, 없으면 「리뷰 없음」 | catalog/models.py:Product.rating_summary · catalog/models.py:ProductQuerySet.for_list | T-CATALOG-005-FUNC-001 → test_r5_rating_in_list | CONTRACT-1 R5 |
| F-CATALOG-006 | 상품 상세의 별점도 목록과 같게 보인다 | catalog/models.py:Product.rating_summary · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-006-FUNC-001 → test_r5_rating_in_detail | CONTRACT-1 R5 |
| F-CATALOG-007 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/shop_views.py:product_detail | T-CATALOG-007-FUNC-001 → test_r6_name_links_to_detail | CONTRACT-1 R6 |
| F-CATALOG-008 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:ProductQuerySet.for_list | T-CATALOG-008-FUNC-001 → test_r7_changes_show_on_next_request | CONTRACT-1 R7 |
| F-CATALOG-009 | 종류를 고르면 그 종류의 판매 중인 상품만 보이고, 종류 칸에 종류 이름이 보인다 | catalog/views.py:product_list · templates/catalog/product_list.html | T-CATALOG-009-FUNC-001 → test_r8_category_filter_and_category_column | CONTRACT-1 R8 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:ProductQuerySet.for_list | T-CATALOG-010-REG-001 → test_g1_query_count_independent_of_product_count | CONTRACT-1 G1 |

## 문제 2 · 회원가 (PRICING · COMMON) — `catalog.tests.test_2_features` · `test_2_problem`

| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/pricing.py:member_price (새) · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price | CONTRACT-2 P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/pricing.py:member_price (새) · catalog/shop_views.py:product_detail · catalog/shop_views.py:order_create · catalog/templatetags/member.py:member_price | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_10won | CONTRACT-2 P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-003-FUNC-001 → test_p3_line_total_and_order_total | CONTRACT-2 P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | templates/partials/header_extra.html (공용) · catalog/context_processors.py:member (공용) · catalog/pricing.py:discount_rate (새) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | CONTRACT-2 P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:cart_view · catalog/pricing.py:member_price (새) | T-PRICING-005-REG-001 → test_c1_cart_unit_equals_detail_price | CONTRACT-2 C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/pricing.py:discount_rate (새) · catalog/shop_views.py · catalog/templatetags/member.py · templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_setting_change_reaches_five_screens | CONTRACT-2 G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/pricing.py (새) · catalog/shop_views.py · catalog/templatetags/member.py · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_one_setting_read_and_no_hardcoded_rate | CONTRACT-2 G2 |
| F-COMMON-001 | 모든 화면의 머리글이 열리고 회원 등급 선택이 보인다 | templates/partials/header_extra.html (공용) · templates/partials/nav_extra.html (공용) · catalog/context_processors.py:member (공용) | T-COMMON-001-FUNC-001 → test_p5_header_on_every_screen | CONTRACT-2 P5 |

## 문제 3 · 픽업 예약 (PICKUP) — `reservations.tests.test_3_features` · `test_3_problem`

코드는 모두 `reservations/views.py:reservation_new`(예약 접수 한 화면)이고 공용이 아니다.

| 기능 ID | 기능 | 코드 | 테스트 | 검증 기준 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saved_with_notification | CONTRACT-3 OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours | CONTRACT-3 RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new | T-PICKUP-003-FUNC-001 → test_rp3_two_hours_lead_time | CONTRACT-3 RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new | T-PICKUP-004-FUNC-001 → test_rp4_within_seven_days | CONTRACT-3 RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | CONTRACT-3 RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | reservations/views.py:reservation_new | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit | CONTRACT-3 RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 | reservations/views.py:reservation_new | T-PICKUP-007-FUNC-001 → test_prio_highest_priority_message_only | CONTRACT-3 PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new | T-PICKUP-008-REG-001 → test_c1_closed_weekday_rejected_other_days_accepted / T-PICKUP-008-REG-002 → test_c1_closed_weekday_beats_opening_hours | CONTRACT-3 C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day / T-PICKUP-009-REG-002 → test_c2_other_days_products_and_stores_not_counted | CONTRACT-3 C2 |
