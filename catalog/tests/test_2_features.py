"""문제 2 회원가 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

화면에 보이는 금액 글자만 확인한다. 맞다고 볼 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다.
장바구니 단가가 상세와 같은지는 지금 틀린 알려진 버그라 재현 테스트(test_2_problem.py)에서 다룬다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices, set_tier


class MemberPriceFeatureTests(TestCase):
    def setUp(self):
        self.bread = make_category("식빵", "bread", display_order=1)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price(self):
        # Given: 정가 4,350원 상품과 정가 2,995원 상품
        make_product("walnut", self.bread, price=4350, slug="walnut")
        make_product("odd", self.bread, price=2995, slug="odd")
        # When: 일반 등급으로 상세 → 장바구니 → 주문까지 따라간다
        walnut = screen_prices(self.client, "walnut", quantity=2, tier="basic")
        odd = screen_prices(self.client, "odd", quantity=3, tier="basic")
        # Then: 모든 화면에서 정가, 배너 없음
        for key in ("list", "detail", "cart_unit", "order_unit"):
            with self.subTest(product="walnut", screen=key):
                self.assertEqual(walnut[key], "4,350원")
        self.assertEqual(odd["cart_unit"], "2,995원")  # 정가 2,995원이 2,990원으로 깎이면 안 된다
        self.assertEqual(odd["order_unit"], "2,995원")
        self.assertEqual(odd["cart_line"], "8,985원")  # 2,995 × 3
        self.assertEqual(odd["order_total"], "8,985원")
        self.assertEqual((walnut["banner"], odd["banner"]), ("", ""))
        # Then: 같은 상품을 골드 등급으로 열면 할인된다(일반 등급의 정가가 우연이 아님을 보인다)
        gold = screen_prices(self.client, "walnut", quantity=2, tier="gold")
        self.assertEqual((gold["list"], gold["detail"], gold["order_unit"]), ("3,910원", "3,910원", "3,910원"))

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        # Given: 정답 데이터셋 한 줄 = 한 행 (slug, 정가, 규칙으로 계산한 회원가)
        cases = [("walnut", 4350, "3,910원"), ("butter", 5000, "4,500원"), ("plain", 2990, "2,690원")]
        for slug, price, _ in cases:
            make_product(slug, self.bread, price=price, slug=slug)
        for slug, _, expected in cases:
            with self.subTest(slug=slug):
                # When: 골드 등급으로 화면을 연다
                seen = screen_prices(self.client, slug, quantity=1, tier="gold")
                # Then: 목록 · 상세 · 주문 단가가 같은 회원가다
                self.assertEqual(seen["list"], expected)
                self.assertEqual(seen["detail"], expected)
                self.assertEqual(seen["order_unit"], expected)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_and_order_total(self):
        make_product("walnut", self.bread, price=4350, slug="walnut")
        make_product("butter", self.bread, price=5000, slug="butter")
        # When: 골드 등급으로 호두 상품 2개를 장바구니에 담아 주문한다
        seen = screen_prices(self.client, "walnut", quantity=2, tier="gold")
        # Then: 장바구니 줄 금액은 화면에 보인 단가 × 수량, 합계는 줄 금액이고, 주문 금액은 3,910 × 2 = 7,820원이다
        unit, line, total = (int(seen[key].replace(",", "").replace("원", "")) for key in ("cart_unit", "cart_line", "cart_total"))
        self.assertEqual(line, unit * 2)
        self.assertEqual(total, line)
        self.assertEqual(seen["order_total"], "7,820원")
        # When: 3,910원 2개 + 4,500원 1개를 한 번에 주문한다
        self.client.post("/cart/clear/")
        self.client.post("/cart/add/walnut/", {"quantity": 2})
        self.client.post("/cart/add/butter/", {"quantity": 1})
        order_page = self.client.post("/order/", follow=True)
        # Then: 주문 금액은 7,820 + 4,500 = 12,320원이다
        self.assertContains(order_page, '<strong id="order-total">12,320원</strong>')

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        make_product("walnut", self.bread, price=4350, slug="walnut")
        # When: 설정 그대로(골드 10%)의 골드 등급과 일반 등급으로 화면을 연다
        gold = screen_prices(self.client, "walnut", quantity=1, tier="gold")
        basic = screen_prices(self.client, "walnut", quantity=1, tier="basic")
        # Then: 골드는 「골드 회원 10% 할인」, 일반은 배너 없음
        self.assertEqual(gold["banner"], "골드 회원 10% 할인")
        self.assertEqual(basic["banner"], "")

    # 기능: 모든 화면의 머리글이 열리고 회원 등급 선택이 보인다 (P5) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_p5_header_on_every_screen(self):
        make_product("walnut", self.bread, price=4350, slug="walnut")
        urls = ["/", "/products/", "/products/walnut/", "/cart/", "/reservations/new/"]
        for tier, has_banner in (("basic", False), ("gold", True)):
            set_tier(self.client, tier)  # Given: 회원 등급
            for url in urls:
                with self.subTest(tier=tier, url=url):
                    response = self.client.get(url)  # When: 화면을 연다
                    # Then: 열리고 등급 선택 · 장바구니 · 픽업 예약 링크가 보이며, 배너는 골드에만 있다
                    self.assertEqual(response.status_code, 200)
                    self.assertContains(response, 'id="tier-select"')
                    self.assertContains(response, 'id="nav-cart"')
                    self.assertContains(response, 'id="nav-reservation"')
                    if has_banner:
                        self.assertContains(response, 'id="member-banner">골드 회원 10% 할인<')
                    else:
                        self.assertNotContains(response, 'id="member-banner"')
