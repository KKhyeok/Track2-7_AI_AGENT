"""문제 3 픽업 예약 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

화면에 보이는 글자(예약 결과 문구)와 저장된 예약 · 알림 수만 확인한다. 맞다고 볼 값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다.
데이터는 notes/keep-3.md 「정답 데이터셋」(입력 → 정답) 한 줄이 subTest 한 행이다. 행은 (수량, 날짜, 시각, 정답)이고,
정답이 DONE이면 예약 1건 · 알림 1건이 늘고, 안내 문구면 그 문구가 보이고 저장은 그대로다(제약 2).
공통 조건: 본점 08:00~20:00 월요일 휴무, 호두 깜빠뉴, 지금 = 2026-12-01(화) 14:00. 날짜는 화~토 — 월요일 · 일요일은 재현 테스트(test_3_problem.py) 몫이다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
DONE = "예약 완료: 확인 번호 P"  # 접수되면 확인 번호가 붙으므로 앞부분만 본다
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupFeatureTests(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug="walnut-campagne")

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saved_with_notification(self):
        # Given: 수요일(12-02) 11:00 2개(결정 테이블 E1)와 토요일(12-05) 11:00 3개 — 규칙을 모두 지키는 예약
        # When: 차례로 예약한다
        with frozen_now(NOW):
            first = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", "11:00")
            after_first = saved_counts()
            second = reserve(self.client, self.store, "walnut-campagne", 3, "2026-12-05", "11:00")
            after_second = saved_counts()
        # Then: 「예약 완료」, 예약마다 예약 1건 · 알림 1건이 저장된다
        self.assertTrue(first["message"].startswith(DONE), first["message"])
        self.assertEqual(after_first, {"reservations": 1, "notifications": 1})
        self.assertTrue(second["message"].startswith(DONE), second["message"])
        self.assertEqual(after_second, {"reservations": 2, "notifications": 2})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours(self):
        rows = [  # Given: 정답 데이터셋 한 줄 = 한 행 (12-02 수요일, 2개)
            (2, "2026-12-02", "19:30", DONE),
            (2, "2026-12-02", "19:31", MSG_HOURS),
            (2, "2026-12-02", "08:00", DONE),
            (2, "2026-12-02", "07:59", MSG_HOURS),
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(date=date, time=time):
                before = saved_counts()
                with frozen_now(NOW):  # When: 예약한다
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then: 정답과 같은 글자가 보이고 저장 수가 맞다
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), shown)
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead_time(self):
        rows = [  # Given: 지금 12-01(화) 14:00, 오늘 픽업 2개
            (2, "2026-12-01", "16:00", DONE),
            (2, "2026-12-01", "15:59", MSG_LEAD),
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(date=date, time=time):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), shown)
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_within_seven_days(self):
        rows = [  # Given: 7일째 12-08(화)와 8일째 12-09(수), 11:00, 2개
            (2, "2026-12-08", "11:00", DONE),
            (2, "2026-12-09", "11:00", MSG_DAYS),
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(date=date):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), shown)
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = [  # Given: 12-02 11:00에 1 · 10 · 0 · 11개 (하루 한도 기본 20개 안)
            (1, "2026-12-02", "11:00", DONE),
            (10, "2026-12-02", "11:00", DONE),
            (0, "2026-12-02", "11:00", MSG_QUANTITY),
            (11, "2026-12-02", "11:00", MSG_QUANTITY),
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), shown)
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit(self):
        # Given: 하루 한도 12개, 12-02 12:00에 이미 10개. 다른 상품 · 다른 매장의 같은 시각 20개는 세지 않는 데이터
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        other_store = make_pickup_store("강남점", opens=9, closes=21, closed_weekday=6)
        other_product = make_product("우유 식빵", make_category("케이크", "cake"), slug="milk-loaf")
        pickup = at("2026-12-02 12:00")
        for store, product, quantity in [(self.store, self.product, 10), (self.store, other_product, 20), (other_store, self.product, 20)]:
            Reservation.objects.create(store=store, product=product, quantity=quantity, pickup_at=pickup, created_at=at(NOW))
        rows = [  # 3개는 거절(10 + 3 > 12), 이어 2개는 한도를 딱 채운다(10 + 2 = 12)
            (3, "2026-12-02", "12:00", MSG_OVER),
            (2, "2026-12-02", "12:00", DONE),
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then
                if expected == DONE:
                    self.assertTrue(shown.startswith(DONE), shown)
                    self.assertEqual(after, {"reservations": before["reservations"] + 1, "notifications": before["notifications"] + 1})
                else:
                    self.assertEqual(shown, expected)
                    self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_highest_priority_message_only(self):
        # Given: 하루 한도 12개, 오늘 15:00에 이미 10개. 규칙 둘 이상을 함께 어기는 입력(수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        Reservation.objects.create(store=self.store, product=self.product, quantity=10, pickup_at=at("2026-12-01 15:00"), created_at=at(NOW))
        rows = [
            (11, "2026-12-09", "07:59", MSG_QUANTITY),  # 수량 + 8일째 + 영업시간 밖 → 수량
            (2, "2026-12-09", "07:59", MSG_DAYS),  # 8일째 + 영업시간 밖 → 날짜 범위
            (2, "2026-12-01", "07:59", MSG_HOURS),  # 영업시간 밖 + 2시간 전 → 영업시간
            (3, "2026-12-01", "15:00", MSG_LEAD),  # 2시간 전 + 한도 초과 → 2시간
        ]
        for quantity, date, time, expected in rows:
            with self.subTest(quantity=quantity, date=date, time=time):
                before = saved_counts()
                with frozen_now(NOW):  # When
                    shown = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)["message"]
                after = saved_counts()
                # Then: 안내는 정답 하나뿐이고 저장은 그대로다
                self.assertEqual(shown, expected)
                self.assertEqual(after, before, "거절하면 아무것도 저장하지 않는다")
