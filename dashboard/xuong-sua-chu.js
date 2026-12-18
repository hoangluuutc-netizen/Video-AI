(function () {
  'use strict';

  const PLAYBACK_TICK_MS = 40;
  const EMPTY_INPUT_MSG = 'Không để trống phụ đề. Muốn bỏ đoạn này thì bấm Bỏ.';
  const NETWORK_SAVE_ERR = 'Mất kết nối với xưởng. Các chỗ sửa vẫn còn đây, bấm Lưu lại khi có kết nối.';

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === undefined || v === null || v === false) continue;
        if (k === 'className') node.className = v;
        else if (k === 'dataset' && typeof v === 'object') {
          for (const [dk, dv] of Object.entries(v)) {
            if (dv !== undefined && dv !== null) node.dataset[dk] = String(dv);
          }
        } else if (k.startsWith('on') && typeof v === 'function') {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (k === 'checked' || k === 'disabled' || k === 'hidden' || k === 'required') {
          node[k] = Boolean(v);
        } else if (k === 'value') {
          node.value = String(v);
        } else if (k === 'htmlFor') {
          node.htmlFor = String(v);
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

  function announcePolite(message) {
    const live = document.getElementById('xuong-live-region');
    if (!live || !message) return;
    live.textContent = '';
    setTimeout(() => {
      if (live) live.textContent = message;
    }, 30);
  }

  function prefersReducedMotion() {
    try {
      return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    } catch {
      return false;
    }
  }

  function tuKey(tu) {
    return Array.isArray(tu) ? tu.join(',') : '';
  }

  function getSuspectWords(rec) {
    if (!Array.isArray(rec.nghi) || rec.nghi.length === 0) return [];
    const tokens = rec.origChu.split(' ');
    const words = [];
    for (const idx of rec.nghi) {
      const n = Number(idx);
      if (Number.isInteger(n) && n >= 0 && n < tokens.length && tokens[n]) {
        words.push(tokens[n]);
      }
    }
    return words;
  }

  function isRowSuspectActive(rec) {
    return !rec.bo && rec.chu === rec.origChu && getSuspectWords(rec).length > 0;
  }

  function isRowDirty(rec) {
    return rec.chu !== rec.origChu || rec.bo !== rec.origBo;
  }

  function isRowEmptyError(rec) {
    return !rec.bo && rec.chu.trim() === '';
  }

  const state = {
    initialized: false,
    openSeq: 0,
    openAbort: null,
    job: null,
    triggerEl: null,
    onChanged: null,
    phienBan: '',
    slug: '',
    daDung: false,
    choDung: 0,
    thoiLuong: 0,
    rows: [],
    saving: false,
    savingAction: null, // 'save-later' | 'save-build' | 'rebuild'
    loaded: false,
    beforeUnloadBound: false,
    activeRowIdx: -1,
    suspectCursor: -1,
    clipPlay: null, // { index, start, end }
    startingClipPlay: false,
    pendingSeek: null,
    pendingAutoPlay: false,
    playbackTimer: null,
    confirmReturnFocus: null,
    discardReturnFocus: null,
    closingIntentionally: false
  };

  let dom = null;

  function onBeforeUnload(event) {
    if (!dom?.dialog?.open || !hasUnsavedChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  function syncBeforeUnload() {
    const need = Boolean(dom?.dialog?.open && hasUnsavedChanges());
    if (need && !state.beforeUnloadBound) {
      window.addEventListener('beforeunload', onBeforeUnload);
      state.beforeUnloadBound = true;
    } else if (!need && state.beforeUnloadBound) {
      window.removeEventListener('beforeunload', onBeforeUnload);
      state.beforeUnloadBound = false;
    }
  }

  function hasUnsavedChanges() {
    return state.loaded && state.rows.some((r) => isRowDirty(r));
  }

  function hasAnyEmptyInput() {
    return state.rows.some((r) => isRowEmptyError(r));
  }

  function buildDoiPayload() {
    const doi = [];
    for (const rec of state.rows) {
      const chuChanged = rec.chu !== rec.origChu;
      const boChanged = rec.bo !== rec.origBo;
      if (!chuChanged && !boChanged) continue;
      if (boChanged) {
        if (rec.bo) {
          doi.push({ tu: rec.tu.slice(), bo: true });
        } else if (chuChanged) {
          doi.push({ tu: rec.tu.slice(), bo: false, chu: rec.chu });
        } else {
          doi.push({ tu: rec.tu.slice(), bo: false });
        }
      } else {
        doi.push({ tu: rec.tu.slice(), chu: rec.chu });
      }
    }
    return doi;
  }

  // ==================== VIDEO & ĐỒNG BỘ DÒNG ====================

  function stopPlaybackMonitor() {
    if (state.playbackTimer) {
      clearInterval(state.playbackTimer);
      state.playbackTimer = null;
    }
  }

  function startPlaybackMonitor() {
    if (state.playbackTimer) return;
    state.playbackTimer = setInterval(() => {
      if (!dom?.video || dom.video.paused || !dom.dialog.open) {
        stopPlaybackMonitor();
        return;
      }
      handlePlaybackTick();
    }, PLAYBACK_TICK_MS);
  }

  function updateOverlayForRow(rec) {
    if (!dom?.overlay) return;
    const text = rec ? rec.chu.trim() : '';
    if (text) {
      if (dom.overlay.textContent !== text) dom.overlay.textContent = text;
      dom.overlay.hidden = false;
    } else {
      dom.overlay.textContent = '';
      dom.overlay.hidden = true;
    }
  }

  function isUserTypingInList() {
    const active = document.activeElement;
    return Boolean(active && dom?.listEl && active.tagName === 'INPUT' && dom.listEl.contains(active));
  }

  function setActiveRow(nextIdx, { scroll = false } = {}) {
    if (state.activeRowIdx === nextIdx) {
      if (nextIdx >= 0 && nextIdx < state.rows.length) {
        updateOverlayForRow(state.rows[nextIdx]);
      } else {
        updateOverlayForRow(null);
      }
      return;
    }

    if (state.activeRowIdx >= 0 && state.activeRowIdx < state.rows.length) {
      state.rows[state.activeRowIdx].dom.rowEl.classList.remove('is-playing');
    }
    state.activeRowIdx = nextIdx;
    if (nextIdx >= 0 && nextIdx < state.rows.length) {
      const rec = state.rows[nextIdx];
      rec.dom.rowEl.classList.add('is-playing');
      updateOverlayForRow(rec);
      if (scroll && !isUserTypingInList()) {
        rec.dom.rowEl.scrollIntoView({
          block: 'nearest',
          behavior: prefersReducedMotion() ? 'auto' : 'smooth'
        });
      }
    } else {
      updateOverlayForRow(null);
    }
  }

  function seekVideo(seconds, { autoPlay = false } = {}) {
    if (!dom?.video) return;
    const target = Math.max(0, Number(seconds) || 0);
    if (dom.video.readyState >= 1) {
      state.pendingSeek = null;
      state.pendingAutoPlay = false;
      try {
        dom.video.currentTime = target;
      } catch {
        // ignore seek error when media not ready
      }
      if (autoPlay) {
        startVideoPlay();
      }
    } else {
      state.pendingSeek = target;
      state.pendingAutoPlay = autoPlay;
    }
  }

  function startVideoPlay() {
    if (!dom?.video) return;
    const playPromise = dom.video.play();
    if (playPromise && typeof playPromise.catch === 'function') {
      playPromise.catch(() => {
        state.startingClipPlay = false;
        state.clipPlay = null;
        stopPlaybackMonitor();
      });
    }
  }

  function playSingleSegment(rec) {
    if (!dom?.video || state.saving) return;
    try {
      dom.video.pause();
    } catch {
      // ignore
    }
    stopPlaybackMonitor();
    state.clipPlay = { index: rec.index, start: rec.bat_dau, end: rec.ket_thuc };
    state.startingClipPlay = true;
    setActiveRow(rec.index, { scroll: false });
    seekVideo(rec.bat_dau, { autoPlay: true });
    startPlaybackMonitor();
  }

  function findRowIndexAtTime(t) {
    const rows = state.rows;
    for (let i = 0; i < rows.length; i += 1) {
      if (t >= rows[i].bat_dau - 0.03 && t < rows[i].ket_thuc + 0.02) {
        return i;
      }
    }
    return -1;
  }

  function skipDroppedIfNeeded(t) {
    const rows = state.rows;
    for (let i = 0; i < rows.length; i += 1) {
      const r = rows[i];
      if (!r.bo) continue;
      if (t >= r.bat_dau - 0.02 && t < r.ket_thuc - 0.01) {
        let nextIdx = i + 1;
        while (nextIdx < rows.length && rows[nextIdx].bo) {
          nextIdx += 1;
        }
        if (nextIdx < rows.length) {
          const target = rows[nextIdx].bat_dau;
          if (Math.abs(dom.video.currentTime - target) > 0.04) {
            try {
              dom.video.currentTime = target;
            } catch {
              // ignore
            }
          }
          setActiveRow(nextIdx, { scroll: true });
        } else {
          try {
            dom.video.pause();
          } catch {
            // ignore
          }
          stopPlaybackMonitor();
        }
        return true;
      }
    }
    return false;
  }

  function handlePlaybackTick() {
    if (!dom?.video || !state.loaded || dom.video.seeking) return;
    const t = dom.video.currentTime;

    if (state.clipPlay) {
      const clip = state.clipPlay;
      const rec = state.rows[clip.index];
      if (rec) updateOverlayForRow(rec);
      if (t >= clip.end - 0.02) {
        try {
          dom.video.pause();
        } catch {
          // ignore
        }
        state.clipPlay = null;
        state.startingClipPlay = false;
        stopPlaybackMonitor();
      }
      return;
    }

    if (!dom.video.paused) {
      if (skipDroppedIfNeeded(t)) return;
    }

    const idx = findRowIndexAtTime(t);
    setActiveRow(idx, { scroll: !dom.video.paused });
  }

  function stopAndClearVideo() {
    stopPlaybackMonitor();
    state.clipPlay = null;
    state.startingClipPlay = false;
    state.pendingSeek = null;
    state.pendingAutoPlay = false;
    if (!dom?.video) return;
    try {
      dom.video.pause();
    } catch {
      // ignore
    }
    dom.video.removeAttribute('src');
    dom.video.load();
    updateOverlayForRow(null);
  }

  // ==================== CẬP NHẬT DÒNG, THANH NGHI & CHÂN HỘP ====================

  function updateRowDom(rec) {
    const {
      rowEl,
      playBtn,
      inputEl,
      toggleBtn,
      metaEl,
      nghiEl,
      statusTagEl,
      droppedTagEl,
      gocEl,
      ganEl,
      errorEl
    } = rec.dom;

    const dirty = isRowDirty(rec);
    const emptyErr = isRowEmptyError(rec);
    const errText = emptyErr ? EMPTY_INPUT_MSG : rec.serverError || '';

    rowEl.classList.toggle('is-dropped', rec.bo);
    rowEl.classList.toggle('is-dirty', dirty);
    rowEl.classList.toggle('is-error', Boolean(errText));

    const playLabel = `Nghe đoạn “${rec.chu || rec.goc || String(rec.index + 1)}”`;
    if (playBtn.getAttribute('aria-label') !== playLabel) {
      playBtn.setAttribute('aria-label', playLabel);
    }
    playBtn.disabled = state.saving;

    if (inputEl.value !== rec.chu) {
      inputEl.value = rec.chu;
    }
    inputEl.disabled = state.saving || rec.bo;
    inputEl.classList.toggle('is-dropped', rec.bo);
    inputEl.setAttribute('aria-invalid', errText ? 'true' : 'false');

    const toggleLabel = rec.bo ? 'Lấy lại' : 'Bỏ';
    if (toggleBtn.textContent !== toggleLabel) {
      toggleBtn.textContent = toggleLabel;
    }
    toggleBtn.disabled = state.saving;

    // Nhãn nghe chưa chắc
    const suspectWords = isRowSuspectActive(rec) ? getSuspectWords(rec) : [];
    if (suspectWords.length > 0) {
      const nghiText = `Nghe chưa chắc: ${suspectWords.map((w) => `“${w}”`).join(', ')}`;
      if (nghiEl.textContent !== nghiText) nghiEl.textContent = nghiText;
      nghiEl.hidden = false;
    } else {
      nghiEl.hidden = true;
      nghiEl.textContent = '';
    }

    // Nhãn Chưa lưu / Đã lưu, chưa dựng
    if (dirty) {
      statusTagEl.textContent = 'Chưa lưu';
      statusTagEl.className = 'xsc-tag xsc-tag--dirty';
      statusTagEl.hidden = false;
    } else if (rec.doi) {
      statusTagEl.textContent = 'Đã lưu, chưa dựng';
      statusTagEl.className = 'xsc-tag xsc-tag--saved';
      statusTagEl.hidden = false;
    } else {
      statusTagEl.hidden = true;
      statusTagEl.textContent = '';
    }

    // Nhãn Sẽ cắt khỏi video
    droppedTagEl.hidden = !rec.bo;

    metaEl.hidden = nghiEl.hidden && statusTagEl.hidden && droppedTagEl.hidden;

    // Dòng nhỏ Máy nghe: “<goc>”
    if (rec.chu !== rec.goc) {
      const gocText = `Máy nghe: “${rec.goc}”`;
      if (gocEl.textContent !== gocText) gocEl.textContent = gocText;
      gocEl.hidden = false;
    } else {
      gocEl.hidden = true;
      gocEl.textContent = '';
    }

    // Gỡ kèm khi đang bỏ và có gan
    if (rec.bo && rec.gan.length > 0) {
      const ganText = `Gỡ kèm: ${rec.gan.join(', ')}`;
      if (ganEl.textContent !== ganText) ganEl.textContent = ganText;
      ganEl.hidden = false;
    } else {
      ganEl.hidden = true;
      ganEl.textContent = '';
    }

    // Lỗi tại dòng
    if (errText) {
      if (errorEl.textContent !== errText) errorEl.textContent = errText;
      errorEl.hidden = false;
    } else {
      errorEl.hidden = true;
      errorEl.textContent = '';
    }

    if (state.activeRowIdx === rec.index) {
      updateOverlayForRow(rec);
    }
  }

  function updateSuspectBar() {
    if (!dom) return;
    let count = 0;
    for (const rec of state.rows) {
      if (isRowSuspectActive(rec)) count += 1;
    }
    if (count > 0) {
      dom.suspectText.textContent = `Có ${count} chỗ nghe chưa chắc`;
      dom.suspectNextBtn.disabled = state.saving;
      dom.suspectBar.hidden = false;
    } else {
      dom.suspectBar.hidden = true;
    }
  }

  function buildFooterSummary() {
    let textChanged = 0;
    let droppedNew = 0;
    let restoredNew = 0;
    for (const rec of state.rows) {
      if (!rec.origBo && rec.bo) {
        droppedNew += 1;
      } else if (rec.origBo && !rec.bo) {
        restoredNew += 1;
        if (rec.chu !== rec.origChu) textChanged += 1;
      } else if (!rec.bo && rec.chu !== rec.origChu) {
        textChanged += 1;
      }
    }

    const parts = [];
    if (textChanged > 0) parts.push(`sửa chữ ${textChanged} đoạn`);
    if (droppedNew > 0) parts.push(`bỏ ${droppedNew} đoạn`);
    if (restoredNew > 0) parts.push(`lấy lại ${restoredNew} đoạn`);

    if (parts.length > 0) {
      const first = parts[0];
      parts[0] = first.charAt(0).toUpperCase() + first.slice(1);
      return `${parts.join(', ')}, chưa lưu`;
    }
    if (state.choDung > 0) {
      return `Có ${state.choDung} chỗ sửa chưa dựng`;
    }
    return 'Chưa sửa gì';
  }

  function updateFooter() {
    if (!dom || !state.loaded) return;

    const unsaved = hasUnsavedChanges();
    const emptyErr = hasAnyEmptyInput();
    const canRebuild = Boolean(state.job?.dung_lai_duoc);
    const isChoSua = state.job?.tinh_trang === 'cho-sua';

    dom.summaryText.textContent = buildFooterSummary();
    dom.noSourceNote.hidden = canRebuild;
    dom.closeBtn.disabled = state.saving;

    if (!canRebuild) {
      dom.secondaryBtn.hidden = true;
      dom.primaryBtn.hidden = false;
      dom.primaryBtn.textContent = state.saving ? 'Đang lưu…' : 'Lưu';
      dom.primaryBtn.disabled = state.saving || !unsaved || emptyErr;
      dom.primaryBtn.dataset.action = 'save-only';
    } else if (unsaved) {
      dom.secondaryBtn.hidden = false;
      dom.secondaryBtn.textContent =
        state.saving && state.savingAction === 'save-later' ? 'Đang lưu…' : 'Lưu, dựng sau';
      dom.secondaryBtn.disabled = state.saving || emptyErr;

      dom.primaryBtn.hidden = false;
      const primaryIdleLabel = isChoSua ? 'Lưu và dựng' : 'Lưu và dựng lại';
      dom.primaryBtn.textContent =
        state.saving && state.savingAction === 'save-build' ? 'Đang lưu…' : primaryIdleLabel;
      dom.primaryBtn.disabled = state.saving || emptyErr;
      dom.primaryBtn.dataset.action = 'save-build';
    } else if (isChoSua) {
      dom.secondaryBtn.hidden = true;
      dom.primaryBtn.hidden = false;
      dom.primaryBtn.textContent = state.saving ? 'Đang gửi…' : 'Dựng luôn';
      dom.primaryBtn.disabled = state.saving;
      dom.primaryBtn.dataset.action = 'rebuild';
    } else if (state.choDung > 0) {
      dom.secondaryBtn.hidden = true;
      dom.primaryBtn.hidden = false;
      dom.primaryBtn.textContent = state.saving ? 'Đang gửi…' : 'Dựng lại';
      dom.primaryBtn.disabled = state.saving;
      dom.primaryBtn.dataset.action = 'rebuild';
    } else {
      dom.secondaryBtn.hidden = true;
      dom.primaryBtn.hidden = false;
      dom.primaryBtn.textContent = 'Lưu và dựng lại';
      dom.primaryBtn.disabled = true;
      dom.primaryBtn.dataset.action = 'none';
    }

    syncBeforeUnload();
  }

  function setSavingState(isSaving, actionName) {
    state.saving = isSaving;
    state.savingAction = isSaving ? actionName : null;
    for (const rec of state.rows) {
      rec.dom.playBtn.disabled = isSaving;
      rec.dom.inputEl.disabled = isSaving || rec.bo;
      rec.dom.toggleBtn.disabled = isSaving;
    }
    dom.suspectNextBtn.disabled = isSaving;
    updateFooter();
  }

  function clearFooterFeedback() {
    if (!dom) return;
    dom.footerError.hidden = true;
    dom.footerError.textContent = '';
    dom.conflictBox.hidden = true;
    dom.conflictMsg.textContent = '';
  }

  function showFooterMessage(text, { isInfo = false } = {}) {
    if (!dom) return;
    dom.conflictBox.hidden = true;
    dom.footerError.textContent = text;
    dom.footerError.className = isInfo
      ? 'xsc-footer-alert xsc-footer-alert--info'
      : 'xsc-footer-alert xsc-footer-alert--loi';
    dom.footerError.hidden = !text;
  }

  function showConflictBanner(message) {
    if (!dom) return;
    dom.footerError.hidden = true;
    dom.conflictMsg.textContent =
      message || 'Nội dung vừa được sửa ở nơi khác. Đóng rồi mở lại để xem bản mới.';
    dom.conflictBox.hidden = false;
  }

  function focusNeighborInput(fromIdx, step) {
    for (let i = fromIdx + step; i >= 0 && i < state.rows.length; i += step) {
      if (!state.rows[i].bo && !state.rows[i].dom.inputEl.disabled) {
        state.rows[i].dom.inputEl.focus();
        return;
      }
    }
  }

  function buildRowRecord(item, index) {
    const rec = {
      index,
      ma: String(item.ma ?? index),
      tu: Array.isArray(item.tu) ? item.tu.slice() : [],
      tuKey: tuKey(item.tu),
      origChu: String(item.chu ?? ''),
      chu: String(item.chu ?? ''),
      goc: String(item.goc ?? ''),
      bat_dau: Number(item.bat_dau || 0),
      ket_thuc: Number(item.ket_thuc || 0),
      origBo: Boolean(item.bo),
      bo: Boolean(item.bo),
      doi: Boolean(item.doi),
      nghi: Array.isArray(item.nghi) ? item.nghi.slice() : [],
      gan: Array.isArray(item.gan) ? item.gan.filter((x) => typeof x === 'string' && x.trim()) : [],
      serverError: '',
      dom: null
    };

    const playBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu xsc-play-btn',
        'aria-label': `Nghe đoạn “${rec.chu}”`,
        title: 'Nghe đoạn này',
        'data-testid': `xsc-play-${index}`,
        onClick: () => playSingleSegment(rec)
      },
      '▶'
    );

    const inputEl = el('input', {
      type: 'text',
      className: 'xsc-input',
      maxlength: '200',
      value: rec.chu,
      'aria-label': `Chữ đoạn ${index + 1}`,
      'data-testid': `xsc-input-${index}`,
      onFocus: () => {
        if (state.clipPlay && state.clipPlay.index !== rec.index) {
          state.clipPlay = null;
        }
        if (dom.video && !dom.video.paused) {
          try {
            dom.video.pause();
          } catch {
            // ignore
          }
          stopPlaybackMonitor();
        }
        setActiveRow(rec.index, { scroll: false });
        seekVideo(rec.bat_dau, { autoPlay: false });
        rec.dom.rowEl.scrollIntoView({ block: 'nearest', behavior: 'auto' });
      },
      onInput: () => {
        rec.chu = inputEl.value;
        if (rec.serverError) rec.serverError = '';
        updateRowDom(rec);
        updateSuspectBar();
        updateFooter();
      },
      onKeydown: (event) => {
        if (event.key === 'Enter' && !event.isComposing) {
          event.preventDefault();
          focusNeighborInput(rec.index, event.shiftKey ? -1 : 1);
        }
      }
    });

    const toggleBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu xsc-drop-btn',
        'data-testid': `xsc-toggle-${index}`,
        onClick: () => {
          rec.bo = !rec.bo;
          if (rec.serverError) rec.serverError = '';
          updateRowDom(rec);
          updateSuspectBar();
          updateFooter();
        }
      },
      rec.bo ? 'Lấy lại' : 'Bỏ'
    );

    const nghiEl = el('span', { className: 'xsc-tag xsc-tag--nghi', hidden: true });
    const statusTagEl = el('span', { className: 'xsc-tag', hidden: true });
    const droppedTagEl = el('span', { className: 'xsc-tag xsc-tag--dropped', hidden: true }, 'Sẽ cắt khỏi video');
    const metaEl = el('div', { className: 'xsc-row-meta', hidden: true }, nghiEl, statusTagEl, droppedTagEl);

    const gocEl = el('p', { className: 'xsc-row-goc', hidden: true });
    const ganEl = el('p', { className: 'xsc-row-gan', hidden: true });
    const errorEl = el('p', { className: 'xsc-row-error', role: 'alert', hidden: true });

    const rowEl = el(
      'div',
      {
        className: 'xsc-row',
        dataset: { rowIndex: index },
        'data-testid': `xsc-row-${index}`
      },
      el('div', { className: 'xsc-row-main' }, playBtn, inputEl, toggleBtn),
      metaEl,
      gocEl,
      ganEl,
      errorEl
    );

    rec.dom = {
      rowEl,
      playBtn,
      inputEl,
      toggleBtn,
      metaEl,
      nghiEl,
      statusTagEl,
      droppedTagEl,
      gocEl,
      ganEl,
      errorEl
    };
    updateRowDom(rec);
    return rec;
  }

  function applyLoadedData(data, { keepVideoSrc = false } = {}) {
    state.loaded = true;
    state.phienBan = typeof data.phien_ban === 'string' ? data.phien_ban : '';
    state.slug = typeof data.slug === 'string' && data.slug ? data.slug : state.job?.slug || '';
    state.daDung = Boolean(data.da_dung);
    const rawChoDung = Number(data.cho_dung);
    state.choDung = Number.isFinite(rawChoDung) && rawChoDung > 0 ? Math.floor(rawChoDung) : 0;
    state.thoiLuong = Number(data.thoi_luong || 0);
    state.activeRowIdx = -1;
    state.suspectCursor = -1;
    state.clipPlay = null;
    state.startingClipPlay = false;

    const cum = Array.isArray(data.cum) ? data.cum : [];
    state.rows = [];
    const frag = document.createDocumentFragment();
    for (let i = 0; i < cum.length; i += 1) {
      const rec = buildRowRecord(cum[i], i);
      state.rows.push(rec);
      frag.appendChild(rec.dom.rowEl);
    }

    dom.listEl.textContent = '';
    dom.listEl.appendChild(frag);
    dom.emptyListMsg.hidden = state.rows.length > 0;

    const videoSrc = state.slug ? `/api/xuong/nguon?slug=${encodeURIComponent(state.slug)}` : '';
    if (!keepVideoSrc || dom.video.getAttribute('src') !== videoSrc) {
      dom.videoError.hidden = true;
      dom.videoError.textContent = '';
      if (videoSrc) {
        dom.video.src = videoSrc;
      } else {
        dom.video.removeAttribute('src');
        dom.video.load();
      }
    }

    dom.loadingPane.hidden = true;
    dom.errorPane.hidden = true;
    dom.workspacePane.hidden = false;
    dom.footerPane.hidden = false;
    dom.closeBtn.disabled = false;

    if (state.rows.length > 0) {
      updateOverlayForRow(state.rows[0]);
    } else {
      updateOverlayForRow(null);
    }

    updateSuspectBar();
    updateFooter();
  }

  // ==================== GỌI API: MỞ, LƯU, DỰNG LẠI ====================

  async function loadEditorData() {
    if (!state.job) return;
    if (state.openAbort) {
      try {
        state.openAbort.abort();
      } catch {
        // ignore
      }
    }
    const seq = ++state.openSeq;
    const controller = new AbortController();
    state.openAbort = controller;
    state.loaded = false;
    state.rows = [];
    clearFooterFeedback();
    stopAndClearVideo();

    dom.loadingPane.hidden = false;
    dom.errorPane.hidden = true;
    dom.workspacePane.hidden = true;
    dom.footerPane.hidden = true;
    dom.closeBtn.disabled = false;
    syncBeforeUnload();

    try {
      const response = await fetch(`/api/xuong/sua-chu?id=${encodeURIComponent(state.job.id)}`, {
        cache: 'no-store',
        signal: controller.signal
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }

      if (seq !== state.openSeq || !dom.dialog.open) return;

      if (response.ok && payload && payload.ok === true) {
        applyLoadedData(payload);
      } else {
        const msg =
          (typeof payload?.thong_diep === 'string' && payload.thong_diep.trim()) ||
          (typeof payload?.output === 'string' && payload.output.trim()) ||
          'Không mở được phần chữ của video này.';
        dom.loadingPane.hidden = true;
        dom.errorText.textContent = msg;
        dom.errorPane.hidden = false;
      }
    } catch (error) {
      if (seq !== state.openSeq || !dom.dialog.open || error?.name === 'AbortError') return;
      dom.loadingPane.hidden = true;
      dom.errorText.textContent = 'Mất kết nối với xưởng. Kiểm tra cửa sổ Dashboard còn mở không rồi thử lại.';
      dom.errorPane.hidden = false;
    }
  }

  async function submitSave({ dungLai, doiOverride = null, soDung = [], dongYGo = false, triggerEl = null }) {
    if (!state.job || state.saving || !state.loaded) return;
    if (hasAnyEmptyInput()) return;

    const doi = doiOverride || buildDoiPayload();
    if (doi.length === 0) return;

    const returnFocusEl =
      triggerEl ||
      (document.activeElement && dom.dialog.contains(document.activeElement) ? document.activeElement : null) ||
      (dungLai ? dom.primaryBtn : dom.secondaryBtn.hidden ? dom.primaryBtn : dom.secondaryBtn);

    clearFooterFeedback();
    for (const rec of state.rows) {
      if (rec.serverError) {
        rec.serverError = '';
        updateRowDom(rec);
      }
    }

    const saveSeq = state.openSeq;
    const actionName = dungLai ? 'save-build' : 'save-later';
    setSavingState(true, actionName);

    try {
      const response = await fetch('/api/xuong/sua-chu', {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: state.job.id,
          phien_ban: state.phienBan,
          doi,
          so_dung: soDung,
          dong_y_go: dongYGo,
          dung_lai: Boolean(dungLai)
        })
      });

      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }

      if (saveSeq !== state.openSeq) return;

      if (response.ok && payload && payload.ok === true) {
        const note = typeof payload.thong_diep === 'string' ? payload.thong_diep.trim() : '';
        const daGo = Array.isArray(payload.da_go)
          ? payload.da_go.filter((x) => typeof x === 'string' && x.trim())
          : [];

        if (note) {
          setSavingState(false, null);
          applyLoadedData(payload, { keepVideoSrc: true });
          const fullNote = daGo.length > 0 ? `${note} Đã gỡ: ${daGo.join(', ')}.` : note;
          showFooterMessage(fullNote, { isInfo: true });
          if (typeof state.onChanged === 'function') state.onChanged();
          return;
        }

        const baseAnnouncement = dungLai
          ? 'Đã lưu. Máy đang dựng lại, video cũ vẫn dùng được cho tới khi bản mới xong.'
          : 'Đã lưu.';
        const fullAnnouncement =
          daGo.length > 0 ? `${baseAnnouncement} Đã gỡ: ${daGo.join(', ')}.` : baseAnnouncement;

        const onChanged = state.onChanged;
        setSavingState(false, null);
        forceCloseDialog();
        if (typeof onChanged === 'function') onChanged();
        announcePolite(fullAnnouncement);
        return;
      }

      setSavingState(false, null);

      if (response.status === 409 && payload?.loai === 'can-xac-nhan') {
        openConfirmDialog({
          doi,
          dungLai,
          so: Array.isArray(payload.so) ? payload.so : [],
          go: Array.isArray(payload.go) ? payload.go : [],
          returnFocusEl
        });
        return;
      }

      if (response.status === 409 && payload?.loai === 'da-doi') {
        showConflictBanner(payload.thong_diep);
        return;
      }

      if (response.status === 400 && payload?.loai === 'khong-hop-le') {
        const rowMap = new Map(state.rows.map((r) => [r.tuKey, r]));
        const generalErrors = [];
        let firstErrorRow = null;

        if (Array.isArray(payload.loi)) {
          for (const item of payload.loi) {
            const msg = typeof item?.thong_diep === 'string' ? item.thong_diep.trim() : '';
            if (!msg) continue;
            const matched = Array.isArray(item.tu) ? rowMap.get(tuKey(item.tu)) : null;
            if (matched) {
              matched.serverError = msg;
              updateRowDom(matched);
              if (!firstErrorRow) firstErrorRow = matched;
            } else {
              generalErrors.push(msg);
            }
          }
        }

        if (generalErrors.length > 0) {
          showFooterMessage(generalErrors.join(' '));
        } else if (!firstErrorRow) {
          const fallback =
            (typeof payload.thong_diep === 'string' && payload.thong_diep.trim()) ||
            (typeof payload.output === 'string' && payload.output.trim()) ||
            'Nội dung chưa hợp lệ.';
          showFooterMessage(fallback);
        }

        if (firstErrorRow) {
          firstErrorRow.dom.rowEl.scrollIntoView({
            block: 'nearest',
            behavior: prefersReducedMotion() ? 'auto' : 'smooth'
          });
        }
        return;
      }

      const fallbackErr =
        (typeof payload?.thong_diep === 'string' && payload.thong_diep.trim()) ||
        (typeof payload?.output === 'string' && payload.output.trim()) ||
        'Chưa lưu được. Hãy thử lại.';
      showFooterMessage(fallbackErr);
    } catch {
      if (saveSeq !== state.openSeq) return;
      setSavingState(false, null);
      showFooterMessage(NETWORK_SAVE_ERR);
    }
  }

  async function submitRebuildOnly() {
    if (!state.job || state.saving || !state.loaded) return;
    const saveSeq = state.openSeq;
    clearFooterFeedback();
    setSavingState(true, 'rebuild');

    try {
      const response = await fetch('/api/xuong/dung-lai', {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: state.job.id })
      });
      let payload = null;
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }

      if (saveSeq !== state.openSeq) return;

      if (response.ok && payload && payload.ok === true) {
        const isChoSua = state.job.tinh_trang === 'cho-sua';
        const onChanged = state.onChanged;
        setSavingState(false, null);
        forceCloseDialog();
        if (typeof onChanged === 'function') onChanged();
        announcePolite(
          isChoSua
            ? 'Máy đã bắt đầu dựng video.'
            : 'Máy đang dựng lại, video cũ vẫn dùng được cho tới khi bản mới xong.'
        );
        return;
      }

      setSavingState(false, null);
      const errMsg =
        (typeof payload?.thong_diep === 'string' && payload.thong_diep.trim()) ||
        (typeof payload?.output === 'string' && payload.output.trim()) ||
        'Chưa gửi được lệnh dựng lại.';
      showFooterMessage(errMsg);
    } catch {
      if (saveSeq !== state.openSeq) return;
      setSavingState(false, null);
      showFooterMessage('Mất kết nối với xưởng. Hãy thử lại khi có kết nối.');
    }
  }

  // ==================== HỘP XÁC NHẬN CON SỐ / GỠ CẢNH ====================

  function openConfirmDialog({ doi, dungLai, so, go, returnFocusEl = null }) {
    state.confirmReturnFocus =
      returnFocusEl || (document.activeElement && dom.dialog.contains(document.activeElement) ? document.activeElement : null);
    dom.confirmBody.textContent = '';

    const hasSo = Array.isArray(so) && so.length > 0;
    const hasGo = Array.isArray(go) && go.length > 0;

    dom.confirmTitle.textContent = hasSo ? 'Con số đã đổi' : 'Xác nhận thay đổi';

    const checkboxes = [];

    if (hasSo) {
      const soList = el('div', { className: 'xsc-confirm-so-list' });
      for (let i = 0; i < so.length; i += 1) {
        const item = so[i];
        const cbId = `xsc-so-check-${i}`;
        const cb = el('input', {
          id: cbId,
          type: 'checkbox',
          className: 'xuong-checkbox',
          'data-testid': `xsc-confirm-so-check-${i}`,
          onChange: syncConfirmButton
        });
        checkboxes.push({ cb, tu: Array.isArray(item.tu) ? item.tu.slice() : [] });

        const card = el(
          'div',
          { className: 'xsc-confirm-so-item' },
          el(
            'div',
            { className: 'xsc-confirm-so-diff' },
            el('span', { className: 'xsc-confirm-old' }, `Máy nghe: “${item.cu ?? ''}”`),
            el('span', { className: 'xsc-confirm-arrow', 'aria-hidden': 'true' }, '→'),
            el('span', { className: 'xsc-confirm-new' }, `Bạn sửa: “${item.moi ?? ''}”`)
          ),
          el(
            'label',
            { className: 'xuong-checkbox-label', htmlFor: cbId },
            cb,
            el('span', { className: 'xuong-checkbox-text' }, 'Người nói đọc đúng số này')
          )
        );
        soList.appendChild(card);
      }
      dom.confirmBody.appendChild(soList);
      dom.confirmBody.appendChild(
        el(
          'p',
          { className: 'xsc-confirm-note' },
          'Chữ trên video phải khớp lời nói. Nếu giá đã thay đổi, hãy quay lại đoạn đó.'
        )
      );
    }

    if (hasGo) {
      dom.confirmBody.appendChild(
        el('p', { className: 'xsc-confirm-go-title' }, 'Những thứ này sẽ bị gỡ khỏi video:')
      );
      const ul = el('ul', { className: 'xsc-confirm-go-list' });
      for (const label of go) {
        ul.appendChild(el('li', null, String(label)));
      }
      dom.confirmBody.appendChild(ul);
    }

    function syncConfirmButton() {
      dom.confirmOkBtn.disabled = checkboxes.some((x) => !x.cb.checked);
    }

    dom.confirmOkBtn.onclick = () => {
      if (checkboxes.some((x) => !x.cb.checked)) return;
      const checkedTus = checkboxes.map((x) => x.tu);
      dom.confirmDialog.close();
      void submitSave({
        dungLai,
        doiOverride: doi,
        soDung: checkedTus,
        dongYGo: true,
        triggerEl: returnFocusEl
      });
    };

    syncConfirmButton();
    if (!dom.confirmDialog.open) dom.confirmDialog.showModal();
  }

  // ==================== ĐÓNG HỘP & HỎI BỎ CHỖ VỪA SỬA ====================

  function forceCloseDialog() {
    state.closingIntentionally = true;
    state.openSeq += 1;
    if (state.openAbort) {
      try {
        state.openAbort.abort();
      } catch {
        // ignore
      }
      state.openAbort = null;
    }
    if (dom.confirmDialog.open) dom.confirmDialog.close();
    if (dom.discardDialog.open) dom.discardDialog.close();
    stopAndClearVideo();
    state.loaded = false;
    state.rows = [];
    state.saving = false;
    state.savingAction = null;
    syncBeforeUnload();
    if (dom.dialog.open) {
      dom.dialog.close();
    } else {
      state.closingIntentionally = false;
    }
  }

  function requestCloseDialog() {
    if (state.saving) return;
    if (hasUnsavedChanges()) {
      state.discardReturnFocus = document.activeElement;
      if (!dom.discardDialog.open) {
        dom.discardDialog.showModal();
        dom.discardKeepBtn.focus();
      }
      return;
    }
    forceCloseDialog();
  }

  // ==================== DỰNG KHUNG DOM 1 LẦN ====================

  function ensureDom() {
    if (state.initialized) return true;

    const dialog = document.getElementById('xuong-sua-chu-dialog');
    const confirmDialog = document.getElementById('xuong-sua-chu-confirm-dialog');
    const discardDialog = document.getElementById('xuong-sua-chu-discard-dialog');
    if (!dialog || !confirmDialog || !discardDialog) return false;

    // 1. Hộp chính
    const titleEl = el('h2', { id: 'xuong-sua-chu-title', className: 'xuong-dialog-title' }, 'Sửa chữ');
    const subtitleEl = el(
      'p',
      { className: 'xsc-head-sub' },
      'Sửa chữ máy nghe sai, bỏ đoạn không cần. Hình và tiếng của đoạn bị bỏ sẽ bị cắt khỏi video.'
    );
    const closeBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        'data-testid': 'xsc-close-btn',
        onClick: () => requestCloseDialog()
      },
      'Đóng'
    );
    const headEl = el(
      'div',
      { className: 'xuong-dialog-head xsc-head' },
      el('div', { className: 'xsc-head-text' }, titleEl, subtitleEl),
      closeBtn
    );

    const loadingPane = el(
      'div',
      { className: 'xsc-center-pane', role: 'status', 'data-testid': 'xsc-loading' },
      el('p', { className: 'xsc-loading-text' }, 'Đang mở phần chữ…')
    );

    const errorText = el('p', { className: 'xsc-error-text', role: 'alert', 'data-testid': 'xsc-load-error' });
    const retryLoadBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        'data-testid': 'xsc-retry-load-btn',
        onClick: () => void loadEditorData()
      },
      'Thử lại'
    );
    const errorPane = el(
      'div',
      { className: 'xsc-center-pane', hidden: true, 'data-testid': 'xsc-error-pane' },
      errorText,
      retryLoadBtn
    );

    // Khu video (trái trên máy tính, trên cùng ở điện thoại)
    const video = el('video', {
      className: 'xsc-video',
      controls: true,
      playsinline: true,
      preload: 'metadata',
      'data-testid': 'xsc-video'
    });
    const overlay = el('div', {
      className: 'xsc-video-overlay',
      'aria-hidden': 'true',
      'data-testid': 'xsc-video-overlay',
      hidden: true
    });
    const videoError = el('p', { className: 'xsc-video-error', role: 'alert', hidden: true });
    const videoStage = el('div', { className: 'xsc-video-stage' }, video, overlay);
    const videoNote = el(
      'p',
      { className: 'xsc-video-note' },
      'Đây là video gốc. Bấm ▶ ở từng dòng để nghe đúng đoạn đó.'
    );
    const videoCol = el('div', { className: 'xsc-video-col' }, videoStage, videoNote, videoError);

    // Khu danh sách đoạn (phải trên máy tính, dưới ở điện thoại)
    const suspectText = el('span', { className: 'xsc-suspect-text', 'data-testid': 'xsc-suspect-text' });
    const suspectNextBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        'data-testid': 'xsc-suspect-next-btn',
        onClick: () => {
          const suspects = [];
          for (const rec of state.rows) {
            if (isRowSuspectActive(rec)) suspects.push(rec.index);
          }
          if (!suspects.length) return;
          const next = suspects.find((i) => i > state.suspectCursor);
          const targetIdx = next !== undefined ? next : suspects[0];
          state.suspectCursor = targetIdx;
          const rec = state.rows[targetIdx];
          rec.dom.rowEl.scrollIntoView({
            block: 'nearest',
            behavior: prefersReducedMotion() ? 'auto' : 'smooth'
          });
          rec.dom.inputEl.focus();
        }
      },
      'Tới chỗ tiếp theo'
    );
    const suspectBar = el(
      'div',
      { className: 'xsc-suspect-bar', hidden: true, 'data-testid': 'xsc-suspect-bar' },
      suspectText,
      suspectNextBtn
    );

    const emptyListMsg = el('p', { className: 'lich-dang-empty', hidden: true }, 'Video này chưa có lời thoại.');
    const listEl = el('div', { className: 'xsc-list', 'data-testid': 'xsc-list' });
    const listScroll = el('div', { className: 'xsc-list-scroll' }, emptyListMsg, listEl);
    const listCol = el('div', { className: 'xsc-list-col' }, suspectBar, listScroll);

    const workspacePane = el(
      'div',
      { className: 'xsc-workspace', hidden: true, 'data-testid': 'xsc-workspace' },
      videoCol,
      listCol
    );

    // Chân hộp
    const footerError = el('p', {
      className: 'xsc-footer-alert xsc-footer-alert--loi',
      role: 'alert',
      hidden: true,
      'data-testid': 'xsc-footer-error'
    });
    const conflictMsg = el('p', { className: 'xsc-conflict-msg' });
    const conflictWarn = el('p', { className: 'xsc-conflict-warn' }, 'Các chỗ vừa sửa ở đây sẽ mất.');
    const reloadLatestBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        'data-testid': 'xsc-reload-latest-btn',
        onClick: () => void loadEditorData()
      },
      'Tải lại bản mới'
    );
    const conflictBox = el(
      'div',
      { className: 'xsc-conflict-box', role: 'alert', hidden: true, 'data-testid': 'xsc-conflict-box' },
      el('div', { className: 'xsc-conflict-text' }, conflictMsg, conflictWarn),
      reloadLatestBtn
    );

    const summaryText = el('span', { className: 'xsc-summary-text', 'data-testid': 'xsc-summary-text' }, 'Chưa sửa gì');
    const noSourceNote = el(
      'span',
      { className: 'xsc-no-source-note', hidden: true, 'data-testid': 'xsc-no-source-note' },
      'Không còn video gốc nên không dựng lại được.'
    );
    const secondaryBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        'data-testid': 'xsc-save-later-btn',
        onClick: () => void submitSave({ dungLai: false, triggerEl: secondaryBtn })
      },
      'Lưu, dựng sau'
    );
    const primaryBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        disabled: true,
        'data-testid': 'xsc-primary-btn',
        onClick: () => {
          const act = primaryBtn.dataset.action;
          if (act === 'save-only') void submitSave({ dungLai: false, triggerEl: primaryBtn });
          else if (act === 'save-build') void submitSave({ dungLai: true, triggerEl: primaryBtn });
          else if (act === 'rebuild') void submitRebuildOnly();
        }
      },
      'Lưu và dựng lại'
    );

    const footerPane = el(
      'div',
      { className: 'xsc-footer', hidden: true, 'data-testid': 'xsc-footer' },
      footerError,
      conflictBox,
      el(
        'div',
        { className: 'xsc-footer-row' },
        el('div', { className: 'xsc-footer-left' }, summaryText, noSourceNote),
        el('div', { className: 'xsc-footer-actions' }, secondaryBtn, primaryBtn)
      )
    );

    dialog.textContent = '';
    dialog.append(headEl, loadingPane, errorPane, workspacePane, footerPane);

    // 2. Hộp xác nhận con số / gỡ cảnh
    const confirmTitle = el('h2', { id: 'xuong-sua-chu-confirm-title', className: 'xuong-dialog-title' }, 'Con số đã đổi');
    const confirmCloseBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        onClick: () => confirmDialog.close()
      },
      'Đóng'
    );
    const confirmBody = el('div', { className: 'xuong-dialog-body xsc-confirm-body' });
    const confirmBackBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        'data-testid': 'xsc-confirm-back-btn',
        onClick: () => confirmDialog.close()
      },
      'Quay lại sửa'
    );
    const confirmOkBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        'data-testid': 'xsc-confirm-ok-btn'
      },
      'Đồng ý, lưu'
    );

    confirmDialog.textContent = '';
    confirmDialog.append(
      el('div', { className: 'xuong-dialog-head' }, confirmTitle, confirmCloseBtn),
      confirmBody,
      el('div', { className: 'xuong-dialog-foot' }, confirmBackBtn, confirmOkBtn)
    );

    // 3. Hộp xác nhận bỏ chỗ vừa sửa
    const discardTitle = el(
      'h2',
      { id: 'xuong-sua-chu-discard-title', className: 'xuong-dialog-title' },
      'Bỏ các chỗ vừa sửa?'
    );
    const discardBody = el(
      'div',
      { className: 'xuong-dialog-body' },
      el('p', { className: 'xuong-stop-message' }, 'Các chỗ sửa chưa lưu sẽ mất nếu bạn đóng bây giờ.')
    );
    const discardKeepBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        'data-testid': 'xsc-discard-keep-btn',
        onClick: () => discardDialog.close()
      },
      'Sửa tiếp'
    );
    const discardConfirmBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn xuong-btn-danger',
        'data-testid': 'xsc-discard-confirm-btn',
        onClick: () => {
          discardDialog.close();
          forceCloseDialog();
        }
      },
      'Bỏ, không lưu'
    );

    discardDialog.textContent = '';
    discardDialog.append(
      el('div', { className: 'xuong-dialog-head' }, discardTitle),
      discardBody,
      el('div', { className: 'xuong-dialog-foot' }, discardConfirmBtn, discardKeepBtn)
    );

    // Gắn sự kiện video
    video.addEventListener('loadedmetadata', () => {
      if (state.pendingSeek !== null) {
        const target = state.pendingSeek;
        const autoPlay = state.pendingAutoPlay;
        state.pendingSeek = null;
        state.pendingAutoPlay = false;
        try {
          video.currentTime = target;
        } catch {
          // ignore
        }
        if (autoPlay) startVideoPlay();
      }
    });
    video.addEventListener('error', () => {
      if (!video.getAttribute('src')) return;
      videoError.textContent = 'Không phát được video gốc này.';
      videoError.hidden = false;
    });
    video.addEventListener('play', () => {
      if (state.startingClipPlay) {
        state.startingClipPlay = false;
      } else {
        state.clipPlay = null;
        skipDroppedIfNeeded(video.currentTime);
      }
      startPlaybackMonitor();
    });
    video.addEventListener('timeupdate', handlePlaybackTick);
    video.addEventListener('pause', () => {
      stopPlaybackMonitor();
    });
    video.addEventListener('ended', () => {
      state.clipPlay = null;
      state.startingClipPlay = false;
      stopPlaybackMonitor();
    });

    // Gắn sự kiện đóng hộp chính (chống Chromium bỏ qua cancel khi bấm Esc nhiều lần)
    dialog.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (!dialog.open || confirmDialog.open || discardDialog.open) return;
      event.preventDefault();
      event.stopPropagation();
      requestCloseDialog();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape') return;
      if (!dialog.open || confirmDialog.open || discardDialog.open) return;
      if (dialog.contains(event.target)) return;
      event.preventDefault();
      requestCloseDialog();
    });
    dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      requestCloseDialog();
    });
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) {
        requestCloseDialog();
      }
    });
    dialog.addEventListener('close', () => {
      const intentional = state.closingIntentionally;
      state.closingIntentionally = false;
      if (!intentional && (state.saving || hasUnsavedChanges())) {
        const hadConfirm = confirmDialog.open;
        const hadDiscard = discardDialog.open;
        const prevDiscardFocus = state.discardReturnFocus;
        const prevConfirmFocus = state.confirmReturnFocus;
        if (hadDiscard) discardDialog.close();
        if (hadConfirm) confirmDialog.close();
        if (!dialog.open) {
          dialog.showModal();
        }
        if (hadConfirm) {
          state.confirmReturnFocus = prevConfirmFocus;
          confirmDialog.showModal();
        } else if (!state.saving && hasUnsavedChanges()) {
          state.discardReturnFocus =
            prevDiscardFocus && prevDiscardFocus.isConnected && dialog.contains(prevDiscardFocus)
              ? prevDiscardFocus
              : document.activeElement;
          discardDialog.showModal();
          dom.discardKeepBtn.focus();
        }
        return;
      }

      state.openSeq += 1;
      if (state.openAbort) {
        try {
          state.openAbort.abort();
        } catch {
          // ignore
        }
        state.openAbort = null;
      }
      stopAndClearVideo();
      state.loaded = false;
      state.rows = [];
      state.saving = false;
      state.savingAction = null;
      syncBeforeUnload();
      const trigger = state.triggerEl;
      state.triggerEl = null;
      state.job = null;
      state.onChanged = null;
      if (trigger && trigger.isConnected && !trigger.hidden && typeof trigger.focus === 'function') {
        trigger.focus();
      }
    });

    // Giữ ô đang gõ trong vùng thấy được khi bàn phím ảo làm thu hẹp chiều cao màn hình
    const keepFocusedRowVisible = () => {
      if (!dialog.open || !isUserTypingInList()) return;
      const row = document.activeElement?.closest?.('.xsc-row');
      if (row && typeof row.scrollIntoView === 'function') {
        row.scrollIntoView({ block: 'nearest', behavior: 'auto' });
      }
    };
    window.addEventListener('resize', keepFocusedRowVisible);
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', keepFocusedRowVisible);
    }

    // Hộp xác nhận con số
    confirmDialog.addEventListener('click', (event) => {
      if (event.target === confirmDialog) confirmDialog.close();
    });
    confirmDialog.addEventListener('close', () => {
      if (confirmDialog.open) return;
      const target = state.confirmReturnFocus;
      state.confirmReturnFocus = null;
      if (
        !state.saving &&
        dialog.open &&
        target &&
        target.isConnected &&
        !target.disabled &&
        !target.hidden &&
        typeof target.focus === 'function'
      ) {
        target.focus();
      }
    });

    // Hộp xác nhận bỏ chỗ vừa sửa
    discardDialog.addEventListener('click', (event) => {
      if (event.target === discardDialog) discardDialog.close();
    });
    discardDialog.addEventListener('close', () => {
      if (discardDialog.open) return;
      const target = state.discardReturnFocus;
      state.discardReturnFocus = null;
      if (dialog.open) {
        if (
          target &&
          target.isConnected &&
          dialog.contains(target) &&
          !target.disabled &&
          typeof target.focus === 'function'
        ) {
          target.focus();
        } else if (dom.closeBtn && !dom.closeBtn.disabled) {
          dom.closeBtn.focus();
        }
      }
    });

    dom = {
      dialog,
      titleEl,
      closeBtn,
      loadingPane,
      errorPane,
      errorText,
      workspacePane,
      video,
      overlay,
      videoError,
      suspectBar,
      suspectText,
      suspectNextBtn,
      emptyListMsg,
      listEl,
      footerPane,
      footerError,
      conflictBox,
      conflictMsg,
      summaryText,
      noSourceNote,
      secondaryBtn,
      primaryBtn,
      confirmDialog,
      confirmTitle,
      confirmBody,
      confirmOkBtn,
      discardDialog,
      discardKeepBtn
    };

    state.initialized = true;
    return true;
  }

  function open({ job, trigger, onChanged } = {}) {
    if (!job || !job.id) return;
    if (!ensureDom()) return;

    state.closingIntentionally = false;
    state.job = job;
    state.triggerEl = trigger || document.activeElement;
    state.onChanged = typeof onChanged === 'function' ? onChanged : null;

    dom.titleEl.textContent = `Sửa chữ: ${job.ten || 'Video'}`;
    if (!dom.dialog.open) {
      dom.dialog.showModal();
    }

    void loadEditorData();
  }

  window.XuongSuaChu = { open };
})();
