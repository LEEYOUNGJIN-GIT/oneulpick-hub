/* 오늘의 픽 — data/products.json 기반 동적 렌더링
   상품을 추가할 때는 data/products.json 만 수정하면 됩니다.
   v0.5 P0-3: 번호(#03 / 03 / 3) 정확 일치 검색 → 가격·리뷰·확인일(price_checked_at)·구매 버튼이
   바로 보이는 강조 카드. 기존 #pNN 딥링크·?item=N·단축링크 동작은 그대로 유지한다. */

(function () {
  'use strict';

  var CATEGORIES = ['전체', '생활', '주방', '정리', '시즌'];
  var DATA_URL = 'data/products.json';
  var isBrowser = (typeof document !== 'undefined');

  /* v0.5.1 — GA4/UTM 확장 훅 자리 (현재 비활성: ga4_id: null → 추적 스크립트 로드 0건 · 쿠키 0개)
     켜는 조건: 누적 조회 1,000회 (oneulpick-pipeline docs/BACKLOG_V05_1.md)
     켜는 법: ga4_id 에 GA4 측정 ID("G-XXXX")만 넣으면 initAnalytics() 가 gtag.js 를 조건부로 로드한다. */
  var ANALYTICS_CONFIG = {
    ga4_id: null,
    ga4_min_trigger: '누적 조회 1,000회',
    send_page_view: true
  };

  function initAnalytics() {
    if (!ANALYTICS_CONFIG.ga4_id) {
      return { loaded: false, reason: 'ga4_id null — 추적 스크립트 로드 안 함' };
    }
    if (!isBrowser) return { loaded: false, reason: 'no browser' };
    var id = String(ANALYTICS_CONFIG.ga4_id).trim();
    if (!/^G-[A-Z0-9]+$/i.test(id)) return { loaded: false, reason: 'invalid ga4_id' };
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
    document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('js', new Date());
    window.gtag('config', id, { send_page_view: !!ANALYTICS_CONFIG.send_page_view });
    return { loaded: true, ga4_id: id };
  }

  function byId(id) {
    return (isBrowser && document && document.getElementById) ? document.getElementById(id) : null;
  }

  var els = {
    search: byId('search'),
    clear: byId('clear-search'),
    chips: byId('category-chips'),
    count: byId('result-count'),
    grid: byId('product-grid'),
    empty: byId('state-empty'),
    noresult: byId('state-noresult'),
    error: byId('state-error'),
    retry: byId('retry-btn'),
    reset: byId('reset-filter-btn'),
    pinned: byId('pinned-pick')
  };

  var state = {
    products: [],
    query: '',
    category: '전체',
    loaded: false,
    pinnedNum: null
  };

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  /* 기본 상품 목록 정렬: 최신(높은 번호)이 맨 위 — 예: #02, #01 */
  function sortNewestFirst(a, b) {
    return b.num - a.num;
  }

  function formatNumber(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  /* 영상 프로필 링크 딥링크: 해시 #p02(또는 #p2, #02) · 쿼리 ?item=2(또는 p02) → 상품 번호 */
  function parseDeepLinkNum() {
    var hash = (window.location.hash || '').trim();
    var hm = hash.match(/^#p0*(\d{1,3})$/i);
    if (hm) return Number(hm[1]);
    try {
      var item = new URLSearchParams(window.location.search).get('item');
      var im = (item || '').trim().match(/^(?:p|#)?0*(\d{1,3})$/i);
      if (im) return Number(im[1]);
    } catch (e) { /* 구형 브라우저: 해시만 사용 */ }
    return null;
  }

  function findProductByNum(products, num) {
    var list = Array.isArray(products) ? products : state.products;
    for (var i = 0; i < list.length; i++) {
      if (list[i] && list[i].num === num) return list[i];
    }
    return null;
  }

  /* "03", "#03", "3" 같은 번호 검색을 정확 일치 번호로 해석한다. 번호가 아니면 null. */
  function parseExactNumQuery(rawQuery) {
    var q = String(rawQuery === undefined || rawQuery === null ? '' : rawQuery).trim().toLowerCase();
    if (!q) return null;
    var m = q.match(/^#?0*(\d{1,3})$/);
    if (!m) return null;
    var n = Number(m[1]);
    return (isFinite(n) && n > 0) ? n : null;
  }

  /* 강조 카드 대상: #pNN 딥링크가 최우선, 없으면 번호 정확 일치 검색 결과. */
  function resolveHighlight(products, pinnedNum, query) {
    if (pinnedNum !== null && pinnedNum !== undefined) {
      var pinned = findProductByNum(products, pinnedNum);
      if (pinned) return { product: pinned, mode: 'deeplink', num: pinnedNum };
    }
    var num = parseExactNumQuery(query);
    if (num !== null) {
      var hit = findProductByNum(products, num);
      if (hit) return { product: hit, mode: 'search', num: num };
    }
    return null;
  }

  /* 강조 카드에 바로 보여 줄 구매 근거 — 가격 · 리뷰 · 확인일(price_checked_at). */
  function buildPinnedFacts(p) {
    var facts = [];
    if (typeof p.price_krw === 'number') {
      facts.push({
        label: '가격',
        value: formatNumber(p.price_krw) + '원',
        note: p.price_checked_at ? (p.price_checked_at + ' 확인 기준') : ''
      });
    }
    if (typeof p.review_count === 'number') {
      facts.push({ label: '리뷰', value: formatNumber(p.review_count) + '개', note: '' });
    }
    if (p.price_checked_at) {
      facts.push({ label: '확인일', value: p.price_checked_at, note: '가격·특가는 변동될 수 있음' });
    } else if (p.price_note) {
      facts.push({ label: '가격 메모', value: p.price_note, note: '가격·특가는 변동될 수 있음' });
    }
    return facts;
  }

  function isDealProduct(p) {
    var text = (p.headline || '') + ' ' + (p.price_note || '');
    return text.indexOf('특가') !== -1 || text.indexOf('골드박스') !== -1;
  }

  function isValidHttpUrl(value) {
    if (typeof value !== 'string' || !value.trim()) return false;
    try {
      var url = new URL(value.trim());
      return url.protocol === 'https:' || url.protocol === 'http:';
    } catch (e) {
      return false;
    }
  }

  function normalizeProduct(raw) {
    if (!raw || typeof raw !== 'object') return null;
    var num = Number(raw.num);
    var title = typeof raw.title === 'string' ? raw.title.trim() : '';
    if (!isFinite(num) || num <= 0 || Math.floor(num) !== num || !title) return null;

    var category = typeof raw.category === 'string' && raw.category.trim()
      ? raw.category.trim()
      : '기타';

    return {
      id: typeof raw.id === 'string' && raw.id.trim() ? raw.id.trim() : 'pick-' + pad2(num),
      num: num,
      title: title,
      category: category,
      summary: typeof raw.summary === 'string' ? raw.summary.trim() : '',
      short_url: isValidHttpUrl(raw.short_url) ? raw.short_url.trim() : '',
      video_url: isValidHttpUrl(raw.video_url) ? raw.video_url.trim() : '',
      date_added: typeof raw.date_added === 'string' ? raw.date_added.trim() : '',
      badge: typeof raw.badge === 'string' ? raw.badge.trim() : '',
      /* 선택 필드: 딥링크 고정 배너·메시지 일치용 */
      price_krw: (typeof raw.price_krw === 'number' && isFinite(raw.price_krw) && raw.price_krw > 0)
        ? raw.price_krw : null,
      review_count: (typeof raw.review_count === 'number' && isFinite(raw.review_count) && raw.review_count >= 0)
        ? raw.review_count : null,
      price_note: typeof raw.price_note === 'string' ? raw.price_note.trim() : '',
      headline: typeof raw.headline === 'string' ? raw.headline.trim() : '',
      price_checked_at: (typeof raw.price_checked_at === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(raw.price_checked_at.trim()))
        ? raw.price_checked_at.trim() : ''
    };
  }

  /* "#01", "01", "1" → 모두 1번 상품으로 정확히 매칭.
     숫자가 아닌 입력은 제목·요약·카테고리·배지·번호 문자열에서 부분 검색. */
  function matchesQuery(product, rawQuery) {
    var q = String(rawQuery === undefined || rawQuery === null ? '' : rawQuery).trim().toLowerCase();
    if (!q) return true;

    var digits = q.charAt(0) === '#' ? q.slice(1) : q;
    if (/^\d+$/.test(digits)) {
      return product.num === Number(digits);
    }

    var haystack = [
      product.id,
      product.title,
      product.summary,
      product.category,
      product.badge,
      '#' + pad2(product.num),
      pad2(product.num)
    ].join(' ').toLowerCase();
    return haystack.indexOf(q) !== -1;
  }

  function getFiltered() {
    var list = state.products.filter(function (p) {
      var categoryOk = state.category === '전체' || p.category === state.category;
      return categoryOk && matchesQuery(p, state.query);
    });
    /* 딥링크로 지목된 상품(#p02)은 목록에서도 맨 앞으로 */
    if (state.pinnedNum !== null) {
      list = list.slice().sort(function (a, b) {
        var pa = a.num === state.pinnedNum ? 0 : 1;
        var pb = b.num === state.pinnedNum ? 0 : 1;
        return pa - pb || sortNewestFirst(a, b);
      });
    }
    return list;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function buildActionButtons(p) {
    var actions = el('div', 'card-actions');

    if (p.short_url) {
      var buy = el('a', 'btn btn-primary');
      buy.href = p.short_url;
      buy.target = '_blank';
      buy.rel = 'sponsored noopener noreferrer';
      buy.setAttribute('aria-label', p.title + ' 쿠팡에서 보기 (광고)');
      buy.appendChild(document.createTextNode('쿠팡에서 보기'));
      buy.appendChild(el('span', 'btn-ad', '광고'));
      actions.appendChild(buy);
    } else {
      var pending = el('span', 'btn btn-disabled', '링크 준비 중');
      pending.setAttribute('aria-disabled', 'true');
      actions.appendChild(pending);
    }

    if (p.video_url) {
      var shorts = el('a', 'btn btn-ghost', '쇼츠 보기');
      shorts.href = p.video_url;
      shorts.target = '_blank';
      shorts.rel = 'noopener noreferrer';
      shorts.setAttribute('aria-label', p.title + ' 쇼츠 보기');
      actions.appendChild(shorts);
    }

    return actions;
  }

  function buildCard(p) {
    var card = el('article', 'card');
    card.setAttribute('data-num', pad2(p.num));
    if (state.pinnedNum !== null && p.num === state.pinnedNum) {
      card.classList.add('is-highlight');
    }

    var cover = el('div', 'card-cover');
    cover.appendChild(el('span', 'card-num', '#' + pad2(p.num)));

    var tags = el('div', 'card-tags');
    tags.appendChild(el('span', 'card-cat', p.category));
    if (p.badge) tags.appendChild(el('span', 'card-badge', p.badge));
    cover.appendChild(tags);

    var body = el('div', 'card-body');
    body.appendChild(el('h2', 'card-title', p.title));
    if (p.summary) body.appendChild(el('p', 'card-summary', p.summary));
    if (p.date_added) body.appendChild(el('p', 'card-meta', '등록 ' + p.date_added));

    body.appendChild(buildActionButtons(p));
    card.appendChild(cover);
    card.appendChild(body);
    return card;
  }

  /* 강조 카드(딥링크 고정 배너 · 번호 검색 정확 일치 카드) */
  function buildPinned(p, mode) {
    var isSearch = mode === 'search';
    var box = el('article', 'pinned-card');
    box.setAttribute('data-num', pad2(p.num));
    box.setAttribute('data-mode', isSearch ? 'search' : 'deeplink');

    var head = el('div', 'pinned-head');
    head.appendChild(el('span', 'pinned-tag', isSearch ? '번호 검색 결과' : '영상에서 본 상품'));
    head.appendChild(el('span', 'pinned-num', '#' + pad2(p.num)));
    box.appendChild(head);

    box.appendChild(el('h2', 'pinned-headline', p.headline || p.title));
    if (p.headline) box.appendChild(el('p', 'pinned-title', p.title));

    /* v0.5 P0-3 — 가격 · 리뷰 · 확인일(price_checked_at)을 바로 보여 준다 */
    var facts = buildPinnedFacts(p);
    if (facts.length) {
      var list = el('ul', 'pinned-facts');
      facts.forEach(function (f) {
        var li = el('li', 'pinned-fact');
        li.appendChild(el('span', 'pinned-fact-label', f.label));
        li.appendChild(el('strong', 'pinned-fact-value', f.value));
        if (f.note) li.appendChild(el('span', 'pinned-fact-note', f.note));
        list.appendChild(li);
      });
      box.appendChild(list);
    }
    if (p.price_note) box.appendChild(el('p', 'pinned-meta', p.price_note));
    if (isDealProduct(p)) {
      box.appendChild(el('p', 'pinned-deal-note', '※ 표시 가격·특가는 확인 시점 기준이며, 특가는 종료될 수 있습니다. 현재 가격은 쿠팡 상품 페이지에서 확인하세요.'));
    }
    if (p.summary) box.appendChild(el('p', 'pinned-summary', p.summary));

    box.appendChild(buildActionButtons(p));

    var unpin = el('button', 'pinned-unpin', isSearch ? '검색어 지우기' : '전체 상품 목록 보기');
    unpin.type = 'button';
    unpin.addEventListener('click', function () {
      if (isSearch) {
        state.query = '';
        if (els.search) els.search.value = '';
        if (els.clear) els.clear.hidden = true;
        render();
        return;
      }
      try {
        if (window.history && window.history.replaceState) {
          window.history.replaceState(null, '', window.location.pathname);
        }
      } catch (e) { /* 주소 정리는 실패해도 무방 */ }
      state.pinnedNum = null;
      render();
    });
    box.appendChild(unpin);

    return box;
  }

  function renderPinned() {
    var host = els.pinned;
    if (!host) return;
    host.replaceChildren();
    if (!state.loaded) {
      host.hidden = true;
      return;
    }
    var highlight = resolveHighlight(state.products, state.pinnedNum, state.query);
    if (!highlight) {
      host.hidden = true;
      return;
    }
    host.appendChild(buildPinned(highlight.product, highlight.mode));
    host.hidden = false;
  }

  function applyDeepLink(scroll) {
    state.pinnedNum = parseDeepLinkNum();
    render();
    if (scroll && state.pinnedNum !== null && els.pinned && !els.pinned.hidden) {
      try {
        els.pinned.scrollIntoView({ block: 'start' });
      } catch (e) {
        els.pinned.scrollIntoView();
      }
    }
  }

  function render() {
    var total = state.products.length;
    var list = getFiltered();
    var isFiltering = state.query.trim() !== '' || state.category !== '전체';

    els.error.hidden = true;
    renderPinned();

    if (!state.loaded) {
      els.grid.hidden = true;
      els.empty.hidden = true;
      els.noresult.hidden = true;
      els.count.textContent = '상품을 불러오는 중…';
      return;
    }

    els.grid.replaceChildren();

    if (total === 0) {
      els.grid.hidden = true;
      els.empty.hidden = false;
      els.noresult.hidden = true;
      els.count.textContent = '아직 등록된 상품이 없습니다';
      return;
    }

    els.empty.hidden = true;

    if (list.length === 0) {
      els.grid.hidden = true;
      els.noresult.hidden = false;
    } else {
      els.noresult.hidden = true;
      var fragment = document.createDocumentFragment();
      list.forEach(function (p) { fragment.appendChild(buildCard(p)); });
      els.grid.appendChild(fragment);
      els.grid.hidden = false;
    }

    els.count.textContent = isFiltering
      ? '검색 결과 ' + list.length + '개 / 전체 ' + total + '개'
      : '전체 ' + total + '개 상품';
  }

  function setCategory(category) {
    if (CATEGORIES.indexOf(category) === -1) return;
    state.category = category;
    var chips = els.chips.querySelectorAll('.chip');
    for (var i = 0; i < chips.length; i++) {
      var chip = chips[i];
      var active = chip.getAttribute('data-category') === category;
      chip.classList.toggle('is-active', active);
      chip.setAttribute('aria-pressed', active ? 'true' : 'false');
    }
  }

  function resetFilters() {
    state.query = '';
    els.search.value = '';
    els.clear.hidden = true;
    setCategory('전체');
    render();
  }

  function loadProducts() {
    els.error.hidden = true;
    els.empty.hidden = true;
    els.noresult.hidden = true;
    els.grid.hidden = true;
    els.count.textContent = '상품을 불러오는 중…';

    return fetch(DATA_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        if (!Array.isArray(data)) {
          throw new Error('products.json 최상위 값은 배열이어야 합니다.');
        }
        state.products = data
          .map(normalizeProduct)
          .filter(Boolean)
          .sort(sortNewestFirst);
        state.loaded = true;
        state.pinnedNum = parseDeepLinkNum();
        render();
        if (state.pinnedNum !== null && els.pinned && !els.pinned.hidden) {
          try { els.pinned.scrollIntoView({ block: 'start' }); } catch (e) { /* noop */ }
        }
      })
      .catch(function (err) {
        console.error('[오늘의 픽] 상품 목록 로드 실패:', err);
        state.loaded = false;
        els.empty.hidden = true;
        els.noresult.hidden = true;
        els.grid.hidden = true;
        els.error.hidden = false;
        els.count.textContent = '상품 목록을 불러오지 못했습니다';
      });
  }

  function bind() {
    if (!isBrowser || !els.search) return;
    els.search.addEventListener('input', function () {
      state.query = els.search.value;
      els.clear.hidden = els.search.value === '';
      render();
    });

    els.clear.addEventListener('click', function () {
      state.query = '';
      els.search.value = '';
      els.clear.hidden = true;
      els.search.focus();
      render();
    });

    els.chips.addEventListener('click', function (event) {
      var chip = event.target.closest('.chip');
      if (!chip) return;
      setCategory(chip.getAttribute('data-category'));
      render();
    });

    els.reset.addEventListener('click', resetFilters);
    els.retry.addEventListener('click', loadProducts);
    window.addEventListener('hashchange', function () { applyDeepLink(false); });
  }

  if (isBrowser) {
    document.addEventListener('DOMContentLoaded', function () {
      initAnalytics();
      bind();
      loadProducts();
    });
  }

  /* Node 단위 테스트용 순수 함수 내보내기 (브라우저에서는 module 이 없어 무시된다) */
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
      CATEGORIES: CATEGORIES,
      ANALYTICS_CONFIG: ANALYTICS_CONFIG,
      initAnalytics: initAnalytics,
      pad2: pad2,
      sortNewestFirst: sortNewestFirst,
      formatNumber: formatNumber,
      parseExactNumQuery: parseExactNumQuery,
      findProductByNum: findProductByNum,
      resolveHighlight: resolveHighlight,
      buildPinnedFacts: buildPinnedFacts,
      isDealProduct: isDealProduct,
      normalizeProduct: normalizeProduct,
      matchesQuery: matchesQuery,
      isValidHttpUrl: isValidHttpUrl
    };
  }
})();
