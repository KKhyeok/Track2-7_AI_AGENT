"""문제 1 상품 목록 — 고칠 문제(재현 테스트). 고치기 전에는 실패가 정상이고, 고친 뒤 통과한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store


def query_count(client, url="/products/"):
    with CaptureQueriesContext(connection) as captured:
        response = client.get(url)
    assert response.status_code == 200
    return len(captured.captured_queries)


class ProductListQueryCountTests(TestCase):
    # 기능: 목록을 여는 쿼리 수가 상품 수와 무관하다 (G1) · F-CATALOG-010 · T-CATALOG-010-REG-001
    def test_g1_query_count_independent_of_product_count(self):
        # Given: 상품 5개일 때와 25개일 때(재료 4 · 재고 3행 · 리뷰 3개씩, 매장은 같이 쓴다)
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category=category, stores=stores)
        # When: 목록을 한 번 열 때의 쿼리 수를 센다
        small = query_count(self.client)
        make_products(20, category=category, stores=stores)
        large = query_count(self.client)
        # Then: 쿼리 수가 같고(증가 0) 8개 이하다
        self.assertEqual(
            large,
            small,
            f"상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({large - small}개 증가)",
        )
        self.assertLessEqual(large, 8, f"상품 25개 → 쿼리 {large}개(8개 이하여야 한다)")
