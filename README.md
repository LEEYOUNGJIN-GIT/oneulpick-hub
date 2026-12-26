# 오늘의 픽 — 링크 허브

> 매일 쓰기 좋은 생활·시즌템을 한눈에 정리하는 큐레이션  
> YouTube **[@OneulPickLabKR](https://www.youtube.com/@OneulPickLabKR)** 프로필 링크용 상품 모음 페이지

- **공개 URL**: https://leeyoungjin-git.github.io/oneulpick-hub/
- **구성**: 순수 HTML / CSS / JS (빌드 도구·외부 프레임워크 없음, GitHub Pages `main` / 루트 배포)
- **데이터**: `data/products.json` — 이 파일만 수정하면 페이지에 자동 반영됩니다. (현재 `#02`·`#03` 등록. `#01` 은 쇼츠 영상 비공개 삭제·Notion `중단`으로 카드 제거 — v0.5.1)
- **v0.5.1 모바일 첫 화면**: `@media (max-width: 480px)` 압축 — 390×844 첫 화면 안에 상단 고지 + 강조 카드(번호 검색·`#pNN` 딥링크) + `쿠팡에서 보기` 버튼이 스크롤 없이 들어옵니다.
- **GA4/UTM 확장 훅**: `assets/app.js → ANALYTICS_CONFIG.ga4_id: null` 로 자리만 둠(현재 추적 스크립트·쿠키 0건). 누적 조회 1,000회 도달 시 `ga4_id` 에 측정 ID만 넣으면 `initAnalytics()` 가 조건부 로드합니다.

## 화면 구성

| 영역 | 내용 |
|---|---|
| 상단 고정 고지 | `※ 이 페이지에 게시된 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.` (스크롤해도 항상 보이도록 sticky) |
| 브랜드 헤더 | 오늘의 픽 · `@OneulPickLabKR` · 한 줄 소개 · 유튜브 채널 바로가기 버튼 |
| 검색·필터 | 번호 검색(`#01`, `01`, `1`) / 키워드 검색 / 카테고리 칩(전체·생활·주방·정리·시즌). **번호가 정확히 일치하면(`03`·`3`·`#03`) 해당 상품을 가격·리뷰·확인일(`price_checked_at`)·구매 버튼이 바로 보이는 강조 카드로 보여 줍니다 (v0.5 P0-3)** |
| 딥링크 고정 배너 | `https://leeyoungjin-git.github.io/oneulpick-hub/#p02` 또는 `?item=2` 로 들어오면 해당 상품을 최상단에 하이라이트 고정하고, 영상 헤드라인과 같은 문구(`headline`)를 크게 보여 줍니다 (딥링크가 번호 검색 강조 카드보다 우선) |
| 카드 목록 | `data/products.json`을 읽어 동적 렌더링. 기본 정렬은 최신순(높은 `num`이 맨 위, 예: `#02` → `#01`). 0건이면 “준비 중” 안내 화면 표시 |
| 푸터 | 대가성 고지 재안내 · 가격/재고 주의 문구 · `© 2026 오늘의 픽` |

## 파일 구조

```
.
├── index.html            # 페이지 마크업 (meta/OG 태그 포함)
├── assets/
│   ├── style.css         # 모바일 최우선 반응형 스타일
│   └── app.js            # products.json 로드 · 검색/필터 · 카드 렌더링
├── data/
│   └── products.json     # 상품 데이터 (최신순 표시, 현재 #02~#03 등록)
├── scripts/
│   └── add_product.py    # 상품 1건 추가 CLI (선택)
├── tests/
│   └── test_add_product.py
├── LICENSE               # MIT
└── .nojekyll             # GitHub Pages Jekyll 처리 비활성화
```

## 상품 1건 추가하기

### 방법 1 — CLI 스크립트 (권장)

```bash
python3 scripts/add_product.py \
  --num 1 \
  --title "상품명" \
  --category 주방 \
  --summary "한두 문장 설명" \
  --short-url "https://link.coupang.com/a/XXXXXX" \
  --video-url "https://www.youtube.com/shorts/XXXXXXXX" \
  --badge "인기" \
  --price-krw 23690 \
  --review-count 50656 \
  --price-note "2026-12-25 기준 · 골드박스 특가 · 로켓배송" \
  --headline "겨울밤 목 칼칼할 때 · 23,690원 특가"
```

- `--short-url` : 쿠팡 파트너스에서 발급받은 **실제** 링크만 넣습니다. (가짜·임의 링크 금지)
- `--video-url`, `--badge` 는 선택입니다.
- `--price-krw`, `--review-count`, `--price-note`, `--headline`, `--price-checked-at` 은 선택(딥링크 고정 배너용)이며, 값이 없으면 저장하지 않습니다.
- `id` 를 생략하면 `pick-01` 형식으로 자동 생성됩니다. (`--id pick-01` 로 지정 가능)
- `date_added` 를 생략하면 오늘 날짜(YYYY-MM-DD)가 들어갑니다.
- 같은 번호(`num`)나 같은 `id` 가 이미 있으면 거부합니다.
- 추가 후 `data/products.json` 은 `num` 오름차순으로 저장되며, 화면 목록은 최신 번호가 위로 오도록 역순(`num` 내림차순)으로 표시됩니다.

```bash
python3 scripts/add_product.py --list       # 등록된 상품 목록 보기
python3 scripts/add_product.py --validate   # 데이터 형식·중복 검사
```

### 방법 2 — JSON 직접 편집

`data/products.json` 배열에 객체 1개를 추가합니다.

```json
[
  {
    "id": "pick-01",
    "num": 1,
    "title": "상품명",
    "category": "주방",
    "summary": "한두 문장 설명",
    "short_url": "https://link.coupang.com/a/XXXXXX",
    "video_url": "https://www.youtube.com/shorts/XXXXXXXX",
    "date_added": "2026-12-25",
    "badge": "인기"
  }
]
```

### 상품 JSON 스키마

| 필드 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `id` | string | 권장 | 고유 ID. 생략 시 `pick-{num 2자리}`. 중복 불가 |
| `num` | integer | ✅ | 쇼츠에서 부르는 번호(1 이상 정수). 화면에는 `#01`처럼 2자리로 표시 |
| `title` | string | ✅ | 상품명 |
| `category` | string | ✅ | `생활` · `주방` · `정리` · `시즌` 중 하나 |
| `summary` | string | 권장 | 1~2문장 설명 (카드에서 최대 3줄 표시) |
| `short_url` | string | ✅ | 쿠팡 파트너스 링크 (`https://`). 비어 있으면 “링크 준비 중”으로 표시 |
| `video_url` | string \| null | 선택 | 해당 상품을 소개한 쇼츠 URL. 있으면 “쇼츠 보기” 버튼 표시 |
| `date_added` | string | 권장 | `YYYY-MM-DD` 등록일 |
| `badge` | string \| null | 선택 | `인기` · `신상` · `가성비` 등 짧은 배지 문구 |
| `price_krw` | integer | 선택 | 확인가격(원). 딥링크 고정 배너에 표시 |
| `review_count` | integer | 선택 | 리뷰 수. 딥링크 고정 배너에 표시 |
| `price_note` | string | 선택 | 가격 기준 메모 (예: `2026-12-25 기준 · 골드박스 특가 · 로켓배송`) |
| `headline` | string | 선택 | 딥링크 고정 배너의 헤드라인. 쇼츠 헤드라인과 같은 문구를 넣습니다 |
| `price_checked_at` | string | 선택 | 가격 확인일 `YYYY-MM-DD` |

> 가격·리뷰 수는 **확인 시점 기준**의 참고값이며, 가격·재고·배송 정보는 클릭 시점의 쿠팡 기준입니다. 카드에는 사실과 다른 내용을 적지 않습니다.

### 딥링크 고정 배너

- `https://leeyoungjin-git.github.io/oneulpick-hub/#p02` · `?item=2` · `#2` 로 접속하면 `#02` 상품이
  검색창 위 최상단에 하이라이트 고정되고, `headline` 문구와 확인가격·리뷰 수·가격 메모가 표시됩니다.
- `#p02` 는 쇼츠 설명란·고정 댓글의 `프로필 링크 → #02 검색` 동선과 맞춘 주소입니다.
- 배너의 `전체 상품 목록 보기` 를 누르면 딥링크가 해제됩니다.

### 상품 추가 후 배포

```bash
git add data/products.json
git commit -m "feat: add pick #01"
git push origin main
```

GitHub Pages(`main` / 루트)가 자동 재배포합니다. 보통 1~2분 뒤 반영되며, 페이지는 로드할 때마다 `data/products.json` 을 새로 받아옵니다.

## 로컬 미리보기

`fetch()` 로 JSON 을 읽으므로 파일을 바로 여는 대신 간단한 서버로 엽니다.

```bash
python3 -m http.server 8000
# http://localhost:8000/
```

## 테스트

```bash
python3 -m unittest discover -s tests -v
```

## 운영 원칙 (광고 표시)

- 대가성 문구는 **페이지 상단에 스크롤 없이 항상 보이도록** 고정되어 있고, 푸터에도 다시 안내합니다.
- 쿠팡 로고·트레이드마크는 사용하지 않으며, 코랄/오렌지 계열의 자체 브랜드 색만 사용합니다.
- 제휴 링크에는 `rel="sponsored noopener noreferrer"` 와 “광고” 표시가 붙습니다.
- 상품 링크가 아직 발급되지 않은 동안에는 **가짜 상품명·가짜 제휴 링크를 넣지 않고** 준비 상태 화면만 보여 줍니다.

## 라이선스

[MIT](./LICENSE) © 2026 오늘의 픽
