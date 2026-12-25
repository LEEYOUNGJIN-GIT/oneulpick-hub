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
    reset: document.getElementById('reset-filter-btn')
  };

  var state = {
    products: [],
    query: '',
    category: '전체',
    loaded: false
  };

  function pad2(n) {
    return String(n).padStart(2, '0');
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
      badge: typeof raw.badge === 'string' ? raw.badge.trim() : ''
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
    return state.products.filter(function (p) {
      var categoryOk = state.category === '전체' || p.category === state.category;
      return categoryOk && matchesQuery(p, state.query);
    });
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function buildCard(p) {
    var card = el('article', 'card');
    card.setAttribute('data-num', pad2(p.num));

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

    body.appendChild(actions);
    card.appendChild(cover);
    card.appendChild(body);
    return card;
  }

  function render() {
    var total = state.products.length;
    var list = getFiltered();
    var isFiltering = state.query.trim() !== '' || state.category !== '전체';

    els.error.hidden = true;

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
          .sort(function (a, b) { return a.num - b.num; });
        state.loaded = true;
        render();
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
  }

  document.addEventListener('DOMContentLoaded', function () {
    bind();
    loadProducts();
  });
})();
