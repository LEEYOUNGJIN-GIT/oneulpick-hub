"""scripts/add_product.py 단위 테스트 + 화면 정렬(역순) 검증 (표준 unittest)."""
import functools
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("add_product", ROOT / "scripts" / "add_product.py")
add_product_mod = importlib.util.module_from_spec(SPEC)
sys.modules["add_product"] = add_product_mod
SPEC.loader.exec_module(add_product_mod)


def base_args(data_path, **overrides):
    args = [
        "--data", str(data_path),
        "--num", "1",
        "--title", "테스트 상품",
        "--category", "주방",
        "--summary", "설명 문장입니다.",
        "--short-url", "https://link.coupang.com/a/TEST01",
        "--date-added", "2026-12-25",
    ]
    extra = []
    for key, value in overrides.items():
        flag = "--" + key.replace("_", "-")
        extra.extend([flag, str(value)])
    return args + extra


class AddProductTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name) / "data" / "products.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, argv):
        return add_product_mod.main(argv)

    def test_add_first_product(self):
        code = self.run_cli(base_args(self.data))
        self.assertEqual(code, 0)
        products = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual(len(products), 1)
        p = products[0]
        self.assertEqual(p["id"], "pick-01")
        self.assertEqual(p["num"], 1)
        self.assertEqual(p["category"], "주방")
        self.assertIsNone(p["video_url"])
        self.assertIsNone(p["badge"])

    def test_sorted_by_num(self):
        self.assertEqual(self.run_cli(base_args(self.data, num=3)), 0)
        self.assertEqual(
            self.run_cli(base_args(self.data, num=1, title="첫 상품")), 0
        )
        products = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual([p["num"] for p in products], [1, 3])
        self.assertEqual([p["id"] for p in products], ["pick-01", "pick-03"])

    def test_duplicate_num_rejected(self):
        self.assertEqual(self.run_cli(base_args(self.data)), 0)
        code = self.run_cli(base_args(self.data, title="다른 상품", id="pick-x"))
        self.assertEqual(code, 2)
        products = json.loads(self.data.read_text(encoding="utf-8"))
        self.assertEqual(len(products), 1)

    def test_duplicate_id_rejected(self):
        self.assertEqual(self.run_cli(base_args(self.data, id="custom")), 0)
        code = self.run_cli(base_args(self.data, num=2, id="custom"))
        self.assertEqual(code, 2)

    def test_invalid_category_rejected(self):
        with self.assertRaises(SystemExit):
            add_product_mod.main([
                "--data", str(self.data), "--num", "1", "--title", "x",
                "--category", "가전", "--summary", "s",
                "--short-url", "https://link.coupang.com/a/X",
            ])

    def test_non_url_short_url_rejected(self):
        code = self.run_cli(base_args(self.data, short_url="not-a-url"))
        self.assertEqual(code, 2)
        self.assertFalse(self.data.exists())

    def test_optional_fields_stored(self):
        code = self.run_cli(base_args(
            self.data,
            video_url="https://www.youtube.com/shorts/abc123",
            badge="인기",
        ))
        self.assertEqual(code, 0)
        p = json.loads(self.data.read_text(encoding="utf-8"))[0]
        self.assertEqual(p["video_url"], "https://www.youtube.com/shorts/abc123")
        self.assertEqual(p["badge"], "인기")

    def test_validate_detects_problems(self):
        self.data.parent.mkdir(parents=True, exist_ok=True)
        self.data.write_text(json.dumps([
            {"id": "a", "num": 1, "title": "x", "category": "주방",
             "summary": "", "short_url": "https://link.coupang.com/a/A",
             "date_added": "2026-12-25"},
            {"id": "a", "num": 1, "title": "y", "category": "없는카테고리",
             "summary": "", "short_url": "ftp://bad", "date_added": "2026/12/25"},
        ], ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.run_cli(["--data", str(self.data), "--validate"]), 1)

    def test_validate_passes_on_empty(self):
        self.assertEqual(self.run_cli(["--data", str(self.data), "--validate"]), 0)

    def test_optional_banner_fields_stored(self):
        code = self.run_cli(base_args(
            self.data,
            price_krw=23690,
            review_count=50656,
            price_note="2026-12-25 기준 · 골드박스 특가 · 로켓배송",
            headline="겨울밤 목 칼칼할 때 · 23,690원 특가",
        ))
        self.assertEqual(code, 0)
        p = json.loads(self.data.read_text(encoding="utf-8"))[0]
        self.assertEqual(p["price_krw"], 23690)
        self.assertEqual(p["review_count"], 50656)
        self.assertEqual(p["price_note"], "2026-12-25 기준 · 골드박스 특가 · 로켓배송")
        self.assertEqual(p["headline"], "겨울밤 목 칼칼할 때 · 23,690원 특가")

    def test_optional_banner_fields_omitted_by_default(self):
        self.assertEqual(self.run_cli(base_args(self.data)), 0)
        p = json.loads(self.data.read_text(encoding="utf-8"))[0]
        for key in ("price_krw", "review_count", "price_note", "headline", "price_checked_at"):
            self.assertNotIn(key, p)

    def test_price_checked_at_stored(self):
        code = self.run_cli(base_args(self.data, price_checked_at="2026-12-26"))
        self.assertEqual(code, 0)
        p = json.loads(self.data.read_text(encoding="utf-8"))[0]
        self.assertEqual(p["price_checked_at"], "2026-12-26")

    def test_invalid_price_checked_at_rejected(self):
        code = self.run_cli(base_args(self.data, price_checked_at="2026/12/26"))
        self.assertEqual(code, 2)
        self.assertFalse(self.data.exists())

    def test_invalid_price_krw_rejected(self):
        self.assertEqual(self.run_cli(base_args(self.data, price_krw=0)), 2)
        self.assertFalse(self.data.exists())

    def test_invalid_review_count_rejected(self):
        self.assertEqual(self.run_cli(base_args(self.data, review_count=-1)), 2)
        self.assertFalse(self.data.exists())

    def test_list_empty(self):
        self.assertEqual(self.run_cli(["--data", str(self.data), "--list"]), 0)


class DisplayOrderTest(unittest.TestCase):
    """assets/app.js 기본 상품 목록은 최신순(높은 num이 맨 위)으로 정렬한다."""

    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")

    def test_sort_newest_first_comparator(self):
        match = re.search(
            r"function sortNewestFirst\(a, b\)\s*\{\s*return ([^;]+);", self.src
        )
        self.assertIsNotNone(match, "sortNewestFirst 비교 함수가 app.js에 있어야 합니다")
        comparator = eval("lambda a, b: " + match.group(1).strip())
        items = [SimpleNamespace(num=1), SimpleNamespace(num=2), SimpleNamespace(num=3)]
        ordered = sorted(items, key=functools.cmp_to_key(comparator))
        self.assertEqual([p.num for p in ordered], [3, 2, 1])

    def test_default_list_uses_newest_first(self):
        self.assertIn(".sort(sortNewestFirst)", self.src)
        self.assertNotIn("return a.num - b.num", self.src)

    def test_pinned_keeps_deeplink_first_then_newest_first(self):
        self.assertIn("return pa - pb || sortNewestFirst(a, b);", self.src)


if __name__ == "__main__":
    unittest.main()
