"""문제 2 회원가 — 고칠 문제(재현 테스트). 고치기 전에는 실패가 정상이고, 고친 뒤 통과한다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    def setUp(self):
        bread = make_category("식빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_equals_detail_price(self):
        # Given: 골드 등급, 정가 4,350원 호두 깜빠뉴 2개
        # When: 상세 → 장바구니 → 주문까지 따라간다
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # Then: 장바구니 단가 = 상세 회원가(3,910원), 장바구니 합계 = 주문 금액(7,820원)
        self.assertEqual(
            (seen["cart_unit"], seen["cart_total"]),
            (seen["detail"], seen["order_total"]),
            f"장바구니 단가 {seen['cart_unit']} · 합계 {seen['cart_total']}, 상세 회원가 {seen['detail']} · 주문 금액 {seen['order_total']}",
        )
        self.assertEqual((seen["detail"], seen["order_total"]), ("3,910원", "7,820원"))

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_setting_change_reaches_five_screens(self):
        # Given: 테스트 안에서만 골드 할인율을 15%로 덮어쓴다
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드 등급으로 목록 · 상세 · 장바구니 · 주문 · 배너를 본다
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        # Then: 다섯 곳 모두 규칙으로 계산한 값(3,690원, 「골드 회원 15% 할인」)을 따른다
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_one_setting_read_and_no_hardcoded_rate(self):
        # When: 앱 코드를 훑는다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조 {len(found['setting_reads'])}곳: {found['setting_reads']}")
        self.assertEqual(len(found["literals"]), 0, f"하드코딩 {len(found['literals'])}곳: {found['literals']}")
