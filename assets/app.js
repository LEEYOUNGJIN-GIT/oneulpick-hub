/* 오늘의 픽 — data/products.json 기반 동적 렌더링
   상품을 추가할 때는 data/products.json 만 수정하면 됩니다. */

(function () {
  'use strict';

  var CATEGORIES = ['전체', '생활', '주방', '정리', '시즌'];
  var DATA_URL = 'data/products.json';

  var els = {
    search: document.getElementById('search'),
    clear: document.getElementById('clear-search'),
    chips: document.getElementById('category-chips'),
    count: document.getElementById('result-count'),
    grid: document.getElementById('product-grid'),
    empty: document.getElementById('state-empty'),
    noresult: document.getElementById('state-noresult'),
    error: document.getElementById('state-error'),
    retry: document.getElementById('retry-btn'),
    reset: document.getElementById('reset-filter-btn'),
    pinned: document.getElementById('pinned-pick')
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

  function findProductByNum(num) {
    for (var i = 0; i < state.products.length; i++) {
      if (state.products[i].num === num) return state.products[i];
    }
    return null;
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
      headline: typeof raw.headline === 'string' ? raw.headline.trim() : ''
    };
  }

  /* "#01", "01", "1" → 모두 1번 상품으로 정확히 매칭.
     숫자가 아닌 입력은 제목·요약·카테고리·배지·번호 문자열에서 부분 검색. */
  function matchesQuery(product, rawQuery) {
    var q = rawQuery.trim().toLowerCase();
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

  /* 영상 헤드라인과 같은 메시지의 딥링크 고정 배너 카드 */
  function buildPinned(p) {
    var box = el('article', 'pinned-card');
    box.setAttribute('data-num', pad2(p.num));

    var head = el('div', 'pinned-head');
    head.appendChild(el('span', 'pinned-tag', '영상에서 본 상품'));
    head.appendChild(el('span', 'pinned-num', '#' + pad2(p.num)));
    box.appendChild(head);

    box.appendChild(el('h2', 'pinned-headline', p.headline || p.title));
    if (p.headline) box.appendChild(el('p', 'pinned-title', p.title));

    var meta = [];
    if (p.price_note) meta.push(p.price_note);
    if (typeof p.review_count === 'number') meta.push('리뷰 ' + formatNumber(p.review_count) + '개');
    if (meta.length) box.appendChild(el('p', 'pinned-meta', meta.join(' · ')));
    if (p.summary) box.appendChild(el('p', 'pinned-summary', p.summary));

    box.appendChild(buildActionButtons(p));

    var unpin = el('button', 'pinned-unpin', '전체 상품 목록 보기');
    unpin.type = 'button';
    unpin.addEventListener('click', function () {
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
    if (!state.loaded || state.pinnedNum === null) {
      host.hidden = true;
      return;
    }
    var p = findProductByNum(state.pinnedNum);
    if (!p) {
      host.hidden = true;
      return;
    }
    host.appendChild(buildPinned(p));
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

  document.addEventListener('DOMContentLoaded', function () {
    bind();
    loadProducts();
  });
})();
