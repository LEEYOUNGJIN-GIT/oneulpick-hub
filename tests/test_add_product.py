"""scripts/add_product.py 단위 테스트 + 화면 정렬(역순)·번호 검색 강조 카드 검증 (표준 unittest)."""
import functools
import importlib.util
import json
import re
import shutil
import subprocess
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


class NumberSearchHighlightTest(unittest.TestCase):
    """v0.5 P0-3 — 번호 검색("03"/"3") 정확 일치 시 가격·리뷰·확인일·구매 버튼이 보이는 강조 카드."""

    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
        cls.products = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))
        cls.node = shutil.which("node") or (
            "/workspace/.local/bin/node" if Path("/workspace/.local/bin/node").exists() else None
        )

    def test_source_has_exact_number_highlight(self):
        for needle in ("parseExactNumQuery", "resolveHighlight", "buildPinnedFacts", "pinned-facts",
                       "price_checked_at", "번호 검색 결과", "특가는 종료될 수 있습니다"):
            self.assertIn(needle, self.src)
        # 기존 딥링크(#pNN / ?item=N) 파서는 그대로 유지
        self.assertIn("^#p0*(\\d{1,3})$", self.src)
        self.assertIn("get('item')", self.src)

    def test_data_preserves_short_links_and_checked_dates(self):
        by_num = {p["num"]: p for p in self.products}
        self.assertEqual(sorted(by_num.keys()), [2, 3, 4, 5, 6, 7, 8, 9, 10, 11])  # #01 제거 (#01 영상·Notion 중단) → #02~#11
        self.assertTrue(by_num[2]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[3]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[4]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[5]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[6]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[7]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[8]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[9]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[10]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertTrue(by_num[11]["short_url"].startswith("https://link.coupang.com/a/"))
        self.assertEqual(by_num[2]["short_url"], "https://link.coupang.com/a/jLBZiJOCMS")
        self.assertEqual(by_num[3]["short_url"], "https://link.coupang.com/a/jMGewpPZv2")
        self.assertEqual(by_num[4]["short_url"], "https://link.coupang.com/a/jOv0i6nvmm")
        self.assertEqual(by_num[5]["short_url"], "https://link.coupang.com/a/jO7DUvskLI")
        self.assertEqual(by_num[6]["short_url"], "https://link.coupang.com/a/jQG00Nnqa4")
        self.assertEqual(by_num[7]["short_url"], "https://link.coupang.com/a/jRPkIqTekS")
        self.assertEqual(by_num[8]["short_url"], "https://link.coupang.com/a/jSyTif2OA0")
        self.assertEqual(by_num[9]["short_url"], "https://link.coupang.com/a/jT3O76Uoou")
        self.assertEqual(by_num[10]["short_url"], "https://link.coupang.com/a/jVPi1erA96")
        self.assertEqual(by_num[11]["short_url"], "https://link.coupang.com/a/jXuezuMN3I")
        # #02 특가 문구는 임의로 바꾸지 않고 확인일만 추가했다
        self.assertEqual(by_num[2]["price_krw"], 23690)
        self.assertIn("23,690원 특가", by_num[2]["headline"])
        self.assertEqual(by_num[2]["price_checked_at"], "2026-12-25")
        self.assertEqual(by_num[3]["price_checked_at"], "2026-12-26")
        self.assertEqual(by_num[2]["video_url"], "https://www.youtube.com/shorts/gSmSeMGp6zs")
        # #04 — 2026-12-27 등록 · 공개 업로드 완료(_KbM_tFQjBY)로 video_url 연결
        self.assertEqual(by_num[4]["price_krw"], 26990)
        self.assertEqual(by_num[4]["review_count"], 53906)
        self.assertEqual(by_num[4]["price_checked_at"], "2026-12-27")
        self.assertEqual(by_num[4]["video_url"], "https://youtube.com/shorts/_KbM_tFQjBY")
        # #05 — 2026-12-27 등록 · 공개 업로드 완료(VivtoybMDGg)로 video_url 연결
        self.assertEqual(by_num[5]["price_krw"], 52820)
        self.assertEqual(by_num[5]["review_count"], 52403)
        self.assertEqual(by_num[5]["price_checked_at"], "2026-12-27")
        self.assertEqual(by_num[5]["video_url"], "https://youtube.com/shorts/VivtoybMDGg")
        self.assertEqual(by_num[5]["headline"], "데우기·해동, 다이얼 두 개로 끝")
        # #06 — 2026-12-28 등록 · 공개 업로드 완료(ncHUYIeoRVg)로 video_url 연결
        self.assertEqual(by_num[6]["price_krw"], 37710)
        self.assertEqual(by_num[6]["review_count"], 29061)
        self.assertEqual(by_num[6]["price_checked_at"], "2026-12-28")
        self.assertEqual(by_num[6]["video_url"], "https://youtube.com/shorts/ncHUYIeoRVg")
        self.assertEqual(by_num[6]["headline"], "책상 부스러기, 470g으로 슥")
        # #07 — 2026-12-29 등록 · 공개 업로드 완료(P-34NEWZbZw)로 video_url 연결
        self.assertEqual(by_num[7]["price_krw"], 43900)
        self.assertEqual(by_num[7]["review_count"], 13936)
        self.assertEqual(by_num[7]["price_checked_at"], "2026-12-29")
        self.assertEqual(by_num[7]["video_url"], "https://youtube.com/shorts/P-34NEWZbZw")
        self.assertEqual(by_num[7]["headline"], "갓 튀긴 치킨, 기름 없이?")
        self.assertEqual(by_num[7]["category"], "주방")
        # #08 — 2026-12-29 등록 · 공개 업로드 완료(V0Jvd8oVoVQ)로 video_url 연결
        self.assertEqual(by_num[8]["price_krw"], 64900)
        self.assertEqual(by_num[8]["review_count"], 22237)
        self.assertEqual(by_num[8]["price_checked_at"], "2026-12-29")
        self.assertEqual(by_num[8]["video_url"], "https://youtube.com/shorts/V0Jvd8oVoVQ")
        self.assertEqual(by_num[8]["headline"], "자취·신혼 6만 원대, 쿠쿠 에그밥솥")
        self.assertEqual(by_num[8]["category"], "주방")
        # #09 — 2026-12-31 공개 업로드 완료(63xdbIdzvgk)로 video_url 연결
        self.assertEqual(by_num[9]["price_krw"], 27900)
        self.assertEqual(by_num[9]["review_count"], 82837)
        self.assertEqual(by_num[9]["price_checked_at"], "2026-12-30")
        self.assertEqual(by_num[9]["video_url"], "https://youtube.com/shorts/63xdbIdzvgk")
        self.assertEqual(by_num[9]["headline"], "내일 영하 9도, 이불 속 아직 차갑죠?")
        self.assertEqual(by_num[9]["category"], "시즌")
        # #10 — 2027-01-01 13:30 공개 업로드 완료(TtNsFVO-25w)로 video_url 연결
        self.assertEqual(by_num[10]["price_krw"], 34990)
        self.assertEqual(by_num[10]["review_count"], 7227)
        self.assertEqual(by_num[10]["price_checked_at"], "2026-12-31")
        self.assertEqual(by_num[10]["video_url"], "https://youtube.com/shorts/TtNsFVO-25w")
        self.assertEqual(by_num[10]["headline"], "오늘 영하 13도, 방은 아직 얼음장?")
        self.assertEqual(by_num[10]["category"], "시즌")
        # #11 — 2027-01-02 13:30 공개 업로드 완료(q14JiwlVDp8)로 video_url 연결
        self.assertEqual(by_num[11]["price_krw"], 25100)
        self.assertEqual(by_num[11]["review_count"], 9999)
        self.assertEqual(by_num[11]["price_checked_at"], "2027-01-01")
        self.assertEqual(by_num[11]["video_url"], "https://youtube.com/shorts/q14JiwlVDp8")
        self.assertEqual(by_num[11]["headline"], "1.7L, 2200W, 얼마?")
        self.assertEqual(by_num[11]["category"], "주방")
        self.assertEqual(by_num[11]["badge"], "추천")

    def test_number_one_removed(self):
        """#01(필립스 보풀제거기, jLvp6tnEdg) 카드는 data/products.json 에서 제거됐다."""
        self.assertNotIn(1, [p["num"] for p in self.products])
        self.assertNotIn("pick-01", [p["id"] for p in self.products])
        blob = json.dumps(self.products, ensure_ascii=False)
        self.assertNotIn("보풀제거기", blob)
        self.assertNotIn("jLvp6tnEdg", blob)

    def test_number_search_in_node(self):
        if not self.node:
            self.skipTest("node runtime not available")
        script = r"""
const app = require('./assets/app.js');
const fs = require('fs');
const products = JSON.parse(fs.readFileSync('./data/products.json', 'utf8')).map(app.normalizeProduct).filter(Boolean).sort(app.sortNewestFirst);
const out = {};
out.order = products.map(p => p.num);
out.parse = ['03', '#3', ' 03 ', '3', '#03', 'abc', '', '0', '12'].map(q => [q, app.parseExactNumQuery(q)]);
function hl(pinned, q) {
  const h = app.resolveHighlight(products, pinned, q);
  return h ? {mode: h.mode, num: h.num, productNum: h.product.num} : null;
}
out.hl03 = hl(null, '03');
out.hl3 = hl(null, '3');
out.hlHash02 = hl(null, '#02');
out.hlGone01 = hl(null, '#01');
out.hlPinned = hl(2, '03');
out.hlNone = hl(null, '99');
out.facts3 = app.buildPinnedFacts(products.find(p => p.num === 3));
out.facts4 = app.buildPinnedFacts(products.find(p => p.num === 4));
out.hl04 = hl(null, '04');
out.match04 = products.filter(p => app.matchesQuery(p, '04')).map(p => p.num);
out.facts2 = app.buildPinnedFacts(products.find(p => p.num === 2));
out.deal2 = app.isDealProduct(products.find(p => p.num === 2));
out.deal3 = app.isDealProduct(products.find(p => p.num === 3));
out.match03 = products.filter(p => app.matchesQuery(p, '03')).map(p => p.num);
out.matchTitle = products.filter(p => app.matchesQuery(p, '가습기')).map(p => p.num);
out.match05 = products.filter(p => app.matchesQuery(p, '05')).map(p => p.num);
out.hl05 = hl(null, '05');
out.facts5 = app.buildPinnedFacts(products.find(p => p.num === 5));
out.match06 = products.filter(p => app.matchesQuery(p, '06')).map(p => p.num);
out.hl06 = hl(null, '06');
out.facts6 = app.buildPinnedFacts(products.find(p => p.num === 6));
out.match07 = products.filter(p => app.matchesQuery(p, '07')).map(p => p.num);
out.hl07 = hl(null, '07');
out.facts7 = app.buildPinnedFacts(products.find(p => p.num === 7));
out.match08 = products.filter(p => app.matchesQuery(p, '08')).map(p => p.num);
out.hl08 = hl(null, '08');
out.facts8 = app.buildPinnedFacts(products.find(p => p.num === 8));
out.match09 = products.filter(p => app.matchesQuery(p, '09')).map(p => p.num);
out.hl09 = hl(null, '09');
out.facts9 = app.buildPinnedFacts(products.find(p => p.num === 9));
out.match10 = products.filter(p => app.matchesQuery(p, '10')).map(p => p.num);
out.hl10 = hl(null, '10');
out.facts10 = app.buildPinnedFacts(products.find(p => p.num === 10));
out.match11 = products.filter(p => app.matchesQuery(p, '11')).map(p => p.num);
out.hl11 = hl(null, '11');
out.facts11 = app.buildPinnedFacts(products.find(p => p.num === 11));
console.log(JSON.stringify(out));
"""
        res = subprocess.run([self.node, "-e", script], capture_output=True, text=True, cwd=str(ROOT), timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["order"], [11, 10, 9, 8, 7, 6, 5, 4, 3, 2])  # 최신순 · #11 → #10 → … → #02
        self.assertEqual(dict(out["parse"]), {
            "03": 3, "#3": 3, " 03 ": 3, "3": 3, "#03": 3,
            "abc": None, "": None, "0": None, "12": 12,
        })
        self.assertEqual(out["hl03"], {"mode": "search", "num": 3, "productNum": 3})
        self.assertEqual(out["hl3"], {"mode": "search", "num": 3, "productNum": 3})
        self.assertEqual(out["hlHash02"], {"mode": "search", "num": 2, "productNum": 2})
        self.assertIsNone(out["hlGone01"])  # #01 제거 후 '#01' 검색 → 강조 카드 없음
        self.assertEqual(out["hlPinned"], {"mode": "deeplink", "num": 2, "productNum": 2})  # 딥링크 우선
        self.assertIsNone(out["hlNone"])
        # 강조 카드: 가격 · 리뷰 · 확인일(price_checked_at)
        f3 = {f["label"]: f["value"] for f in out["facts3"]}
        self.assertEqual(f3["가격"], "28,900원")
        self.assertEqual(f3["리뷰"], "783개")
        self.assertEqual(f3["확인일"], "2026-12-26")
        f2 = {f["label"]: f["value"] for f in out["facts2"]}
        self.assertEqual(f2["가격"], "23,690원")
        self.assertEqual(f2["리뷰"], "50,656개")
        self.assertEqual(f2["확인일"], "2026-12-25")
        f4 = {f["label"]: f["value"] for f in out["facts4"]}
        self.assertEqual(f4["가격"], "26,990원")
        self.assertEqual(f4["리뷰"], "53,906개")
        self.assertEqual(f4["확인일"], "2026-12-27")
        self.assertEqual(out["hl04"], {"mode": "search", "num": 4, "productNum": 4})
        self.assertEqual(out["match04"], [4])
        self.assertEqual(out["hl05"], {"mode": "search", "num": 5, "productNum": 5})
        self.assertEqual(out["match05"], [5])
        f5 = {f["label"]: f["value"] for f in out["facts5"]}
        self.assertEqual(f5["가격"], "52,820원")
        self.assertEqual(f5["리뷰"], "52,403개")
        self.assertEqual(f5["확인일"], "2026-12-27")
        self.assertEqual(out["hl06"], {"mode": "search", "num": 6, "productNum": 6})
        self.assertEqual(out["match06"], [6])
        f6 = {f["label"]: f["value"] for f in out["facts6"]}
        self.assertEqual(f6["가격"], "37,710원")
        self.assertEqual(f6["리뷰"], "29,061개")
        self.assertEqual(f6["확인일"], "2026-12-28")
        self.assertEqual(out["hl07"], {"mode": "search", "num": 7, "productNum": 7})
        self.assertEqual(out["match07"], [7])
        f7 = {f["label"]: f["value"] for f in out["facts7"]}
        self.assertEqual(f7["가격"], "43,900원")
        self.assertEqual(f7["리뷰"], "13,936개")
        self.assertEqual(f7["확인일"], "2026-12-29")
        self.assertEqual(out["hl08"], {"mode": "search", "num": 8, "productNum": 8})
        self.assertEqual(out["match08"], [8])
        f8 = {f["label"]: f["value"] for f in out["facts8"]}
        self.assertEqual(f8["가격"], "64,900원")
        self.assertEqual(f8["리뷰"], "22,237개")
        self.assertEqual(f8["확인일"], "2026-12-29")
        self.assertEqual(out["hl09"], {"mode": "search", "num": 9, "productNum": 9})
        self.assertEqual(out["match09"], [9])
        f9 = {f["label"]: f["value"] for f in out["facts9"]}
        self.assertEqual(f9["가격"], "27,900원")
        self.assertEqual(f9["리뷰"], "82,837개")
        self.assertEqual(f9["확인일"], "2026-12-30")
        self.assertEqual(out["hl10"], {"mode": "search", "num": 10, "productNum": 10})
        self.assertEqual(out["match10"], [10])
        f10 = {f["label"]: f["value"] for f in out["facts10"]}
        self.assertEqual(f10["가격"], "34,990원")
        self.assertEqual(f10["리뷰"], "7,227개")
        self.assertEqual(f10["확인일"], "2026-12-31")
        self.assertEqual(out["hl11"], {"mode": "search", "num": 11, "productNum": 11})
        self.assertEqual(out["match11"], [11])
        f11 = {f["label"]: f["value"] for f in out["facts11"]}
        self.assertEqual(f11["가격"], "25,100원")
        self.assertEqual(f11["리뷰"], "9,999개")
        self.assertEqual(f11["확인일"], "2027-01-01")
        self.assertTrue(out["deal2"] and not out["deal3"])
        self.assertEqual(out["match03"], [3])
        self.assertEqual(out["matchTitle"], [2])


class MobileFirstScreenTest(unittest.TestCase):
    """v0.5.1 — 390×844 첫 화면 안에 고지 + 강조 카드 + '쿠팡에서 보기' 버튼."""

    @classmethod
    def setUpClass(cls):
        cls.css = (ROOT / "assets" / "style.css").read_text(encoding="utf-8")
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")

    def test_mobile_480_media_query_compresses_layout(self):
        m = re.search(r"@media\s*\(max-width:\s*480px\)\s*\{(.*?)\n\}", self.css, re.S)
        self.assertIsNotNone(m, "@media (max-width: 480px) 블록이 있어야 합니다")
        block = m.group(1)
        for needle in (
            ".disclosure", ".hero", ".brand-mark", ".yt-btn", ".pinned-card",
            ".pinned-headline", ".pinned-facts", ".pinned-summary", "-webkit-line-clamp: 2",
            ".pinned-card .card-actions .btn", ".controls",
        ):
            self.assertIn(needle, block, needle)

    def test_viewport_meta_and_highlight_before_controls(self):
        self.assertIn('name="viewport"', self.html)
        self.assertIn("width=device-width", self.html)
        # 강조 카드 섹션이 검색·카테고리보다 먼저 그려져 첫 화면에 바로 보인다
        self.assertLess(self.html.index('id="pinned-pick"'), self.html.index('class="controls"'))


class AnalyticsHookTest(unittest.TestCase):
    """v0.5.1 — GA4/UTM 확장 훅 자리만 남기고 기본 비활성(추적 스크립트·쿠키 0건)."""

    @classmethod
    def setUpClass(cls):
        cls.src = (ROOT / "assets" / "app.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.node = shutil.which("node") or (
            "/workspace/.local/bin/node" if Path("/workspace/.local/bin/node").exists() else None
        )

    def test_source_has_ga4_hook_disabled(self):
        self.assertIn("ga4_id: null", self.src)
        self.assertIn("ANALYTICS_CONFIG", self.src)
        self.assertIn("initAnalytics", self.src)
        self.assertIn("누적 조회 1,000회", self.src)
        # gtag 로더 URL 은 app.js 의 조건부 훅 안에만 있다 (ga4_id 가 null 이면 실행되지 않는다)
        self.assertEqual(self.src.count("googletagmanager.com/gtag/js"), 1)
        self.assertNotIn("googletagmanager", self.html)

    def test_index_html_loads_no_tracker(self):
        self.assertNotIn("<script", self.html.replace('<script src="assets/app.js" defer></script>', ""))
        self.assertNotIn("gtag(", self.html)
        self.assertNotIn("googletagmanager", self.html)

    def test_init_analytics_noop_in_node(self):
        if not self.node:
            self.skipTest("node runtime not available")
        script = (
            "const app = require('./assets/app.js');"
            "console.log(JSON.stringify({id: app.ANALYTICS_CONFIG.ga4_id, res: app.initAnalytics()}));"
        )
        res = subprocess.run([self.node, "-e", script], capture_output=True, text=True, cwd=str(ROOT), timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertIsNone(out["id"])
        self.assertFalse(out["res"]["loaded"])


if __name__ == "__main__":
    unittest.main()