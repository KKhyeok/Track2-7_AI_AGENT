"""문제 1 · 2 기능(CATALOG · PRICING · COMMON)의 ID 검사: 형식 · 중복 · 매핑과 테스트 주석 · 끊어진 참조."""

from django.test import SimpleTestCase

from catalog.tests import ids

DOMAINS = {"CATALOG", "PRICING", "COMMON"}


class FeatureIdTests(SimpleTestCase):
    def test_ids_format_and_unique(self):
        self.assertEqual(ids.format_and_duplicates(DOMAINS), [])

    def test_ids_mapping_matches_test_comments(self):
        self.assertEqual(ids.mapping_vs_comments(DOMAINS), [])

    def test_ids_no_broken_references(self):
        self.assertEqual(ids.broken_references(DOMAINS), [])
