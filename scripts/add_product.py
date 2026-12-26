#!/usr/bin/env python3
"""오늘의 픽 — 상품 1건 추가 CLI.

예시:
  python3 scripts/add_product.py \\
    --num 1 \\
    --title "접이식 주방 배수구 커버" \\
    --category 주방 \\
    --summary "설거지 후 물기를 잡아 주는 실리콘 커버." \\
    --short-url "https://link.coupang.com/a/XXXXXX" \\
    --video-url "https://www.youtube.com/shorts/XXXXXXXXXXX" \\
    --badge "인기"

  python3 scripts/add_product.py --list
  python3 scripts/add_product.py --validate

표준 라이브러리만 사용합니다. (Python 3.8+)
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

CATEGORIES = ["생활", "주방", "정리", "시즌"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED_KEYS = ["id", "num", "title", "category", "summary", "short_url", "date_added"]

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "products.json"


class ProductError(ValueError):
    """상품 데이터 검증 오류."""


def load_products(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ProductError("products.json 최상위 값은 배열이어야 합니다.")
    return data


def save_products(path: Path, products: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(products, key=lambda p: p.get("num", 0))
    with path.open("w", encoding="utf-8") as fh:
        json.dump(ordered, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def _is_http_url(value: str) -> bool:
    try:
        parsed = urlparse(value)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except ValueError:
        return False


def is_coupang_domain(value: str) -> bool:
    host = (urlparse(value).hostname or "").lower()
    return host == "coupang.com" or host.endswith(".coupang.com")


def validate_product(p: Any) -> List[str]:
    """상품 1건의 문제 목록을 돌려준다. 빈 리스트면 정상."""
    problems: List[str] = []
    if not isinstance(p, dict):
        return ["상품 항목이 객체가 아닙니다."]

    for key in REQUIRED_KEYS:
        if key not in p:
            problems.append(f"필수 필드 누락: {key}")

    num = p.get("num")
    if not isinstance(num, int) or isinstance(num, bool) or num < 1:
        problems.append("num 은 1 이상의 정수여야 합니다.")

    for key in ("id", "title", "category", "summary", "short_url"):
        if key in p and not isinstance(p.get(key), str):
            problems.append(f"{key} 는 문자열이어야 합니다.")

    if isinstance(p.get("title"), str) and not p["title"].strip():
        problems.append("title 이 비어 있습니다.")

    if isinstance(p.get("category"), str) and p["category"] not in CATEGORIES:
        problems.append(f"category 는 {CATEGORIES} 중 하나여야 합니다: {p['category']!r}")

    short_url = p.get("short_url", "")
    if isinstance(short_url, str) and short_url:
        if not _is_http_url(short_url):
            problems.append(f"short_url 이 올바른 http(s) URL 이 아닙니다: {short_url!r}")
        elif not is_coupang_domain(short_url):
            problems.append(
                f"short_url 호스트가 쿠팡 도메인이 아닙니다: {short_url!r}"
            )

    video_url = p.get("video_url")
    if video_url is not None and video_url != "":
        if not isinstance(video_url, str) or not _is_http_url(video_url):
            problems.append(f"video_url 이 올바른 http(s) URL 이 아닙니다: {video_url!r}")

    date_added = p.get("date_added", "")
    if isinstance(date_added, str) and date_added:
        if not DATE_RE.match(date_added):
            problems.append(f"date_added 는 YYYY-MM-DD 형식이어야 합니다: {date_added!r}")
        else:
            try:
                _dt.date.fromisoformat(date_added)
            except ValueError:
                problems.append(f"date_added 가 실제 날짜가 아닙니다: {date_added!r}")

    badge = p.get("badge")
    if badge is not None and badge != "" and not isinstance(badge, str):
        problems.append("badge 는 문자열이어야 합니다.")

    price_krw = p.get("price_krw")
    if price_krw is not None and (
        not isinstance(price_krw, int) or isinstance(price_krw, bool) or price_krw <= 0
    ):
        problems.append("price_krw 는 양의 정수여야 합니다.")

    review_count = p.get("review_count")
    if review_count is not None and (
        not isinstance(review_count, int) or isinstance(review_count, bool) or review_count < 0
    ):
        problems.append("review_count 는 0 이상의 정수여야 합니다.")

    for key in ("price_note", "headline"):
        value = p.get(key)
        if value is not None and not isinstance(value, str):
            problems.append(f"{key} 는 문자열이어야 합니다.")

    price_checked_at = p.get("price_checked_at")
    if price_checked_at is not None and price_checked_at != "":
        if not isinstance(price_checked_at, str) or not DATE_RE.match(price_checked_at):
            problems.append(
                f"price_checked_at 는 YYYY-MM-DD 형식이어야 합니다: {price_checked_at!r}"
            )
        else:
            try:
                _dt.date.fromisoformat(price_checked_at)
            except ValueError:
                problems.append(
                    f"price_checked_at 가 실제 날짜가 아닙니다: {price_checked_at!r}"
                )

    return problems


def build_product(args: argparse.Namespace) -> Dict[str, Any]:
    num = int(args.num)
    product_id = (args.id or f"pick-{num:02d}").strip()
    date_added = (args.date_added or _dt.date.today().isoformat()).strip()

    product: Dict[str, Any] = {
        "id": product_id,
        "num": num,
        "title": args.title.strip(),
        "category": args.category,
        "summary": (args.summary or "").strip(),
        "short_url": args.short_url.strip(),
        "video_url": (args.video_url or "").strip() or None,
        "date_added": date_added,
        "badge": (args.badge or "").strip() or None,
    }

    # 선택 필드: 딥링크 고정 배너·메시지 일치용 (값이 있을 때만 저장)
    if getattr(args, "price_krw", None) is not None:
        product["price_krw"] = int(args.price_krw)
    if getattr(args, "review_count", None) is not None:
        product["review_count"] = int(args.review_count)
    if getattr(args, "price_note", None):
        product["price_note"] = args.price_note.strip()
    if getattr(args, "headline", None):
        product["headline"] = args.headline.strip()
    if getattr(args, "price_checked_at", None):
        product["price_checked_at"] = args.price_checked_at.strip()
    return product


def add_product(
    products: List[Dict[str, Any]], product: Dict[str, Any]
) -> List[Dict[str, Any]]:
    problems = validate_product(product)
    if problems:
        raise ProductError("; ".join(problems))

    for existing in products:
        if existing.get("id") == product["id"]:
            raise ProductError(f"이미 같은 id 가 있습니다: {product['id']}")
        if existing.get("num") == product["num"]:
            raise ProductError(
                f"이미 #{product['num']:02d} 번 상품이 있습니다: {existing.get('title')}"
            )

    return sorted(products + [product], key=lambda p: p["num"])


def validate_collection(products: List[Dict[str, Any]]) -> List[str]:
    problems: List[str] = []
    seen_ids: Dict[str, int] = {}
    seen_nums: Dict[int, int] = {}

    for index, p in enumerate(products):
        label = f"[{index}]"
        if isinstance(p, dict) and "id" in p:
            label += f" id={p.get('id')!r}"
        for problem in validate_product(p):
            problems.append(f"{label} {problem}")
        if isinstance(p, dict):
            pid = p.get("id")
            num = p.get("num")
            if isinstance(pid, str):
                if pid in seen_ids:
                    problems.append(f"{label} id 중복: {pid!r}")
                seen_ids[pid] = index
            if isinstance(num, int):
                if num in seen_nums:
                    problems.append(f"{label} num 중복: {num}")
                seen_nums[num] = index
    return problems


def _print_list(products: List[Dict[str, Any]]) -> None:
    if not products:
        print("등록된 상품이 없습니다. (data/products.json = [])")
        return
    for p in sorted(products, key=lambda x: x.get("num", 0)):
        badge = f" [{p.get('badge')}]" if p.get("badge") else ""
        print(
            f"#{int(p.get('num', 0)):02d}  {p.get('category', ''):<3}  "
            f"{p.get('title', '')}{badge}  ({p.get('date_added', '')})"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="오늘의 픽 상품 1건을 data/products.json 에 추가합니다.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("표준 라이브러리만", 1)[0],
    )
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH,
                        help="products.json 경로 (기본: data/products.json)")
    parser.add_argument("--num", type=int, help="상품 번호 (1 이상 정수, 화면엔 #01)")
    parser.add_argument("--id", help="고유 ID (기본: pick-{num:02d})")
    parser.add_argument("--title", help="상품명")
    parser.add_argument("--category", choices=CATEGORIES, help="카테고리")
    parser.add_argument("--summary", help="1~2문장 설명")
    parser.add_argument("--short-url", dest="short_url", help="쿠팡 파트너스 링크 (https://...)")
    parser.add_argument("--video-url", dest="video_url", help="쇼츠 URL (선택)")
    parser.add_argument("--date-added", dest="date_added", help="등록일 YYYY-MM-DD (기본: 오늘)")
    parser.add_argument("--badge", help="배지 문구 (선택, 예: 인기)")
    parser.add_argument("--price-krw", dest="price_krw", type=int,
                        help="확인가격(원, 선택) — 딥링크 고정 배너에 표시")
    parser.add_argument("--review-count", dest="review_count", type=int,
                        help="리뷰 수(선택) — 딥링크 고정 배너에 표시")
    parser.add_argument("--price-note", dest="price_note",
                        help="가격 기준 메모 (선택, 예: 2026-12-25 기준 · 골드박스 특가 · 로켓배송)")
    parser.add_argument("--headline", help="딥링크 배너 헤드라인 (선택, 영상 헤드라인과 동일 문구)")
    parser.add_argument("--price-checked-at", dest="price_checked_at",
                        help="가격 확인일 YYYY-MM-DD (선택)")

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="등록된 상품 목록 출력")
    mode.add_argument("--validate", action="store_true", help="products.json 검증")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        products = load_products(args.data)
    except (ProductError, json.JSONDecodeError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1

    if args.list:
        _print_list(products)
        return 0

    if args.validate:
        problems = validate_collection(products)
        if problems:
            print(f"검증 실패: {len(problems)}건", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        print(f"검증 통과: 상품 {len(products)}건")
        return 0

    missing = [
        flag for flag, value in (
            ("--num", args.num),
            ("--title", args.title),
            ("--category", args.category),
            ("--summary", args.summary),
            ("--short-url", args.short_url),
        ) if value is None or (isinstance(value, str) and not value.strip())
    ]
    if missing:
        parser.error("필수 인자가 없습니다: " + ", ".join(missing))

    product = build_product(args)
    if not is_coupang_domain(product["short_url"]):
        print(
            "주의: short_url 호스트가 쿠팡 도메인이 아닙니다. "
            "실제 쿠팡 파트너스 링크인지 확인하세요.",
            file=sys.stderr,
        )

    try:
        products = add_product(products, product)
    except ProductError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2

    save_products(args.data, products)
    print(f"추가 완료: #{product['num']:02d} {product['title']} → {args.data}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
