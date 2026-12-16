(function () {
  'use strict';

  const VN_OFFSET_MS = 7 * 60 * 60 * 1000;
  const SEVEN_DAYS_MS = 7 * 24 * 60 * 60 * 1000;
  const VN_WEEKDAYS = ['Chủ Nhật', 'Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy'];
  const PAGE_SIZE = 10;

  const FILTERS = [
    { id: 'can-lam', label: 'Cần làm', match: (st) => st === 'chua-duyet' || st === 'da-duyet' },
    { id: 'da-hen', label: 'Đã hẹn', match: (st) => st === 'da-hen' },
    { id: 'da-dang', label: 'Đã đăng', match: (st) => st === 'da-dang' },
    { id: 'bo-qua', label: 'Bỏ qua', match: (st) => st === 'bo-qua' }
  ];

  const state = {
    loading: true,
    loadError: null,
    data: null,
    filter: 'can-lam',
    visibleLimit: PAGE_SIZE,
    inlineUi: null,
    rowErrors: new Map(),
    captionCache: new Map(),
    threeSteps: null,
    dialog: null,
    inFlightLoad: null,
    lastPayloadJson: null
  };

  let panelEl = null;
  let summaryEl = null;
  let rootEl = null;
  let bannerSlotEl = null;
  let buocSlotEl = null;
  let contentSlotEl = null;
  let dialogEl = null;

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function channelLabel(kenh) {
    return kenh === 'tiktok' ? 'TikTok' : 'Facebook';
  }

  function keyOf(slug, kenh) {
    return `${slug}|${kenh}`;
  }

  function collapseText(value) {
    return String(value ?? '').trim().replace(/\s+/g, ' ');
  }

  function toVnParts(isoOrMs) {
    if (isoOrMs == null || isoOrMs === '') return null;
    const ms = typeof isoOrMs === 'number' ? isoOrMs : Date.parse(isoOrMs);
    if (!Number.isFinite(ms)) return null;
    const d = new Date(ms + VN_OFFSET_MS);
    const year = d.getUTCFullYear();
    const month = d.getUTCMonth() + 1;
    const day = d.getUTCDate();
    const hour = d.getUTCHours();
    const minute = d.getUTCMinutes();
    const weekday = d.getUTCDay();
    return {
      ms,
      year,
      month,
      day,
      hour,
      minute,
      weekday,
      dateKey: `${year}-${pad2(month)}-${pad2(day)}`,
      dateInput: `${year}-${pad2(month)}-${pad2(day)}`,
      timeInput: `${pad2(hour)}:${pad2(minute)}`,
      hm: `${pad2(hour)}:${pad2(minute)}`,
      dm: `${pad2(day)}/${pad2(month)}`
    };
  }

  function formatShortVn(iso) {
    const p = toVnParts(iso);
    return p ? `${p.hm} ${p.dm}` : '';
  }

  function isSafeHttpsUrl(value) {
    if (typeof value !== 'string' || !value) return false;
    try {
      return new URL(value).protocol === 'https:';
    } catch {
      return false;
    }
  }

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === 'className') {
          node.className = v;
        } else if (k === 'dataset' && typeof v === 'object') {
          for (const [dk, dv] of Object.entries(v)) {
            if (dv !== undefined && dv !== null) node.dataset[dk] = String(dv);
          }
        } else if (k.startsWith('on') && typeof v === 'function') {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (k === 'checked' || k === 'disabled' || k === 'selected' || k === 'readOnly' || k === 'required' || k === 'hidden' || k === 'controls' || k === 'playsInline') {
          node[k] = Boolean(v);
        } else if (k === 'value') {
          node.value = String(v);
        } else if (k === 'htmlFor') {
          node.htmlFor = String(v);
        } else if (k === 'maxLength') {
          node.maxLength = Number(v);
        } else if (v === true) {
          node.setAttribute(k, '');
        } else {
          node.setAttribute(k, String(v));
        }
      }
    }
    for (const child of children.flat()) {
      if (child === undefined || child === null || child === false) continue;
      if (child instanceof Node) node.appendChild(child);
      else node.appendChild(document.createTextNode(String(child)));
    }
    return node;
  }

  async function apiJson(url, options) {
    const response = await fetch(url, {
      cache: 'no-store',
      ...options,
      headers: {
        ...(options?.body ? { 'Content-Type': 'application/json' } : {}),
        ...(options?.headers || {})
      }
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    return { ok: response.ok, status: response.status, payload };
  }

  async function fetchCaptionText(slug, kenh) {
    const name = kenh === 'tiktok' ? 'caption-tiktok.txt' : 'caption-facebook.txt';
    const response = await fetch(`/api/tu-dong/tep?slug=${encodeURIComponent(slug)}&ten=${encodeURIComponent(name)}`, {
      cache: 'no-store'
    });
    if (!response.ok) {
      throw new Error(`Chưa có chữ đăng bài cho ${channelLabel(kenh)}.`);
    }
    const text = await response.text();
    state.captionCache.set(keyOf(slug, kenh), text);
    return text;
  }

  function prefetchApprovedCaptions(data) {
    if (!data || !Array.isArray(data.bai)) return;
    for (const clip of data.bai) {
      for (const kenh of ['tiktok', 'facebook']) {
        const k = clip.kenh?.[kenh];
        if (!k || k.trang_thai !== 'da-duyet') continue;
        const cacheKey = keyOf(clip.slug, kenh);
        if (state.captionCache.has(cacheKey)) continue;
        fetchCaptionText(clip.slug, kenh).catch(() => {});
      }
    }
  }

  function findClip(slug) {
    return state.data?.bai?.find((item) => item.slug === slug) || null;
  }

  function clipMatchesFilter(clip, filterObj) {
    const tt = clip.kenh?.tiktok?.trang_thai;
    const fb = clip.kenh?.facebook?.trang_thai;
    return filterObj.match(tt) || filterObj.match(fb);
  }

  function renderSummary() {
    if (!summaryEl) return;
    if (state.loading && !state.data) {
      summaryEl.textContent = '🗓️ Lịch đăng — đang tải...';
      return;
    }
    if (state.loadError && !state.data) {
      summaryEl.textContent = '🗓️ Lịch đăng — chưa kết nối máy chủ';
      return;
    }
    const data = state.data;
    const bai = Array.isArray(data?.bai) ? data.bai : [];
    const lich = Array.isArray(data?.lich) ? data.lich : [];
    if (!bai.length && !lich.length) {
      summaryEl.textContent = data?.loi ? '🗓️ Lịch đăng — sổ bị lỗi' : '🗓️ Lịch đăng — chưa có video';
      return;
    }
    const nowParts = toVnParts(Date.now());
    const todayKey = nowParts ? nowParts.dateKey : '';
    const quaGio = lich.filter((item) => item.qua_gio).length;
    const homNay = lich.filter((item) => {
      if (item.qua_gio || item.trang_thai === 'da-dang') return false;
      const p = toVnParts(item.gio_dang);
      return Boolean(p && p.dateKey === todayKey);
    }).length;
    let choDuyet = 0;
    for (const clip of bai) {
      if (clip.kenh?.tiktok?.trang_thai === 'chua-duyet') choDuyet += 1;
      if (clip.kenh?.facebook?.trang_thai === 'chua-duyet') choDuyet += 1;
    }
    const parts = [];
    if (quaGio > 0) parts.push(`${quaGio} quá giờ`);
    if (homNay > 0) parts.push(`${homNay} hôm nay`);
    if (choDuyet > 0) parts.push(`${choDuyet} chờ duyệt`);
    summaryEl.textContent = parts.length
      ? `🗓️ Lịch đăng — ${parts.join(' · ')}`
      : '🗓️ Lịch đăng — chưa có việc gấp';
  }

  function renderBanners() {
    if (!bannerSlotEl) return;
    bannerSlotEl.textContent = '';

    if (state.loading && !state.data) {
      bannerSlotEl.appendChild(el('div', { className: 'lich-dang-empty', role: 'status' }, 'Đang tải lịch đăng...'));
      return;
    }

    if (state.loadError) {
      bannerSlotEl.appendChild(
        el(
          'div',
          { className: 'lich-dang-banner lich-dang-banner--loi', role: 'alert' },
          el('span', null, state.loadError),
          el('button', { type: 'button', className: 'lich-dang-btn', onClick: () => void loadData({ forceRender: true }) }, 'Thử lại')
        )
      );
    }

    if (state.data?.loi) {
      bannerSlotEl.appendChild(
        el(
          'div',
          { className: 'lich-dang-banner lich-dang-banner--loi', role: 'alert', 'data-testid': 'lich-dang-loi-so' },
          el('span', null, `⚠️ ${state.data.loi}`)
        )
      );
    }
  }

  function scheduleStatusText(item) {
    if (item.trang_thai === 'da-hen') {
      const isOld = Array.isArray(item.canh_bao) && item.canh_bao.some((w) => /bản cũ/i.test(w));
      return isOld ? 'Bản đã hẹn là bản cũ' : 'Đã hẹn giờ';
    }
    if (item.trang_thai === 'da-duyet') return 'Đã duyệt · chưa đăng';
    if (item.trang_thai === 'da-dang') return 'Đã đăng';
    return 'Chưa duyệt';
  }

  function scrollToClip(slug, status) {
    const clip = findClip(slug);
    if (!clip) return;
    const currentFilterObj = FILTERS.find((f) => f.id === state.filter) || FILTERS[0];
    let changed = false;
    if (!clipMatchesFilter(clip, currentFilterObj)) {
      const targetFilter = FILTERS.find((f) => f.match(status)) || FILTERS.find((f) => clipMatchesFilter(clip, f));
      if (targetFilter) {
        state.filter = targetFilter.id;
        changed = true;
      }
    }
    const activeFilterObj = FILTERS.find((f) => f.id === state.filter) || FILTERS[0];
    const filtered = (state.data?.bai || []).filter((c) => clipMatchesFilter(c, activeFilterObj));
    const idx = filtered.findIndex((c) => c.slug === slug);
    if (idx >= state.visibleLimit) {
      state.visibleLimit = idx + 1;
      changed = true;
    }
    if (changed) renderContent();

    const target = contentSlotEl?.querySelector(`[data-testid="lich-dang-clip-${CSS.escape(slug)}"]`);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      target.classList.add('lich-dang-clip--highlight');
      setTimeout(() => target.classList.remove('lich-dang-clip--highlight'), 1800);
    }
  }

  async function postStatus(slug, kenh, payload, { clearBuoc = false } = {}) {
    state.rowErrors.delete(keyOf(slug, kenh));
    const res = await apiJson('/api/lich-dang/trang-thai', {
      method: 'POST',
      body: JSON.stringify({ slug, kenh, ...payload })
    });
    if (!res.ok || !res.payload?.ok) {
      const msg = res.payload?.output || 'Không cập nhật được trạng thái.';
      state.rowErrors.set(keyOf(slug, kenh), msg);
      renderContent();
      return { ok: false, output: msg };
    }
    if (clearBuoc && state.threeSteps && state.threeSteps.slug === slug && state.threeSteps.kenh === kenh) {
      state.threeSteps = null;
      renderThreeSteps();
    }
    state.inlineUi = null;
    await loadData({ forceRender: true });
    return { ok: true, payload: res.payload };
  }

  async function postGio(slug, kenh, gioDang) {
    state.rowErrors.delete(keyOf(slug, kenh));
    const res = await apiJson('/api/lich-dang/gio', {
      method: 'POST',
      body: JSON.stringify({ slug, kenh, gio_dang: gioDang })
    });
    if (!res.ok || !res.payload?.ok) {
      return { ok: false, output: res.payload?.output || 'Không lưu được giờ đăng.' };
    }
    state.inlineUi = null;
    await loadData({ forceRender: true });
    return { ok: true, payload: res.payload };
  }

  function renderScheduleSection() {
    const nowMs = Date.now();
    const todayParts = toVnParts(nowMs);
    const tomorrowParts = toVnParts(nowMs + 24 * 60 * 60 * 1000);
    const todayKey = todayParts ? todayParts.dateKey : '';
    const tomorrowKey = tomorrowParts ? tomorrowParts.dateKey : '';

    const rawItems = Array.isArray(state.data?.lich) ? state.data.lich : [];
    const items = rawItems.filter((item) => {
      if (item.trang_thai === 'da-dang') {
        const ms = Date.parse(item.gio_dang);
        if (Number.isFinite(ms) && nowMs - ms > SEVEN_DAYS_MS) return false;
      }
      return true;
    });

    const section = el('section', { className: 'lich-dang-lich', 'data-testid': 'lich-dang-lich', 'aria-label': 'Lịch đăng theo ngày' });
    if (!items.length) return section;

    section.appendChild(el('h3', { className: 'lich-dang-muc-tieu-de' }, 'Lịch theo ngày (giờ Việt Nam)'));

    const overdue = items.filter((item) => item.qua_gio);
    const rest = items.filter((item) => !item.qua_gio);

    const groups = [];
    if (overdue.length) {
      groups.push({ key: 'qua-gio', title: 'Quá giờ', overdue: true, items: overdue });
    }

    const byDate = new Map();
    for (const item of rest) {
      const p = toVnParts(item.gio_dang);
      if (!p) continue;
      if (!byDate.has(p.dateKey)) {
        let label = `${VN_WEEKDAYS[p.weekday]} ${p.dm}`;
        if (p.dateKey === todayKey) label = 'Hôm nay';
        else if (p.dateKey === tomorrowKey) label = 'Ngày mai';
        byDate.set(p.dateKey, { key: p.dateKey, title: label, overdue: false, isPast: p.dateKey < todayKey, items: [] });
      }
      byDate.get(p.dateKey).items.push(item);
    }

    const upcomingGroups = [...byDate.values()].filter((g) => !g.isPast).sort((a, b) => a.key.localeCompare(b.key));
    const pastGroups = [...byDate.values()].filter((g) => g.isPast).sort((a, b) => b.key.localeCompare(a.key));
    groups.push(...upcomingGroups, ...pastGroups);

    for (const group of groups) {
      const groupEl = el(
        'div',
        { className: `lich-dang-nhom${group.overdue ? ' lich-dang-nhom--qua-gio' : ''}` },
        el('div', { className: 'lich-dang-nhom-tieu-de' }, group.overdue ? `⚠️ ${group.title}` : group.title)
      );

      for (const item of group.items) {
        const p = toVnParts(item.gio_dang);
        const timeStr = p ? (group.overdue ? `${p.hm} ${p.dm}` : p.hm) : '';
        const warnings = [];
        if (item.trung_gio) warnings.push('Cách bài khác dưới 1 tiếng');
        if (Array.isArray(item.canh_bao)) {
          for (const w of item.canh_bao) {
            if (w && !warnings.includes(w)) warnings.push(w);
          }
        }

        const info = el(
          'div',
          { className: 'lich-dang-lich-thong-tin' },
          el('span', { className: 'lich-dang-gio-nhan' }, timeStr),
          el('span', { className: `lich-dang-kenh-pill lich-dang-kenh-pill--${item.kenh}` }, channelLabel(item.kenh)),
          el('strong', null, item.ten || item.slug),
          el('span', { className: 'lich-dang-trang-thai' }, scheduleStatusText(item)),
          item.mat_goi ? el('span', { className: 'lich-dang-canh-bao-do' }, 'Không còn gói trên máy') : null,
          ...warnings.map((w) => el('span', { className: /bản cũ/i.test(w) ? 'lich-dang-canh-bao-do' : 'lich-dang-canh-bao-nho' }, w))
        );

        const rowAttrs = {
          className: `lich-dang-lich-dong${item.mat_goi ? '' : ' lich-dang-lich-dong--chon'}`
        };
        if (!item.mat_goi) {
          rowAttrs.tabindex = '0';
          rowAttrs.role = 'button';
          rowAttrs.onClick = () => scrollToClip(item.slug, item.trang_thai);
          rowAttrs.onKeydown = (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
              event.preventDefault();
              scrollToClip(item.slug, item.trang_thai);
            }
          };
        }

        let actionNode = null;
        if (item.mat_goi && item.trang_thai !== 'da-dang') {
          actionNode = el(
            'button',
            {
              type: 'button',
              className: 'lich-dang-btn lich-dang-btn--primary',
              onClick: async (event) => {
                event.stopPropagation();
                const btn = event.currentTarget;
                btn.disabled = true;
                await postStatus(item.slug, item.kenh, { trang_thai: 'da-dang' });
              }
            },
            'Đã đăng rồi'
          );
        }

        const matGoiErr = item.mat_goi ? state.rowErrors.get(keyOf(item.slug, item.kenh)) : null;
        groupEl.appendChild(
          el(
            'div',
            rowAttrs,
            info,
            actionNode,
            matGoiErr ? el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi', role: 'alert', style: 'flex: 1 1 100%;' }, matGoiErr) : null
          )
        );
      }

      section.appendChild(groupEl);
    }

    return section;
  }

  async function startPublishFlow(clip, kenh, tep) {
    const slug = clip.slug;
    const k = clip.kenh[kenh];
    const cacheKey = keyOf(slug, kenh);
    state.rowErrors.delete(cacheKey);

    // (1) Chép chữ vào bộ nhớ tạm (đã tải sẵn)
    let copyFailed = false;
    let copiedEarly = false;
    const cachedCaption = state.captionCache.get(cacheKey);
    if (typeof cachedCaption === 'string' && cachedCaption.length > 0) {
      try {
        if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
          throw new Error('no-clipboard');
        }
        await navigator.clipboard.writeText(cachedCaption);
        copiedEarly = true;
      } catch {
        copyFailed = true;
      }
    }

    // (2) POST /api/lich-dang/mo
    const res = await apiJson('/api/lich-dang/mo', {
      method: 'POST',
      body: JSON.stringify({ slug, kenh, tep })
    });
    if (!res.ok || !res.payload?.ok) {
      const msg = res.payload?.output || 'Không mở được thư mục đăng bài.';
      state.rowErrors.set(cacheKey, msg);
      renderContent();
      return;
    }

    const payload = res.payload;
    const caption = typeof payload.caption === 'string' ? payload.caption : (cachedCaption || '');
    if (caption) state.captionCache.set(cacheKey, caption);

    if (!copiedEarly && !copyFailed && caption) {
      try {
        if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
          throw new Error('no-clipboard');
        }
        await navigator.clipboard.writeText(caption);
      } catch {
        copyFailed = true;
      }
    }

    // (3) Đạt thì window.open(url, '_blank', 'noopener')
    if (isSafeHttpsUrl(payload.url)) {
      window.open(payload.url, '_blank', 'noopener');
    }

    const gioDang = payload.gio_dang || k.gio_dang || null;
    const gioParts = toVnParts(gioDang);
    const defaultTime = gioParts ? gioParts.timeInput : (state.data?.gio_gan_nhat?.[kenh] || '');

    state.inlineUi = null;
    state.threeSteps = {
      slug,
      kenh,
      ten: clip.ten || slug,
      tep: payload.tep || tep,
      url: payload.url,
      caption,
      co_anh_bia: Boolean(clip.co_anh_bia),
      gio_dang: gioDang,
      dateVal: gioParts ? gioParts.dateInput : '',
      timeVal: defaultTime,
      linkVal: '',
      copyFailed,
      copyFeedback: '',
      showFallback: copyFailed,
      error: '',
      busy: false
    };

    renderContent();
    renderThreeSteps();
    buocSlotEl?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function renderThreeSteps() {
    if (!buocSlotEl) return;
    buocSlotEl.textContent = '';
    const step = state.threeSteps;
    if (!step) return;

    const tenKenh = channelLabel(step.kenh);
    const videoFile = step.tep === '4x5' ? 'video-4x5.mp4' : 'video-9x16.mp4';
    const coverFile = step.tep === '4x5' ? 'anh-bia-4x5.png' : 'anh-bia.png';
    const gioText = step.gio_dang ? formatShortVn(step.gio_dang) : '';

    const step1Text = `Kéo tệp ${videoFile} (đang chọn sẵn trong thư mục vừa mở) vào trang ${tenKenh}. Ảnh bìa là ${coverFile} cùng thư mục.`;
    const step2Text = step.copyFailed
      ? 'Dán chữ đăng bài bằng Ctrl+V (trình duyệt không cho chép tự động — hãy bôi đen và chép ở ô bên dưới).'
      : 'Dán chữ đăng bài bằng Ctrl+V (đã chép sẵn).';
    const step3Text = gioText
      ? `Chọn giờ rồi bấm đăng trên ${tenKenh}. Giờ dự kiến: ${gioText}.`
      : `Chọn giờ rồi bấm đăng trên ${tenKenh}.`;

    const copyBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        onClick: async () => {
          try {
            if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
              throw new Error('no-clipboard');
            }
            await navigator.clipboard.writeText(step.caption || '');
            step.copyFailed = false;
            step.copyFeedback = 'Đã chép lại chữ vào bộ nhớ tạm.';
          } catch {
            step.copyFailed = true;
            step.showFallback = true;
            step.copyFeedback = 'Trình duyệt không cho chép tự động — hãy bôi đen ô chữ bên dưới rồi bấm Ctrl+C.';
          }
          renderThreeSteps();
        }
      },
      'Chép lại chữ'
    );

    const dateId = 'ld-buoc-ngay';
    const timeId = 'ld-buoc-gio';
    const linkId = 'ld-buoc-link';

    const dateInput = el('input', {
      id: dateId,
      type: 'date',
      value: step.dateVal,
      onInput: (e) => {
        step.dateVal = e.target.value;
      }
    });
    const timeInput = el('input', {
      id: timeId,
      type: 'time',
      value: step.timeVal,
      onInput: (e) => {
        step.timeVal = e.target.value;
      }
    });
    const linkInput = el('input', {
      id: linkId,
      type: 'url',
      value: step.linkVal,
      placeholder: 'Dán link bài đã đăng (không bắt buộc)',
      onInput: (e) => {
        step.linkVal = e.target.value;
      }
    });

    const btnDaHen = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        disabled: step.busy,
        onClick: async () => {
          const d = step.dateVal.trim();
          const t = step.timeVal.trim();
          if (!d || !t) {
            step.error = 'Hãy chọn đủ ngày và giờ đã hẹn trước khi xác nhận.';
            renderThreeSteps();
            return;
          }
          step.error = '';
          step.busy = true;
          renderThreeSteps();
          const result = await postStatus(step.slug, step.kenh, {
            trang_thai: 'da-hen',
            gio_dang: `${d}T${t}`
          }, { clearBuoc: true });
          if (!result.ok) {
            step.busy = false;
            step.error = result.output;
            renderThreeSteps();
          }
        }
      },
      `Đã hẹn giờ trên ${tenKenh}`
    );

    const btnDaDang = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--xanh',
        disabled: step.busy,
        onClick: async () => {
          step.error = '';
          step.busy = true;
          renderThreeSteps();
          const link = step.linkVal.trim();
          const body = { trang_thai: 'da-dang' };
          if (link) body.link = link;
          const result = await postStatus(step.slug, step.kenh, body, { clearBuoc: true });
          if (!result.ok) {
            step.busy = false;
            step.error = result.output;
            renderThreeSteps();
          }
        }
      },
      'Đã đăng rồi'
    );

    const linksRow = el('div', { className: 'lich-dang-buoc-links' });
    if (isSafeHttpsUrl(step.url)) {
      linksRow.appendChild(
        el('a', { href: step.url, target: '_blank', rel: 'noopener noreferrer' }, `Mở lại trang ${tenKenh}`)
      );
    }
    if (step.kenh === 'facebook' && isSafeHttpsUrl(state.data?.trang?.facebook_lich)) {
      linksRow.appendChild(
        el('a', { href: state.data.trang.facebook_lich, target: '_blank', rel: 'noopener noreferrer' }, 'Mở lịch Facebook')
      );
    }

    const panel = el(
      'section',
      { className: 'lich-dang-buoc', 'data-testid': 'lich-dang-buoc', 'aria-label': `Hướng dẫn 3 bước đăng lên ${tenKenh}` },
      el(
        'div',
        { className: 'lich-dang-buoc-dau' },
        el('strong', { className: 'lich-dang-buoc-tieu-de' }, `3 bước đăng lên ${tenKenh} — ${step.ten}`),
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: () => {
              state.threeSteps = null;
              renderThreeSteps();
            }
          },
          'Đóng'
        )
      ),
      el(
        'ol',
        { className: 'lich-dang-buoc-list' },
        el('li', null, step1Text),
        el(
          'li',
          null,
          step2Text,
          el(
            'div',
            { className: 'lich-dang-buoc-chep' },
            el('div', { className: 'lich-dang-hanh-dong' }, copyBtn, step.copyFeedback ? el('span', { className: 'lich-dang-ghi-chu' }, step.copyFeedback) : null),
            step.showFallback
              ? el('textarea', {
                  className: 'lich-dang-caption-fallback',
                  readOnly: true,
                  'aria-label': 'Chữ đăng bài để bôi đen sao chép',
                  value: step.caption || ''
                })
              : null
          )
        ),
        el('li', null, step3Text)
      ),
      step.error ? el('div', { className: 'lich-dang-banner lich-dang-banner--loi', role: 'alert' }, step.error) : null,
      el(
        'div',
        { className: 'lich-dang-buoc-cuoi' },
        el(
          'div',
          { className: 'lich-dang-buoc-nhom-lenh' },
          el('div', { className: 'lich-dang-truong' }, el('label', { htmlFor: dateId }, 'Ngày đã hẹn'), dateInput),
          el('div', { className: 'lich-dang-truong' }, el('label', { htmlFor: timeId }, 'Giờ đã hẹn'), timeInput),
          btnDaHen
        ),
        el(
          'div',
          { className: 'lich-dang-buoc-nhom-lenh' },
          el('div', { className: 'lich-dang-truong', style: 'flex: 1 1 220px;' }, el('label', { htmlFor: linkId }, 'Link bài đã đăng (không bắt buộc)'), linkInput),
          btnDaDang
        ),
        linksRow
      )
    );

    buocSlotEl.appendChild(panel);
  }

  function renderInlineForm(clip, kenh, k) {
    const ui = state.inlineUi;
    if (!ui || ui.slug !== clip.slug || ui.kenh !== kenh) return null;

    if (ui.type === 'ti-le') {
      const radioName = `ld-ratio-${clip.slug}`;
      return el(
        'div',
        { className: 'lich-dang-inline-form', 'data-testid': `lich-dang-chon-ti-le-${clip.slug}` },
        el(
          'div',
          { className: 'lich-dang-truong' },
          el('span', null, 'Chọn tỉ lệ video đăng lên Facebook:'),
          el(
            'div',
            { className: 'lich-dang-radio-group' },
            el(
              'label',
              null,
              el('input', {
                type: 'radio',
                name: radioName,
                value: '9x16',
                checked: ui.tep === '9x16',
                onChange: () => {
                  ui.tep = '9x16';
                }
              }),
              '9:16 (mặc định)'
            ),
            el(
              'label',
              null,
              el('input', {
                type: 'radio',
                name: radioName,
                value: '4x5',
                checked: ui.tep === '4x5',
                onChange: () => {
                  ui.tep = '4x5';
                }
              }),
              '4:5'
            )
          )
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: () => void startPublishFlow(clip, kenh, ui.tep || '9x16')
          },
          'Mở trang & thư mục'
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: () => {
              state.inlineUi = null;
              renderContent();
            }
          },
          'Đóng'
        )
      );
    }

    if (ui.type === 'gio') {
      const dateId = `ld-gio-ngay-${clip.slug}-${kenh}`;
      const timeId = `ld-gio-gio-${clip.slug}-${kenh}`;
      const canClear = k.trang_thai !== 'da-hen' && Boolean(k.gio_dang);

      return el(
        'div',
        { className: 'lich-dang-inline-form' },
        el(
          'div',
          { className: 'lich-dang-truong' },
          el('label', { htmlFor: dateId }, 'Ngày'),
          el('input', {
            id: dateId,
            type: 'date',
            value: ui.dateVal || '',
            onInput: (e) => {
              ui.dateVal = e.target.value;
            }
          })
        ),
        el(
          'div',
          { className: 'lich-dang-truong' },
          el('label', { htmlFor: timeId }, 'Giờ'),
          el('input', {
            id: timeId,
            type: 'time',
            value: ui.timeVal || '',
            onInput: (e) => {
              ui.timeVal = e.target.value;
            }
          })
        ),
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: async (event) => {
              const d = (ui.dateVal || '').trim();
              const t = (ui.timeVal || '').trim();
              if (!d || !t) {
                ui.error = 'Hãy chọn đủ ngày và giờ.';
                renderContent();
                return;
              }
              event.currentTarget.disabled = true;
              const res = await postGio(clip.slug, kenh, `${d}T${t}`);
              if (!res.ok) {
                ui.error = res.output;
                renderContent();
              }
            }
          },
          'Lưu giờ'
        ),
        canClear
          ? el(
              'button',
              {
                type: 'button',
                className: 'lich-dang-btn lich-dang-btn--phu',
                onClick: async (event) => {
                  event.currentTarget.disabled = true;
                  const res = await postGio(clip.slug, kenh, null);
                  if (!res.ok) {
                    ui.error = res.output;
                    renderContent();
                  }
                }
              },
              'Xóa giờ'
            )
          : null,
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: () => {
              state.inlineUi = null;
              renderContent();
            }
          },
          'Đóng'
        ),
        ui.error ? el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi', role: 'alert', style: 'flex: 1 1 100%;' }, ui.error) : null
      );
    }

    return null;
  }

  function openInlineGio(clip, kenh, k) {
    const p = toVnParts(k.gio_dang);
    state.inlineUi = {
      type: 'gio',
      slug: clip.slug,
      kenh,
      dateVal: p ? p.dateInput : '',
      timeVal: p ? p.timeInput : (state.data?.gio_gan_nhat?.[kenh] || ''),
      error: ''
    };
    renderContent();
  }

  function renderChannelRow(clip, kenh) {
    const k = clip.kenh?.[kenh];
    if (!k) return null;
    const tenKenh = channelLabel(kenh);
    const st = k.trang_thai;
    const isOldScheduled = st === 'da-hen' && Boolean(k.ly_do);

    let statusBadgeText = 'Chưa duyệt';
    let statusClass = 'lich-dang-trang-thai--chua-duyet';
    if (st === 'chua-duyet') {
      statusBadgeText = '○ Chưa duyệt';
      statusClass = 'lich-dang-trang-thai--chua-duyet';
    } else if (st === 'da-duyet') {
      statusBadgeText = '✓ Đã duyệt · chưa đăng';
      statusClass = 'lich-dang-trang-thai--da-duyet';
    } else if (isOldScheduled) {
      statusBadgeText = '⚠️ Bản đã hẹn là bản cũ';
      statusClass = 'lich-dang-trang-thai--da-hen-cu';
    } else if (st === 'da-hen') {
      statusBadgeText = '⏰ Đã hẹn giờ';
      statusClass = 'lich-dang-trang-thai--da-hen';
    } else if (st === 'da-dang') {
      statusBadgeText = '✔ Đã đăng';
      statusClass = 'lich-dang-trang-thai--da-dang';
    } else if (st === 'bo-qua') {
      statusBadgeText = '— Bỏ qua';
      statusClass = 'lich-dang-trang-thai--bo-qua';
    }

    const actions = el('div', { className: 'lich-dang-hanh-dong' });

    if (st === 'chua-duyet') {
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: (event) => void openReviewDialog(clip.slug, kenh, event.currentTarget)
          },
          'Xem và duyệt'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'bo-qua' });
            }
          },
          'Bỏ qua'
        )
      );
    } else if (st === 'da-duyet') {
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: () => {
              if (kenh === 'facebook' && clip.co_4x5) {
                state.inlineUi = { type: 'ti-le', slug: clip.slug, kenh, tep: '9x16' };
                renderContent();
              } else {
                void startPublishFlow(clip, kenh, '9x16');
              }
            }
          },
          `Đăng lên ${tenKenh}`
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: () => openInlineGio(clip, kenh, k)
          },
          'Đặt giờ dự kiến'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'chua-duyet' }, { clearBuoc: true });
            }
          },
          'Bỏ duyệt'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'bo-qua' }, { clearBuoc: true });
            }
          },
          'Bỏ qua'
        )
      );
    } else if (isOldScheduled) {
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: (event) => void openReviewDialog(clip.slug, kenh, event.currentTarget)
          },
          'Duyệt lại bản mới'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'da-dang' });
            }
          },
          'Đã đăng rồi'
        )
      );
    } else if (st === 'da-hen') {
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'da-dang' });
            }
          },
          'Đã đăng rồi'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: () => openInlineGio(clip, kenh, k)
          },
          'Sửa giờ'
        )
      );
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'da-duyet' });
            }
          },
          'Chưa hẹn (quay lại)'
        )
      );
    } else if (st === 'da-dang') {
      if (isSafeHttpsUrl(k.link)) {
        actions.appendChild(
          el(
            'a',
            {
              className: 'lich-dang-btn lich-dang-btn--xanh',
              href: k.link,
              target: '_blank',
              rel: 'noopener noreferrer'
            },
            'Mở bài đã đăng'
          )
        );
      }
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--phu',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'da-duyet' });
            }
          },
          'Bấm nhầm, quay lại'
        )
      );
    } else if (st === 'bo-qua') {
      actions.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn lich-dang-btn--primary',
            onClick: async (event) => {
              event.currentTarget.disabled = true;
              await postStatus(clip.slug, kenh, { trang_thai: 'chua-duyet' });
            }
          },
          'Đưa trở lại'
        )
      );
    }

    const notes = [];
    if (st === 'chua-duyet' && k.ly_do) {
      notes.push(el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi' }, k.ly_do));
    }
    if (st === 'da-duyet' && k.gio_dang) {
      notes.push(
        el(
          'p',
          { className: 'lich-dang-ghi-chu' },
          `Dự kiến ${formatShortVn(k.gio_dang)} — `,
          el('strong', null, `chưa đặt trên ${tenKenh}`)
        )
      );
    }
    if (st === 'da-hen' && k.gio_dang) {
      notes.push(el('p', { className: 'lich-dang-ghi-chu' }, `Giờ đã hẹn: ${formatShortVn(k.gio_dang)}`));
    }
    if (isOldScheduled) {
      notes.push(el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi' }, k.ly_do));
      notes.push(
        el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--nhac' }, `Nhớ xóa lịch cũ trên ${tenKenh} trước khi hẹn bản mới.`)
      );
    }
    if (st === 'chua-duyet' && Array.isArray(k.chan) && k.chan.length) {
      notes.push(
        el(
          'p',
          { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi' },
          `Cụm quảng cáo bị chặn: ${k.chan.map((w) => `“${w}”`).join(', ')}`
        )
      );
    }

    const rowErr = state.rowErrors.get(keyOf(clip.slug, kenh));
    if (rowErr) {
      notes.push(el('p', { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--loi', role: 'alert' }, rowErr));
    }

    return el(
      'div',
      { className: 'lich-dang-kenh-dong', 'data-testid': `lich-dang-kenh-${clip.slug}-${kenh}` },
      el(
        'div',
        { className: 'lich-dang-kenh-hang' },
        el(
          'div',
          { className: 'lich-dang-kenh-trai' },
          el('span', { className: `lich-dang-kenh-pill lich-dang-kenh-pill--${kenh}` }, tenKenh),
          el('span', { className: `lich-dang-trang-thai ${statusClass}` }, statusBadgeText)
        ),
        actions
      ),
      ...notes,
      renderInlineForm(clip, kenh, k)
    );
  }

  function renderClipCard(clip) {
    const thumb = clip.co_anh_bia
      ? el('img', {
          className: 'lich-dang-bia',
          src: `/api/tu-dong/tep?slug=${encodeURIComponent(clip.slug)}&ten=anh-bia.png`,
          alt: `Ảnh bìa ${clip.ten || clip.slug}`,
          loading: 'lazy'
        })
      : el('div', { className: 'lich-dang-bia lich-dang-bia--trong', 'aria-hidden': 'true' }, 'Chưa có bìa');

    const metaParts = [];
    if (clip.co_4x5) metaParts.push('9:16 · 4:5');
    if (clip.chu_may_cat) metaParts.push('Chữ máy cắt');

    return el(
      'article',
      { className: 'lich-dang-clip', 'data-testid': `lich-dang-clip-${clip.slug}` },
      thumb,
      el(
        'div',
        { className: 'lich-dang-clip-noi-dung' },
        el(
          'div',
          { className: 'lich-dang-clip-dau' },
          el('strong', { className: 'lich-dang-clip-ten' }, clip.ten || clip.slug),
          metaParts.length ? el('span', { className: 'lich-dang-clip-phu' }, metaParts.join(' · ')) : null
        ),
        renderChannelRow(clip, 'tiktok'),
        renderChannelRow(clip, 'facebook')
      )
    );
  }

  function renderContent() {
    if (!contentSlotEl) return;
    contentSlotEl.textContent = '';
    if (!state.data) return;

    const bai = Array.isArray(state.data.bai) ? state.data.bai : [];
    const lich = Array.isArray(state.data.lich) ? state.data.lich : [];

    if (!bai.length && !lich.length) {
      contentSlotEl.appendChild(
        el(
          'p',
          { className: 'lich-dang-empty', 'data-testid': 'lich-dang-trong' },
          'Chưa có video nào có gói đăng. Thả video vào thư mục tự động trước.'
        )
      );
      return;
    }

    contentSlotEl.appendChild(renderScheduleSection());

    if (!bai.length) return;

    const filterBar = el('div', { className: 'lich-dang-bo-loc', role: 'group', 'aria-label': 'Lọc theo trạng thái' });
    for (const f of FILTERS) {
      const count = bai.filter((clip) => clipMatchesFilter(clip, f)).length;
      filterBar.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-loc-btn',
            'data-testid': `lich-dang-loc-${f.id}`,
            'aria-pressed': String(state.filter === f.id),
            onClick: () => {
              state.filter = f.id;
              state.visibleLimit = PAGE_SIZE;
              renderContent();
            }
          },
          `${f.label} (${count})`
        )
      );
    }
    contentSlotEl.appendChild(filterBar);

    const activeFilter = FILTERS.find((f) => f.id === state.filter) || FILTERS[0];
    const filtered = bai.filter((clip) => clipMatchesFilter(clip, activeFilter));

    if (!filtered.length) {
      contentSlotEl.appendChild(
        el('p', { className: 'lich-dang-empty' }, `Không có clip nào trong mục “${activeFilter.label}”.`)
      );
      return;
    }

    const listEl = el('div', { className: 'lich-dang-ds' });
    const visible = filtered.slice(0, state.visibleLimit);
    for (const clip of visible) {
      listEl.appendChild(renderClipCard(clip));
    }
    contentSlotEl.appendChild(listEl);

    const remaining = filtered.length - visible.length;
    if (remaining > 0) {
      contentSlotEl.appendChild(
        el(
          'div',
          { className: 'lich-dang-xem-them-wrap' },
          el(
            'button',
            {
              type: 'button',
              className: 'lich-dang-btn',
              onClick: () => {
                state.visibleLimit += PAGE_SIZE;
                renderContent();
              }
            },
            `Xem thêm (${remaining})`
          )
        )
      );
    }
  }

  function stopDialogVideo() {
    if (!dialogEl) return;
    const video = dialogEl.querySelector('video');
    if (video) {
      video.pause();
      video.removeAttribute('src');
      video.load();
    }
  }

  function buildReviewDialogBody() {
    const dlg = state.dialog;
    if (!dialogEl || !dlg) return;
    const clip = findClip(dlg.slug);
    const k = clip?.kenh?.[dlg.kenh];
    if (!clip || !k) {
      dialogEl.close();
      return;
    }

    const tenKenh = channelLabel(dlg.kenh);
    const isReapprove = k.trang_thai === 'da-hen' && Boolean(k.ly_do);
    const required = Array.isArray(k.can_xac_nhan) ? k.can_xac_nhan : [];
    const blocked = Array.isArray(k.chan) ? k.chan : [];

    dialogEl.textContent = '';

    const header = el(
      'div',
      { className: 'lich-dang-phieu-dau' },
      el('h2', { id: 'lich-dang-phieu-title', className: 'lich-dang-phieu-tieu-de' }, `Xem và duyệt cho ${tenKenh} — ${clip.ten || clip.slug}`),
      el(
        'button',
        {
          type: 'button',
          className: 'lich-dang-btn lich-dang-btn--phu',
          'aria-label': 'Đóng phiếu duyệt',
          onClick: () => dialogEl.close()
        },
        '✕'
      )
    );

    const videoSrc = `/api/lich-dang/video?slug=${encodeURIComponent(clip.slug)}&tep=${encodeURIComponent(dlg.tep)}&v=${encodeURIComponent(k.phien_ban || '')}`;
    const videoEl = el('video', {
      className: 'lich-dang-video',
      src: videoSrc,
      controls: true,
      preload: 'metadata',
      playsInline: true
    });

    const videoCol = el('div', { className: 'lich-dang-phieu-cot-video' }, videoEl);
    if (dlg.kenh === 'facebook' && clip.co_4x5) {
      const btn916 = el(
        'button',
        {
          type: 'button',
          className: `lich-dang-btn${dlg.tep === '9x16' ? ' lich-dang-btn--primary' : ''}`,
          'aria-pressed': String(dlg.tep === '9x16'),
          onClick: () => {
            if (dlg.tep === '9x16') return;
            dlg.tep = '9x16';
            videoEl.pause();
            videoEl.src = `/api/lich-dang/video?slug=${encodeURIComponent(clip.slug)}&tep=9x16&v=${encodeURIComponent(k.phien_ban || '')}`;
            videoEl.load();
            btn916.className = 'lich-dang-btn lich-dang-btn--primary';
            btn916.setAttribute('aria-pressed', 'true');
            btn45.className = 'lich-dang-btn';
            btn45.setAttribute('aria-pressed', 'false');
          }
        },
        'Xem bản 9:16'
      );
      const btn45 = el(
        'button',
        {
          type: 'button',
          className: `lich-dang-btn${dlg.tep === '4x5' ? ' lich-dang-btn--primary' : ''}`,
          'aria-pressed': String(dlg.tep === '4x5'),
          onClick: () => {
            if (dlg.tep === '4x5') return;
            dlg.tep = '4x5';
            videoEl.pause();
            videoEl.src = `/api/lich-dang/video?slug=${encodeURIComponent(clip.slug)}&tep=4x5&v=${encodeURIComponent(k.phien_ban || '')}`;
            videoEl.load();
            btn45.className = 'lich-dang-btn lich-dang-btn--primary';
            btn45.setAttribute('aria-pressed', 'true');
            btn916.className = 'lich-dang-btn';
            btn916.setAttribute('aria-pressed', 'false');
          }
        },
        'Xem bản 4:5'
      );
      videoCol.appendChild(el('div', { className: 'lich-dang-ti-le-nut', role: 'group', 'aria-label': 'Đổi tỉ lệ xem trước' }, btn916, btn45));
    }

    const rightCol = el('div', { className: 'lich-dang-phieu-cot-chu' });

    if (isReapprove) {
      rightCol.appendChild(
        el(
          'div',
          { className: 'lich-dang-banner lich-dang-banner--canh-bao' },
          `Nhớ xóa lịch cũ trên ${tenKenh} trước khi hẹn bản mới.`
        )
      );
    }

    rightCol.appendChild(el('h3', { className: 'lich-dang-muc-tieu-de' }, `Chữ đăng bài (${tenKenh})`));
    const captionBox = el(
      'pre',
      { className: 'lich-dang-caption-hop', 'data-testid': 'lich-dang-phieu-caption' },
      dlg.captionLoading ? 'Đang tải chữ đăng bài...' : (dlg.captionError || dlg.caption || '(Trống)')
    );
    rightCol.appendChild(captionBox);

    if (clip.chu_may_cat) {
      rightCol.appendChild(
        el(
          'p',
          { className: 'lich-dang-ghi-chu lich-dang-ghi-chu--nhac' },
          `Chữ do máy cắt từ lời nói. Muốn hay hơn: nhắn Claude “viết caption cho video ${clip.slug}”.`
        )
      );
    }

    let reasonInput = null;
    let counterEl = null;
    if (blocked.length) {
      const reasonId = 'ld-phieu-ly-do-chan';
      counterEl = el('span', { className: 'lich-dang-dem-ky-tu' }, '0/15 ký tự tối thiểu (tối đa 500)');
      reasonInput = el('textarea', {
        id: reasonId,
        maxLength: 500,
        placeholder: 'Ví dụ: Có hóa đơn nhập và giấy kiểm định chất liệu số ...',
        value: dlg.reasonVal || '',
        onInput: () => {
          dlg.reasonVal = reasonInput.value;
          updateSubmitState();
        }
      });
      rightCol.appendChild(
        el(
          'div',
          { className: 'lich-dang-chan-box', 'data-testid': 'lich-dang-phieu-chan' },
          el('strong', null, `Cụm quảng cáo bị chặn: ${blocked.map((w) => `“${w}”`).join(', ')}`),
          el('label', { htmlFor: reasonId }, 'Ghi rõ giấy tờ chứng minh (nếu có)'),
          reasonInput,
          counterEl,
          el('p', null, 'Không có giấy tờ thì sửa video hoặc chữ, đừng duyệt.')
        )
      );
    }

    const checkboxes = [];
    const checkSection = el(
      'div',
      { className: 'lich-dang-xac-nhan' },
      el('h3', { className: 'lich-dang-muc-tieu-de' }, 'Xác nhận trước khi duyệt')
    );
    for (const item of required) {
      const cb = el('input', {
        type: 'checkbox',
        value: item.ma,
        checked: false,
        onChange: () => updateSubmitState()
      });
      checkboxes.push(cb);
      checkSection.appendChild(el('label', { className: 'lich-dang-xac-nhan-dong' }, cb, el('span', null, item.cau)));
    }
    rightCol.appendChild(checkSection);

    const existingParts = toVnParts(k.gio_dang);
    const defaultDate = dlg.dateVal !== undefined ? dlg.dateVal : (existingParts ? existingParts.dateInput : '');
    const defaultTime = dlg.timeVal !== undefined
      ? dlg.timeVal
      : (existingParts ? existingParts.timeInput : (state.data?.gio_gan_nhat?.[dlg.kenh] || ''));

    const dateId = 'ld-phieu-ngay';
    const timeId = 'ld-phieu-gio';
    const dateInput = el('input', {
      id: dateId,
      type: 'date',
      value: defaultDate,
      onInput: () => {
        dlg.dateVal = dateInput.value;
      }
    });
    const timeInput = el('input', {
      id: timeId,
      type: 'time',
      value: defaultTime,
      onInput: () => {
        dlg.timeVal = timeInput.value;
      }
    });

    rightCol.appendChild(
      el(
        'div',
        { className: 'lich-dang-gio-du-kien' },
        el('h3', { className: 'lich-dang-muc-tieu-de' }, 'Giờ dự kiến (không bắt buộc)'),
        el(
          'div',
          { className: 'lich-dang-gio-hang' },
          el('div', { className: 'lich-dang-truong' }, el('label', { htmlFor: dateId }, 'Ngày dự kiến'), dateInput),
          el('div', { className: 'lich-dang-truong' }, el('label', { htmlFor: timeId }, 'Giờ dự kiến'), timeInput)
        )
      )
    );

    const errorEl = el('div', {
      className: 'lich-dang-banner lich-dang-banner--loi',
      role: 'alert',
      hidden: !dlg.error
    }, dlg.error || '');
    rightCol.appendChild(errorEl);

    const body = el(
      'div',
      { className: 'lich-dang-phieu-than' },
      el('div', { className: 'lich-dang-phieu-grid' }, videoCol, rightCol)
    );

    const missingEl = el('span', { className: 'lich-dang-con-thieu', 'aria-live': 'polite' });
    const submitBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        disabled: true
      },
      `Duyệt cho ${tenKenh}`
    );

    function showDialogError(msg) {
      dlg.error = msg || '';
      errorEl.textContent = dlg.error;
      errorEl.hidden = !dlg.error;
    }

    function updateSubmitState() {
      const unchecked = checkboxes.filter((cb) => !cb.checked).length;
      let missing = unchecked;
      let reasonOk = true;
      if (blocked.length) {
        const len = collapseText(reasonInput ? reasonInput.value : '').length;
        if (counterEl) {
          counterEl.textContent = len < 15
            ? `${len}/15 ký tự tối thiểu (tối đa 500)`
            : `${len}/500 ký tự (đạt tối thiểu 15)`;
        }
        if (len < 15 || len > 500) {
          reasonOk = false;
          missing += 1;
        }
      }
      if (dlg.submitting) {
        submitBtn.disabled = true;
        submitBtn.textContent = 'Đang duyệt...';
        return;
      }
      submitBtn.textContent = `Duyệt cho ${tenKenh}`;
      submitBtn.disabled = missing > 0 || !reasonOk;
      missingEl.textContent = missing > 0 ? `Còn thiếu ${missing} mục` : 'Đã đủ mục xác nhận';
    }

    submitBtn.addEventListener('click', async () => {
      if (dlg.submitting) return;
      const d = dateInput.value.trim();
      const t = timeInput.value.trim();
      if (d && !t) {
        showDialogError('Hãy chọn đủ cả ngày và giờ dự kiến, hoặc xóa ô ngày.');
        return;
      }
      showDialogError('');
      dlg.submitting = true;
      updateSubmitState();

      const checkedIds = checkboxes.filter((cb) => cb.checked).map((cb) => cb.value);
      const approveBody = {
        slug: clip.slug,
        kenh: dlg.kenh,
        phien_ban: k.phien_ban,
        xac_nhan: checkedIds
      };
      if (blocked.length) {
        approveBody.ly_do_chan = reasonInput ? reasonInput.value : '';
      }

      const approveRes = await apiJson('/api/lich-dang/duyet', {
        method: 'POST',
        body: JSON.stringify(approveBody)
      });

      if (!approveRes.ok || !approveRes.payload?.ok) {
        const errMsg = approveRes.payload?.output || 'Không duyệt được bài.';
        dlg.submitting = false;
        if (approveRes.status === 409 && /vừa đổi|đã đổi/i.test(errMsg)) {
          dlg.error = errMsg;
          dlg.captionLoading = true;
          dlg.captionError = '';
          await loadData({ forceRender: true });
          try {
            dlg.caption = await fetchCaptionText(clip.slug, dlg.kenh);
          } catch (e) {
            dlg.caption = '';
            dlg.captionError = e.message;
          }
          dlg.captionLoading = false;
          buildReviewDialogBody();
          return;
        }
        showDialogError(errMsg);
        updateSubmitState();
        return;
      }

      // Duyệt đạt rồi mới gọi /gio nếu người dùng nhập ngày + giờ
      if (d && t) {
        const currentIsoParts = toVnParts(k.gio_dang);
        const unchangedGio = currentIsoParts && currentIsoParts.dateInput === d && currentIsoParts.timeInput === t;
        if (!unchangedGio) {
          const gioRes = await apiJson('/api/lich-dang/gio', {
            method: 'POST',
            body: JSON.stringify({ slug: clip.slug, kenh: dlg.kenh, gio_dang: `${d}T${t}` })
          });
          if (!gioRes.ok || !gioRes.payload?.ok) {
            dlg.submitting = false;
            await loadData({ forceRender: true });
            showDialogError(`Đã duyệt bài nhưng chưa lưu được giờ dự kiến: ${gioRes.payload?.output || 'Lỗi giờ đăng.'}`);
            updateSubmitState();
            return;
          }
        }
      }

      dlg.submitting = false;
      await loadData({ forceRender: true });
      dialogEl.close();
    });

    const footer = el(
      'div',
      { className: 'lich-dang-phieu-chan' },
      missingEl,
      el(
        'div',
        { className: 'lich-dang-hanh-dong' },
        el('button', { type: 'button', className: 'lich-dang-btn lich-dang-btn--phu', onClick: () => dialogEl.close() }, 'Đóng'),
        submitBtn
      )
    );

    dialogEl.appendChild(header);
    dialogEl.appendChild(body);
    dialogEl.appendChild(footer);
    updateSubmitState();
  }

  async function openReviewDialog(slug, kenh, triggerEl) {
    if (!dialogEl) return;
    const clip = findClip(slug);
    if (!clip) return;

    state.dialog = {
      slug,
      kenh,
      tep: '9x16',
      caption: state.captionCache.get(keyOf(slug, kenh)) || '',
      captionLoading: !state.captionCache.has(keyOf(slug, kenh)),
      captionError: '',
      reasonVal: '',
      dateVal: undefined,
      timeVal: undefined,
      submitting: false,
      error: '',
      triggerEl: triggerEl || document.activeElement
    };

    buildReviewDialogBody();
    if (!dialogEl.open) dialogEl.showModal();

    try {
      const freshText = await fetchCaptionText(slug, kenh);
      if (state.dialog && state.dialog.slug === slug && state.dialog.kenh === kenh) {
        state.dialog.caption = freshText;
        state.dialog.captionLoading = false;
        state.dialog.captionError = '';
        const box = dialogEl.querySelector('[data-testid="lich-dang-phieu-caption"]');
        if (box) box.textContent = freshText || '(Trống)';
      }
    } catch (error) {
      if (state.dialog && state.dialog.slug === slug && state.dialog.kenh === kenh) {
        state.dialog.captionLoading = false;
        state.dialog.captionError = error.message || `Chưa có chữ đăng bài cho ${channelLabel(kenh)}.`;
        const box = dialogEl.querySelector('[data-testid="lich-dang-phieu-caption"]');
        if (box) box.textContent = state.dialog.captionError;
      }
    }
  }

  async function loadData({ forceRender = false } = {}) {
    if (state.inFlightLoad) return state.inFlightLoad;
    const task = (async () => {
      let dataChanged = false;
      try {
        const res = await apiJson('/api/lich-dang');
        if (!res.ok || !res.payload || res.payload.ok !== true) {
          throw new Error(res.payload?.output || 'Không tải được dữ liệu lịch đăng từ máy chủ.');
        }
        const nextJson = JSON.stringify(res.payload);
        dataChanged = nextJson !== state.lastPayloadJson || state.loadError !== null;
        state.lastPayloadJson = nextJson;
        state.data = res.payload;
        state.loadError = null;
        state.loading = false;
        prefetchApprovedCaptions(res.payload);
      } catch (error) {
        state.loading = false;
        state.loadError = error.message || 'Không kết nối được máy chủ.';
        dataChanged = true;
      }
      renderSummary();
      renderBanners();
      const editingInline = Boolean(
        !forceRender &&
        state.inlineUi &&
        contentSlotEl &&
        contentSlotEl.contains(document.activeElement)
      );
      const needsInitialRender = Boolean(contentSlotEl && !contentSlotEl.childElementCount);
      if (!editingInline && (forceRender || dataChanged || needsInitialRender)) {
        renderContent();
      }
    })();

    state.inFlightLoad = task;
    try {
      await task;
    } finally {
      state.inFlightLoad = null;
    }
  }

  function init() {
    panelEl = document.getElementById('lich-dang-panel');
    summaryEl = document.querySelector('[data-testid="lich-dang-summary"]');
    rootEl = document.getElementById('lich-dang-root');
    dialogEl = document.getElementById('lich-dang-phieu');
    if (!panelEl || !summaryEl || !rootEl || !dialogEl) return;

    bannerSlotEl = el('div', { id: 'lich-dang-banner-slot' });
    buocSlotEl = el('div', { id: 'lich-dang-buoc-slot' });
    contentSlotEl = el('div', { id: 'lich-dang-content-slot' });
    rootEl.textContent = '';
    rootEl.appendChild(bannerSlotEl);
    rootEl.appendChild(buocSlotEl);
    rootEl.appendChild(contentSlotEl);

    dialogEl.addEventListener('close', () => {
      stopDialogVideo();
      const prev = state.dialog;
      const trigger = prev?.triggerEl;
      state.dialog = null;
      if (trigger && trigger.isConnected && typeof trigger.focus === 'function') {
        trigger.focus();
      } else if (prev && contentSlotEl) {
        const channelBtn = contentSlotEl.querySelector(`[data-testid="lich-dang-kenh-${CSS.escape(prev.slug)}-${CSS.escape(prev.kenh)}"] button`);
        if (channelBtn && typeof channelBtn.focus === 'function') {
          channelBtn.focus();
        } else if (summaryEl && typeof summaryEl.focus === 'function') {
          summaryEl.focus();
        }
      } else if (summaryEl && typeof summaryEl.focus === 'function') {
        summaryEl.focus();
      }
    });

    panelEl.addEventListener('toggle', () => {
      if (panelEl.open) {
        void loadData();
      }
    });

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') {
        void loadData();
      }
    });

    window.addEventListener('lich-dang:mo', async (event) => {
      const slug = event?.detail?.slug;
      if (!slug && !panelEl.open) return;
      if (slug) panelEl.open = true;
      if (state.inFlightLoad) await state.inFlightLoad;
      await loadData({ forceRender: Boolean(slug) });
      if (slug) scrollToClip(slug);
    });

    renderSummary();
    renderBanners();
    void loadData();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
