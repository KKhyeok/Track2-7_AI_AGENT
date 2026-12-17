"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패하는 것이 맞고, 고친 뒤 통과해야 한다.

지금 화면의 결과(월요일 예약 완료 · 한도를 넘긴 예약 완료)는 정답이 아니다. 맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다.
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료: 확인 번호 P"
MSG_CLOSED = "선택한 날(월요일)은 본점 휴무일입니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupProblemTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug="walnut-campagne")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday_rejected_other_days_accepted(self):
        rows = [  # Given: 정답 데이터셋 한 줄 = 한 행 (본점은 월요일 휴무, 2개)
            ("월요일(휴무)", "2026-12-07", "11:00", MSG_CLOSED),
            ("일요일(휴무 아님)", "2026-12-06", "11:00", DONE),
        ]
        for label, date, time, expected in rows:
            with self.subTest(day=label):
                before = saved_counts()
                with frozen_now(NOW):  # When: 예약한다
                    shown = reserve(self.client, self.store, "walnut-campagne", 2, date, time)["message"]
                after = saved_counts()
                # Then: 월요일은 휴무 안내 + 저장 0건, 일요일은 예약 완료 + 예약 1건 · 알림 1건
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), f"{label} → 「{shown}」(예약 완료여야 한다)")
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_closed_weekday_beats_opening_hours(self):
        # Given: 휴무인 월요일(12-07) 07:59 — 휴무와 영업시간 밖을 함께 어긴다(휴무가 영업시간보다 먼저)
        # When: 예약한다
        with frozen_now(NOW):
            shown = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-07", "07:59")["message"]
        # Then: 휴무 안내 하나만 보이고 저장은 없다
        self.assertEqual(shown, MSG_CLOSED)
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0})

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        # Given: 하루 한도 12개, 같은 날(12-02) 11:00에 이미 10개
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at("2026-12-02 11:00"), created_at=at(NOW))
        rows = [  # 12:00에 3개는 거절(10 + 3 > 12), 이어 2개는 한도를 딱 채운다(10 + 2 = 12)
            (3, MSG_OVER),
            (2, DONE),
        ]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                with frozen_now(NOW):  # When: 다른 시각(12:00)으로 예약한다
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")["message"]
                after = saved_counts()
                # Then
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), f"{quantity}개 → 「{shown}」(예약 완료여야 한다)")
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_other_days_products_and_stores_not_counted(self):
        # Given: 하루 한도 12개. 12-03 11:00에 같은 매장 · 같은 상품 10개, 12-02 11:00에 같은 매장 다른 상품 12개 · 다른 매장 같은 상품 12개
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        other_store = make_pickup_store("강남점", opens=9, closes=21, closed_weekday=6)
        other_product = make_product("우유 식빵", make_category("케이크", "cake"), slug="milk-loaf")
        for store, product, pickup, quantity in [
            (self.store, self.product, "2026-12-03 11:00", 10),
            (self.store, other_product, "2026-12-02 11:00", 12),
            (other_store, self.product, "2026-12-02 11:00", 12),
        ]:
            Reservation.objects.create(store=store, product=product, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW))
        before = saved_counts()
        # When: 12-02 12:00에 10개를 예약한다
        with frozen_now(NOW):
            shown = reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-02", "12:00")["message"]
        after = saved_counts()
        # Then: 그날 같은 매장 · 같은 상품의 예약은 0개라서 예약 완료(그날만 더한다)
        self.assertTrue(shown.startswith(DONE), shown)
        self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
