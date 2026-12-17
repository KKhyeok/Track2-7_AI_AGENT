"""회원가 계산: 할인율과 끝자리 처리 규칙을 이 파일 한 곳에서만 정한다.

목록 · 상세 · 장바구니 · 주문 · 헤더 배너가 모두 여기를 쓴다. 할인율은 운영 설정 `MEMBER_DISCOUNT_RATES`에서만 읽는다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 설정에 없는 등급은 0이다."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


def member_price(price, tier):
    """정가에서 할인율만큼 깎고 10원 미만을 버린 회원가(원). 할인이 없는 등급은 정가 그대로다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
