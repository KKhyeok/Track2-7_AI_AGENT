"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

화면에 보이는 글자(표의 칸 · 상세의 별점)만 확인한다. 맞다고 볼 값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다.
데이터는 notes/keep-1.md 「정답 데이터셋」(입력 → 정답) 한 줄이 subTest 한 행이다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


def detail_rating(client, slug):
    """상품 상세의 리뷰 머리에 보이는 별점 글자."""
    found = RATING_HEAD.search(client.get(f"/products/{slug}/").content.decode("utf-8"))
    return " ".join(found.group(1).split()) if found else None


class ProductListFeatureTests(TestCase):
    # 기능: 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    def test_r1_only_active_products_listed(self):
        # Given: 판매 중 5개 + 판매 중지 1개
        cake = make_category("케이크", "cake", display_order=1)
        for i in range(5):
            make_product(f"판매 상품 {i}", cake)
        make_product("중지 상품", cake, is_active=False)
        # When: 목록을 연다
        rows = list_rows(self.client)
        # Then: 5줄만 보이고 판매 중지 상품은 없다
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → {len(rows)}줄(5줄이어야 한다)")
        self.assertNotIn("중지 상품", names(rows))

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    def test_r2_order_by_category_then_name(self):
        # Given: 식빵(순서 2)을 먼저, 케이크(순서 1)를 나중에 등록하고, 상품명도 이름순과 다르게 등록한다
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        # When: 목록을 연다
        shown = names(list_rows(self.client))
        # Then: 케이크(녹차 롤, 호두 롤) 다음 식빵(우유 식빵)
        self.assertEqual(shown, ["녹차 롤", "호두 롤", "우유 식빵"])

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    def test_r3_ingredients_sorted_and_truncated(self):
        cake = make_category("케이크", "cake", display_order=1)
        cases = [  # Given: 정답 데이터셋 한 줄 = 한 행 (등록 순서는 가나다순과 다르다)
            ("재료 3개", ["밀가루", "달걀", "버터"], "달걀, 밀가루, 버터"),
            ("재료 4개", ["밀가루", "달걀", "버터", "설탕"], "달걀, 밀가루, 버터 외 1개"),
            ("재료 5개", ["호두", "버터", "밀가루", "설탕", "달걀"], "달걀, 밀가루, 버터 외 2개"),
        ]
        for name, ingredients, expected in cases:
            make_product(name, cake, ingredients=ingredients)
        # When: 목록을 연다
        rows = by_name(list_rows(self.client))
        # Then: 상품마다 재료 칸이 정답과 같다
        for name, _, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(rows[name]["ingredients"], expected)

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    def test_r4_stock_open_stores_only(self):
        cake = make_category("케이크", "cake", display_order=1)
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        cases = [  # Given: (상품명, 재고 목록, 정답). 상품마다 리뷰 2개 — 재고와 리뷰를 한 쿼리에서 JOIN하면 합계가 부풀려진다
            ("영업 3·4 + 휴업 10", [(main, 3), (gangnam, 4), (suwon, 10)], "7개"),
            ("영업 1", [(main, 1)], "1개"),
            ("영업 0 + 휴업 5", [(main, 0), (suwon, 5)], "품절"),
            ("휴업에만 5", [(suwon, 5)], "품절"),
            ("재고 행 없음", [], "품절"),
        ]
        for name, stocks, _ in cases:
            make_product(name, cake, stocks=stocks, reviews=[4, 5])
        # When: 목록을 연다
        rows = by_name(list_rows(self.client))
        # Then: 재고 칸이 정답과 같다
        for name, _, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(rows[name]["stock"], expected)

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    def test_r5_rating_in_list(self):
        cake = make_category("케이크", "cake", display_order=1)
        cases = [  # Given: (상품명, 리뷰 목록, 정답). 튜플의 둘째 값은 숨김 여부
            ("보이는 4·4·5·4 + 숨김 1", [4, 4, 5, 4, (1, True)], "4.3 (4)"),
            ("4·4·5", [4, 4, 5], "4.3 (3)"),
            ("1·2", [1, 2], "1.5 (2)"),
            ("5 한 개", [5], "5.0 (1)"),
            ("리뷰 없음", [], "리뷰 없음"),
            ("숨김만", [(2, True)], "리뷰 없음"),
        ]
        for name, reviews, _ in cases:
            make_product(name, cake, reviews=reviews)
        # When: 목록을 연다
        rows = by_name(list_rows(self.client))
        # Then: 별점 칸이 정답과 같다
        for name, _, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(rows[name]["rating"], expected)

    # 기능: 상품 상세의 별점도 목록과 같게 보인다 (R5) · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    def test_r5_rating_in_detail(self):
        cake = make_category("케이크", "cake", display_order=1)
        cases = [  # Given: (slug, 리뷰 목록, 정답)
            ("rated", [4, 4, 5, 4, (1, True)], "4.3 (4)"),
            ("none", [], "리뷰 없음"),
            ("hidden-only", [(2, True)], "리뷰 없음"),
        ]
        for slug, reviews, _ in cases:
            make_product(slug, cake, slug=slug, reviews=reviews)
        # When: 같은 상품을 목록과 상세에서 연다
        rows = {row["slug"]: row for row in list_rows(self.client)}
        for slug, _, expected in cases:
            with self.subTest(slug=slug):
                # Then: 상세의 리뷰 머리가 정답과 같고, 목록의 별점 칸과도 같다
                self.assertEqual(detail_rating(self.client, slug), expected)
                self.assertEqual(rows[slug]["rating"], expected)

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    def test_r6_name_links_to_detail(self):
        # Given: slug가 cake-001인 상품
        cake = make_category("케이크", "cake", display_order=1)
        make_product("호두 롤", cake, slug="cake-001")
        # When: 목록에서 상품명의 링크를 따라간다
        row = list_rows(self.client)[0]
        response = self.client.get(row["href"])
        # Then: 링크는 /products/cake-001/이고, 열면 같은 상품의 상세다
        self.assertEqual(row["href"], "/products/cake-001/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="product-name">호두 롤<')

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-008 · T-CATALOG-008-FUNC-001
    def test_r7_changes_show_on_next_request(self):
        # Given: 본점 3 + 강남점 4, 리뷰 4점 1개 — 먼저 한 번 열어 본다
        cake = make_category("케이크", "cake", display_order=1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("호두 롤", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4])
        before = list_rows(self.client)[0]
        self.assertEqual((before["stock"], before["rating"]), ("7개", "4.0 (1)"))
        # When: 본점 재고를 8로 바꾸고, 2점 리뷰를 더한 뒤 다시 연다
        Stock.objects.filter(store=main, product=product).update(quantity=8)
        Review.objects.create(product=product, rating=2)
        after = list_rows(self.client)[0]
        # Then: 바로 「12개」(8 + 4), 「3.0 (2)」((4 + 2) ÷ 2)로 보인다
        self.assertEqual(after["stock"], "12개")
        self.assertEqual(after["rating"], "3.0 (2)")

    # 기능: 종류를 고르면 그 종류의 판매 중인 상품만 보이고, 종류 칸에 종류 이름이 보인다 (R8) · F-CATALOG-009 · T-CATALOG-009-FUNC-001
    def test_r8_category_filter_and_category_column(self):
        # Given: 케이크 2개 + 식빵 1개 + 케이크 판매 중지 1개
        cake = make_category("케이크", "cake", display_order=1)
        bread = make_category("식빵", "bread", display_order=2)
        make_product("녹차 롤", cake)
        make_product("호두 롤", cake)
        make_product("중지 롤", cake, is_active=False)
        make_product("우유 식빵", bread)
        cases = [  # (주소, 정답: [(상품명, 종류 칸)])
            ("/products/?category=cake", [("녹차 롤", "케이크"), ("호두 롤", "케이크")]),
            ("/products/?category=bread", [("우유 식빵", "식빵")]),
            ("/products/", [("녹차 롤", "케이크"), ("호두 롤", "케이크"), ("우유 식빵", "식빵")]),
        ]
        for url, expected in cases:
            with self.subTest(url=url):
                # When: 그 주소를 연다
                rows = list_rows(self.client, url)
                # Then: 상품명과 종류 칸이 정답과 같다(판매 중지 상품은 없다)
                self.assertEqual([(row["name"], row["category"]) for row in rows], expected)
