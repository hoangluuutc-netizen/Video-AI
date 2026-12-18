(function () {
  'use strict';

  const STORAGE_STYLE_KEY = 'xuong:phong_cach';
  const VALID_EXT_RE = /\.(mp4|mov|m4v)$/i;
  const POLL_FAST_MS = 3000;
  const POLL_SLOW_MS = 15000;
  const POLL_TIMEOUT_MS = 8000;
  const DONE_UPLOAD_HIDE_MS = 4000;
  const XONG_INITIAL_LIMIT = 5;
  const IDLE_WARN_MS = 20000; // máy dựng cần ~10 giây để khởi động, báo sớm hơn là báo nhầm

  const GROUP_ORDER = [
    { key: 'dang-lam', label: 'Đang làm' },
    { key: 'can-xem', label: 'Cần xem' },
    { key: 'xong', label: 'Xong' },
    { key: 'loi', label: 'Lỗi' }
  ];

  const state = {
    styles: [],
    products: [],
    productNames: new Map(),
    selectedStyle: '',
    selectedProduct: '',
    uploadQueue: [],
    uploadSeq: 0,
    activeUploadId: null,
    beforeUnloadBound: false,
    warnings: [],
    warningSeq: 0,
    jobs: [],
    jobsData: null,
    hasLoadedJobsOnce: false,
    idleSince: 0,
    xongExpanded: false,
    knownJobStates: new Map(),
    uploadedJobIds: new Set(),
    newlyFinishedIds: new Set(),
    stoppingIds: new Set(),
    busyActions: new Map(), // key: `${id}:${action}` -> boolean
    jobErrors: new Map(),   // key: id -> string
    jobCards: new Map(),    // key: id -> CardRecord
    pollTimer: null,
    pollInFlight: false,
    pollPendingImmediate: false,
    elapsedTimer: null,
    videoTriggerEl: null,
    stopTriggerEl: null,
    stopTargetJob: null
  };

  let els = {};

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

  function safeStorageGet(key) {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function safeStorageSet(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch {
      // Bỏ qua khi trình duyệt chặn bộ nhớ cục bộ
    }
  }

  function formatBytes(bytes) {
    const n = Number(bytes);
    if (!Number.isFinite(n) || n < 0) return '0 B';
    if (n < 1024) return `${Math.round(n)} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1).replace('.', ',')} KB`;
    if (n < 1024 * 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1).replace('.', ',')} MB`;
    return `${(n / (1024 * 1024 * 1024)).toFixed(2).replace('.', ',')} GB`;
  }

  function formatElapsed(batDau) {
    if (!batDau) return '';
    const startMs = Date.parse(batDau);
    if (!Number.isFinite(startMs)) return '';
    const totalSec = Math.max(0, Math.floor((Date.now() - startMs) / 1000));
    if (totalSec < 60) return `Đã chạy ${totalSec} giây`;
    const totalMin = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    if (totalMin < 60) return `Đã chạy ${totalMin} phút ${secs} giây`;
    const hrs = Math.floor(totalMin / 60);
    const mins = totalMin % 60;
    return `Đã chạy ${hrs} giờ ${mins} phút ${secs} giây`;
  }

  function formatDuration(giay) {
    const n = Number(giay);
    if (!Number.isFinite(n) || n <= 0) return '';
    const secs = Math.round(n);
    if (secs < 60) return `Dựng mất ${Math.max(1, secs)} giây`;
    if (secs < 3600) return `Dựng mất ${Math.round(secs / 60)} phút`;
    const hrs = Math.floor(secs / 3600);
    const mins = Math.round((secs % 3600) / 60);
    if (mins >= 60) return `Dựng mất ${hrs + 1} giờ`;
    if (mins === 0) return `Dựng mất ${hrs} giờ`;
    return `Dựng mất ${hrs} giờ ${mins} phút`;
  }

  function announcePolite(message) {
    if (!els.liveRegion || !message) return;
    els.liveRegion.textContent = '';
    setTimeout(() => {
      if (els.liveRegion) els.liveRegion.textContent = message;
    }, 30);
  }

  async function postJson(url, body) {
    const response = await fetch(url, {
      method: 'POST',
      cache: 'no-store',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body ?? {})
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    return { ok: response.ok && payload?.ok === true, status: response.status, payload };
  }

  // ==================== HỘP THOẠI XEM VIDEO & XÁC NHẬN DỪNG ====================

  function openVideoDialog(title, src, triggerEl) {
    if (!els.videoDialog || !els.videoPlayer) return;
    state.videoTriggerEl = triggerEl || document.activeElement;
    els.videoDialogTitle.textContent = title || 'Xem video';
    els.videoError.hidden = true;
    els.videoError.textContent = '';
    els.videoPlayer.src = src;
    if (!els.videoDialog.open) els.videoDialog.showModal();
  }

  function stopVideoPlayer() {
    if (!els.videoPlayer) return;
    try {
      els.videoPlayer.pause();
    } catch {
      // ignore
    }
    els.videoPlayer.removeAttribute('src');
    els.videoPlayer.load();
  }

  function openStopDialog(job, triggerEl) {
    if (!els.stopDialog) return;
    state.stopTriggerEl = triggerEl || document.activeElement;
    state.stopTargetJob = job;
    els.stopMessage.textContent = `Dừng dựng “${job.ten}”? Video gốc vẫn còn nguyên. Khi nào muốn dựng, bấm Chạy lại, máy làm lại từ đầu.`;
    if (!els.stopDialog.open) els.stopDialog.showModal();
  }

  function bindDialogs() {
    els.videoPlayer.addEventListener('error', () => {
      if (!els.videoPlayer.getAttribute('src')) return;
      els.videoError.textContent = 'Không phát được video này.';
      els.videoError.hidden = false;
    });

    els.videoClose.addEventListener('click', () => els.videoDialog.close());
    els.videoDialog.addEventListener('click', (event) => {
      if (event.target === els.videoDialog) els.videoDialog.close();
    });
    els.videoDialog.addEventListener('close', () => {
      stopVideoPlayer();
      const trigger = state.videoTriggerEl;
      state.videoTriggerEl = null;
      if (trigger && trigger.isConnected && typeof trigger.focus === 'function') {
        trigger.focus();
      }
    });

    els.stopClose.addEventListener('click', () => els.stopDialog.close());
    els.stopCancel.addEventListener('click', () => els.stopDialog.close());
    els.stopDialog.addEventListener('click', (event) => {
      if (event.target === els.stopDialog) els.stopDialog.close();
    });
    els.stopConfirm.addEventListener('click', () => {
      const target = state.stopTargetJob;
      state.stopTargetJob = null;
      els.stopDialog.close();
      if (target) void executeStopJob(target);
    });
    els.stopDialog.addEventListener('close', () => {
      state.stopTargetJob = null;
      const trigger = state.stopTriggerEl;
      state.stopTriggerEl = null;
      if (trigger && trigger.isConnected && typeof trigger.focus === 'function') {
        trigger.focus();
      }
    });
  }

  // ==================== BƯỚC 1 & 2: LỰA CHỌN PHONG CÁCH & SẢN PHẨM ====================

  function syncSelectedStyleCards() {
    const cards = els.styleList.querySelectorAll('.xuong-style-card');
    for (const card of cards) {
      const ma = card.dataset.styleMa || '';
      const selected = ma === state.selectedStyle;
      card.classList.toggle('is-selected', selected);
      const radio = card.querySelector('input[type="radio"]');
      if (radio) radio.checked = selected;
    }
  }

  function renderChoices() {
    els.styleList.textContent = '';

    if (!state.styles.length) {
      els.styleList.appendChild(
        el('p', { className: 'lich-dang-empty' }, 'Chưa có phong cách dựng nào trong xưởng.')
      );
    } else {
      for (const style of state.styles) {
        const radioId = `xuong-style-${style.ma}`;
        const radio = el('input', {
          id: radioId,
          className: 'xuong-style-radio',
          type: 'radio',
          name: 'xuong-phong-cach',
          value: style.ma,
          checked: style.ma === state.selectedStyle,
          onChange: () => {
            if (!radio.checked) return;
            state.selectedStyle = style.ma;
            safeStorageSet(STORAGE_STYLE_KEY, style.ma);
            syncSelectedStyleCards();
          }
        });

        const label = el(
          'label',
          { className: 'xuong-style-label', htmlFor: radioId },
          radio,
          el(
            'span',
            { className: 'xuong-style-info' },
            el('span', { className: 'xuong-style-name' }, style.ten || style.ma),
            el('span', { className: 'xuong-style-desc' }, style.mo_ta || '')
          )
        );

        let sampleActions = null;
        if (style.co_mau) {
          sampleActions = el(
            'div',
            { className: 'xuong-style-actions' },
            el(
              'button',
              {
                type: 'button',
                className: 'lich-dang-btn lich-dang-btn--phu',
                'data-testid': `xuong-xem-mau-${style.ma}`,
                onClick: (event) => {
                  openVideoDialog(
                    `Video mẫu — ${style.ten || style.ma}`,
                    `/api/xuong/mau?phong_cach=${encodeURIComponent(style.ma)}`,
                    event.currentTarget
                  );
                }
              },
              'Xem mẫu'
            )
          );
        }

        const card = el(
          'div',
          {
            className: `xuong-style-card${style.ma === state.selectedStyle ? ' is-selected' : ''}`,
            dataset: { styleMa: style.ma },
            'data-testid': `xuong-style-card-${style.ma}`
          },
          label,
          sampleActions
        );
        els.styleList.appendChild(card);
      }
    }

    // Bước 2 — Sản phẩm (ẩn nếu không có sản phẩm nào)
    els.productSelect.textContent = '';
    els.productSelect.appendChild(el('option', { value: '' }, 'Không chọn'));
    for (const prod of state.products) {
      els.productSelect.appendChild(el('option', { value: prod.ma }, prod.ten || prod.ma));
    }
    const validProduct = state.products.some((p) => p.ma === state.selectedProduct);
    state.selectedProduct = validProduct ? state.selectedProduct : '';
    els.productSelect.value = state.selectedProduct;
    els.stepProduct.hidden = state.products.length === 0;

    // Cập nhật tên sản phẩm trên các thẻ việc đã vẽ (nếu danh sách việc tải xong trước)
    for (const job of state.jobs) {
      const record = state.jobCards.get(job.id);
      if (record) updateJobMetaText(record, job);
    }
  }

  async function loadChoices() {
    els.choicesError.hidden = true;
    els.choicesError.textContent = '';
    try {
      const response = await fetch('/api/xuong/lua-chon', { cache: 'no-store' });
      if (!response.ok) throw new Error('Không tải được danh sách phong cách từ xưởng.');
      const data = await response.json();
      const styles = Array.isArray(data?.phong_cach) ? data.phong_cach : [];
      const products = Array.isArray(data?.san_pham) ? data.san_pham : [];

      state.styles = styles;
      state.products = products;
      state.productNames = new Map(products.map((p) => [p.ma, p.ten]));
      els.productNote.textContent = typeof data?.ghi_chu_san_pham === 'string' ? data.ghi_chu_san_pham : '';

      const saved = safeStorageGet(STORAGE_STYLE_KEY);
      if (saved && styles.some((s) => s.ma === saved)) {
        state.selectedStyle = saved;
      } else {
        const def = styles.find((s) => s.mac_dinh) || styles[0];
        state.selectedStyle = def ? def.ma : '';
      }

      renderChoices();
    } catch (error) {
      els.choicesError.textContent = '';
      els.choicesError.appendChild(
        el('span', null, error?.message || 'Không tải được danh sách phong cách từ xưởng.')
      );
      els.choicesError.appendChild(
        el(
          'button',
          {
            type: 'button',
            className: 'lich-dang-btn',
            onClick: () => void loadChoices()
          },
          'Thử lại'
        )
      );
      els.choicesError.hidden = false;
    }
  }

  // ==================== BƯỚC 3: THẢ VIDEO & HÀNG ĐỢI GỬI XHR ====================

  function hasActiveUploads() {
    return state.uploadQueue.some(
      (item) => item.status === 'waiting' || item.status === 'uploading' || item.status === 'checking'
    );
  }

  function onBeforeUnload(event) {
    if (!hasActiveUploads()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  function syncBeforeUnload() {
    if (hasActiveUploads()) {
      if (!state.beforeUnloadBound) {
        window.addEventListener('beforeunload', onBeforeUnload);
        state.beforeUnloadBound = true;
      }
    } else if (state.beforeUnloadBound) {
      window.removeEventListener('beforeunload', onBeforeUnload);
      state.beforeUnloadBound = false;
    }
  }

  function addPersistentWarning(fileName, text) {
    if (!text) return;
    const id = ++state.warningSeq;
    const row = el(
      'div',
      { className: 'xuong-warning-item', role: 'status', 'data-testid': `xuong-warning-${id}` },
      el(
        'span',
        null,
        fileName ? el('strong', null, `${fileName}: `) : null,
        text
      ),
      el(
        'button',
        {
          type: 'button',
          className: 'xuong-warning-close',
          'aria-label': 'Đóng cảnh báo',
          onClick: () => {
            state.warnings = state.warnings.filter((w) => w.id !== id);
            row.remove();
            els.uploadWarnings.hidden = state.warnings.length === 0;
          }
        },
        '×'
      )
    );
    state.warnings.push({ id, el: row });
    els.uploadWarnings.appendChild(row);
    els.uploadWarnings.hidden = false;
  }

  function syncUploadListVisibility() {
    els.uploadList.hidden = state.uploadQueue.length === 0;
    syncBeforeUnload();
  }

  function createUploadRowDom(item) {
    const nameEl = el('span', { className: 'xuong-upload-name', title: item.file.name }, item.file.name);
    const sizeEl = el('span', { className: 'xuong-upload-size' }, formatBytes(item.file.size));
    const cancelBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        onClick: () => cancelUploadItem(item)
      },
      'Hủy'
    );
    const retryBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        onClick: () => retryUploadItem(item)
      },
      'Gửi lại'
    );
    const dismissBtn = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--phu',
        hidden: true,
        'aria-label': 'Đóng dòng này',
        onClick: () => removeUploadItem(item)
      },
      '×'
    );
    const progressEl = el('progress', { className: 'xuong-upload-progress', max: '100', value: '0' });
    const statusEl = el('div', { className: 'xuong-upload-status' }, 'Đang chờ gửi');

    const row = el(
      'div',
      {
        className: 'xuong-upload-row',
        'data-testid': `xuong-upload-row-${item.id}`
      },
      el(
        'div',
        { className: 'xuong-upload-top' },
        el('div', { className: 'xuong-upload-meta' }, nameEl, sizeEl),
        el('div', { className: 'xuong-upload-actions' }, cancelBtn, retryBtn, dismissBtn)
      ),
      progressEl,
      statusEl
    );

    item.dom = { row, progressEl, statusEl, cancelBtn, retryBtn, dismissBtn };
    els.uploadList.appendChild(row);
    updateUploadRowDom(item);
    syncUploadListVisibility();
  }

  function updateUploadRowDom(item) {
    if (!item.dom) return;
    const { row, progressEl, statusEl, cancelBtn, retryBtn, dismissBtn } = item.dom;

    row.classList.toggle('is-error', item.status === 'error' || item.status === 'invalid');
    row.classList.toggle('is-done', item.status === 'done');

    if (item.status === 'waiting') {
      progressEl.hidden = false;
      progressEl.value = 0;
      statusEl.textContent = 'Đang chờ gửi';
      cancelBtn.hidden = false;
      retryBtn.hidden = true;
      dismissBtn.hidden = true;
    } else if (item.status === 'uploading') {
      progressEl.hidden = false;
      progressEl.value = item.percent;
      statusEl.textContent = `Đang chép vào xưởng ${item.percent}%`;
      cancelBtn.hidden = false;
      retryBtn.hidden = true;
      dismissBtn.hidden = true;
    } else if (item.status === 'checking') {
      progressEl.hidden = false;
      progressEl.value = 100;
      statusEl.textContent = 'Đang kiểm tra video…';
      cancelBtn.hidden = true; // xưởng đã nhận đủ tệp, hủy lúc này không còn tác dụng
      retryBtn.hidden = true;
      dismissBtn.hidden = true;
    } else if (item.status === 'done') {
      progressEl.hidden = false;
      progressEl.value = 100;
      statusEl.textContent = 'Đã nhận';
      cancelBtn.hidden = true;
      retryBtn.hidden = true;
      dismissBtn.hidden = true;
    } else if (item.status === 'invalid') {
      progressEl.hidden = true;
      statusEl.textContent = item.errorText;
      cancelBtn.hidden = true;
      retryBtn.hidden = true;
      dismissBtn.hidden = false;
    } else if (item.status === 'error') {
      progressEl.hidden = true;
      statusEl.textContent = item.errorText;
      cancelBtn.hidden = true;
      retryBtn.hidden = true === item.canRetry ? false : true;
      dismissBtn.hidden = false;
    }
  }

  function removeUploadItem(item) {
    if (item.hideTimer) {
      clearTimeout(item.hideTimer);
      item.hideTimer = null;
    }
    state.uploadQueue = state.uploadQueue.filter((x) => x.id !== item.id);
    if (item.dom?.row) item.dom.row.remove();
    syncUploadListVisibility();
  }

  function cancelUploadItem(item) {
    if (item.status === 'uploading' || item.status === 'checking') {
      item.cancelled = true;
      try {
        item.xhr?.abort();
      } catch {
        // ignore
      }
      if (state.activeUploadId === item.id) {
        state.activeUploadId = null;
      }
      removeUploadItem(item);
      pumpUploadQueue();
      return;
    }
    removeUploadItem(item);
  }

  function retryUploadItem(item) {
    item.status = 'waiting';
    item.percent = 0;
    item.errorText = '';
    item.cancelled = false;
    item.xhr = null;
    updateUploadRowDom(item);
    syncBeforeUnload();
    pumpUploadQueue();
  }

  function enqueueFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;

    // Chốt phong cách + sản phẩm + tùy chọn chờ sửa tại đúng thời điểm thả/chọn
    const snapshotStyle = state.selectedStyle;
    const snapshotProduct = state.selectedProduct;
    const snapshotChoSua = Boolean(els.choSuaCheckbox?.checked);

    for (const file of files) {
      const id = ++state.uploadSeq;
      const isValidExt = VALID_EXT_RE.test(file.name || '');

      if (!isValidExt) {
        const item = {
          id,
          file,
          phong_cach: snapshotStyle,
          san_pham: snapshotProduct,
          cho_sua: snapshotChoSua,
          status: 'invalid',
          percent: 0,
          canRetry: false,
          errorText: `“${file.name}” không phải video MP4, MOV hay M4V.`,
          xhr: null,
          cancelled: false,
          hideTimer: null,
          dom: null
        };
        state.uploadQueue.push(item);
        createUploadRowDom(item);
        continue;
      }

      if (!snapshotStyle) {
        const item = {
          id,
          file,
          phong_cach: snapshotStyle,
          san_pham: snapshotProduct,
          cho_sua: snapshotChoSua,
          status: 'error',
          percent: 0,
          canRetry: false,
          errorText: 'Không nhận được: Hãy chọn một phong cách trước khi thả video.',
          xhr: null,
          cancelled: false,
          hideTimer: null,
          dom: null
        };
        state.uploadQueue.push(item);
        createUploadRowDom(item);
        continue;
      }

      const item = {
        id,
        file,
        phong_cach: snapshotStyle,
        san_pham: snapshotProduct,
        cho_sua: snapshotChoSua,
        status: 'waiting',
        percent: 0,
        canRetry: true,
        errorText: '',
        xhr: null,
        cancelled: false,
        hideTimer: null,
        dom: null
      };
      state.uploadQueue.push(item);
      createUploadRowDom(item);
    }

    syncBeforeUnload();
    pumpUploadQueue();
  }

  function pumpUploadQueue() {
    if (state.activeUploadId !== null) return;
    const next = state.uploadQueue.find((item) => item.status === 'waiting');
    if (!next) {
      syncBeforeUnload();
      return;
    }

    state.activeUploadId = next.id;
    next.status = 'uploading';
    next.percent = 0;
    updateUploadRowDom(next);
    syncBeforeUnload();

    const params = new URLSearchParams();
    params.set('ten', next.file.name);
    params.set('phong_cach', next.phong_cach);
    if (next.san_pham) params.set('san_pham', next.san_pham);
    if (next.cho_sua) params.set('cho_sua', '1');

    const xhr = new XMLHttpRequest();
    next.xhr = xhr;

    xhr.open('POST', `/api/xuong/tai-len?${params.toString()}`, true);
    xhr.setRequestHeader('Content-Type', 'application/octet-stream');

    xhr.upload.addEventListener('progress', (event) => {
      if (next.cancelled) return;
      if (event.lengthComputable && event.total > 0) {
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
        next.percent = pct;
        if (pct >= 100) {
          next.status = 'checking';
        } else {
          next.status = 'uploading';
        }
        updateUploadRowDom(next);
      }
    });

    xhr.upload.addEventListener('load', () => {
      if (next.cancelled) return;
      if (next.status === 'uploading') {
        next.percent = 100;
        next.status = 'checking';
        updateUploadRowDom(next);
      }
    });

    const finishAndNext = () => {
      next.xhr = null;
      if (state.activeUploadId === next.id) {
        state.activeUploadId = null;
      }
      syncBeforeUnload();
      pumpUploadQueue();
    };

    xhr.addEventListener('load', () => {
      if (next.cancelled) return;
      let payload = null;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        payload = null;
      }

      if (xhr.status >= 200 && xhr.status < 300 && payload && payload.ok === true) {
        next.status = 'done';
        next.percent = 100;
        updateUploadRowDom(next);
        if (payload.id) state.uploadedJobIds.add(String(payload.id));

        if (Array.isArray(payload.canh_bao)) {
          for (const warn of payload.canh_bao) {
            if (typeof warn === 'string' && warn.trim()) {
              addPersistentWarning(payload.ten || next.file.name, warn.trim());
            }
          }
        }
        if (typeof payload.thong_diep === 'string' && payload.thong_diep.trim()) {
          addPersistentWarning(payload.ten || next.file.name, payload.thong_diep.trim());
        }

        next.hideTimer = setTimeout(() => {
          removeUploadItem(next);
        }, DONE_UPLOAD_HIDE_MS);

        void pollJobs({ immediate: true });
      } else {
        const serverMsg =
          (typeof payload?.output === 'string' && payload.output.trim()) ||
          'Máy chủ không nhận được tệp này.';
        next.status = 'error';
        next.canRetry = true;
        next.errorText = `Không nhận được: ${serverMsg}`;
        updateUploadRowDom(next);
      }

      finishAndNext();
    });

    xhr.addEventListener('error', () => {
      if (next.cancelled) return;
      next.status = 'error';
      next.canRetry = true;
      next.errorText = 'Mất kết nối với xưởng. Kiểm tra cửa sổ Dashboard còn mở không rồi bấm Gửi lại.';
      updateUploadRowDom(next);
      finishAndNext();
    });

    xhr.addEventListener('abort', () => {
      if (state.activeUploadId === next.id) {
        state.activeUploadId = null;
      }
      syncBeforeUnload();
      pumpUploadQueue();
    });

    xhr.send(next.file);
  }

  function bindDropzone() {
    els.productSelect.addEventListener('change', () => {
      state.selectedProduct = els.productSelect.value;
    });

    els.fileInput.addEventListener('change', () => {
      if (els.fileInput.files && els.fileInput.files.length) {
        enqueueFiles(els.fileInput.files);
      }
      els.fileInput.value = '';
    });

    // Chặn trình duyệt mở tệp khi thả ra ngoài vùng thả
    window.addEventListener('dragover', (event) => {
      event.preventDefault();
    });
    window.addEventListener('drop', (event) => {
      event.preventDefault();
    });

    let dragDepth = 0;
    els.dropzone.addEventListener('dragenter', (event) => {
      event.preventDefault();
      dragDepth += 1;
      els.dropzone.classList.add('is-dragover');
    });
    els.dropzone.addEventListener('dragover', (event) => {
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy';
      els.dropzone.classList.add('is-dragover');
    });
    els.dropzone.addEventListener('dragleave', () => {
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) els.dropzone.classList.remove('is-dragover');
    });
    els.dropzone.addEventListener('drop', (event) => {
      event.preventDefault();
      event.stopPropagation();
      dragDepth = 0;
      els.dropzone.classList.remove('is-dragover');
      if (event.dataTransfer?.files?.length) {
        enqueueFiles(event.dataTransfer.files);
      }
    });
  }

  // ==================== DANH SÁCH VIỆC (CẬP NHẬT TẠI CHỖ THEO ID) ====================

  function actionKey(id, action) {
    return `${id}:${action}`;
  }

  function setJobError(id, message) {
    if (message) state.jobErrors.set(id, message);
    else state.jobErrors.delete(id);
    const record = state.jobCards.get(id);
    if (record) {
      record.errorEl.textContent = message || '';
      record.errorEl.hidden = !message;
    }
  }

  async function executeStopJob(job) {
    const key = actionKey(job.id, 'dung');
    if (state.busyActions.get(key)) return;
    state.busyActions.set(key, true);
    state.stoppingIds.add(job.id);
    setJobError(job.id, '');
    const record = state.jobCards.get(job.id);
    if (record) {
      record.buttons.dung.disabled = true;
      record.buttons.dung.textContent = 'Đang dừng…';
    }

    try {
      const res = await postJson('/api/xuong/dung', { id: job.id });
      if (!res.ok) {
        setJobError(job.id, res.payload?.output || 'Chưa dừng được việc này.');
      } else {
        await pollJobs({ immediate: true });
      }
    } catch {
      setJobError(job.id, 'Mất kết nối với xưởng, chưa gửi được lệnh dừng.');
    } finally {
      state.busyActions.delete(key);
      state.stoppingIds.delete(job.id);
      const current = state.jobCards.get(job.id);
      if (current) {
        current.buttons.dung.disabled = false;
        current.buttons.dung.textContent = 'Dừng';
      }
    }
  }

  async function executeSimpleJobAction(job, actionName, endpoint, body, btnEl, fallbackError) {
    const key = actionKey(job.id, actionName);
    if (state.busyActions.get(key)) return;
    state.busyActions.set(key, true);
    setJobError(job.id, '');
    btnEl.disabled = true;

    try {
      const res = await postJson(endpoint, body);
      if (!res.ok) {
        setJobError(job.id, res.payload?.thong_diep || res.payload?.output || fallbackError);
      } else if (actionName === 'lai' || actionName === 'dung-lai') {
        await pollJobs({ immediate: true });
      }
    } catch {
      setJobError(job.id, 'Mất kết nối với xưởng, hãy thử lại sau ít giây.');
    } finally {
      state.busyActions.delete(key);
      if (btnEl.isConnected) btnEl.disabled = false;
    }
  }

  function updateJobMetaText(record, job) {
    const parts = [];
    if (job.phong_cach_ten) parts.push(job.phong_cach_ten);
    if (job.san_pham && state.productNames.has(job.san_pham)) {
      parts.push(state.productNames.get(job.san_pham));
    }
    const nextMeta = parts.join(' · ');
    if (record.metaTextEl.textContent !== nextMeta) {
      record.metaTextEl.textContent = nextMeta;
    }
    record.metaTextEl.hidden = !nextMeta;
  }

  function updateJobTimeText(record, job) {
    let text = '';
    if (job.nhom === 'dang-lam' && job.tinh_trang !== 'cho' && job.bat_dau) {
      text = formatElapsed(job.bat_dau);
    } else if (job.nhom === 'xong' && job.giay > 0) {
      text = formatDuration(job.giay);
    }
    if (record.timeEl.textContent !== text) {
      record.timeEl.textContent = text;
    }
    record.timeEl.hidden = !text;
  }

  function createJobCard(job) {
    const imgEl = el('img', {
      alt: '',
      hidden: true
    });
    const placeholderEl = el('span', { className: 'xuong-job-thumb-empty', 'aria-hidden': 'true' }, '🎬');
    const thumbEl = el('div', { className: 'xuong-job-thumb' }, imgEl, placeholderEl);

    const record = {
      id: job.id,
      job,
      thumbSrc: '',
      thumbBroken: false,
      warningsKey: '',
      el: null,
      imgEl,
      placeholderEl,
      titleEl: null,
      newBadgeEl: null,
      metaTextEl: null,
      statusEl: null,
      timeEl: null,
      pendingEditEl: null,
      msgEl: null,
      warningsEl: null,
      errorEl: null,
      actionsEl: null,
      buttons: null
    };

    imgEl.addEventListener('error', () => {
      record.thumbBroken = true;
      imgEl.hidden = true;
      placeholderEl.hidden = false;
    });
    imgEl.addEventListener('load', () => {
      if (!record.thumbSrc) return;
      record.thumbBroken = false;
      imgEl.hidden = false;
      placeholderEl.hidden = true;
    });

    record.titleEl = el('span', { className: 'xuong-job-name' });
    record.newBadgeEl = el('span', { className: 'xuong-badge-moi', hidden: true }, 'Mới');
    record.statusEl = el('span', { className: 'xuong-status-pill' });
    record.metaTextEl = el('span', { className: 'xuong-job-meta-text' });
    record.timeEl = el('span', { className: 'xuong-job-time' });
    record.pendingEditEl = el('p', {
      className: 'xuong-job-pending-edit',
      'data-testid': 'xuong-badge-cho-dung',
      hidden: true
    });
    record.msgEl = el('p', { className: 'xuong-job-msg', hidden: true });
    record.warningsEl = el('div', { className: 'xuong-job-warnings', hidden: true });
    record.errorEl = el('p', { className: 'xuong-job-error', role: 'alert', hidden: true });

    const btnDuyet = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        hidden: true,
        onClick: () => {
          window.dispatchEvent(new CustomEvent('lich-dang:mo', { detail: { slug: record.job.slug } }));
        }
      },
      'Duyệt và đặt lịch'
    );

    const btnSuaChu = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        onClick: (event) => {
          if (window.XuongSuaChu && typeof window.XuongSuaChu.open === 'function') {
            window.XuongSuaChu.open({
              job: record.job,
              trigger: event.currentTarget,
              onChanged: () => {
                void pollJobs({ immediate: true });
              }
            });
          }
        }
      },
      'Sửa chữ'
    );

    const btnDungLuon = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        hidden: true,
        onClick: () => {
          void executeSimpleJobAction(
            record.job,
            'dung-lai',
            '/api/xuong/dung-lai',
            { id: record.job.id },
            btnDungLuon,
            'Không gửi được lệnh dựng video.'
          );
        }
      },
      'Dựng luôn'
    );

    const btnDungLai = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        hidden: true,
        onClick: () => {
          void executeSimpleJobAction(
            record.job,
            'dung-lai',
            '/api/xuong/dung-lai',
            { id: record.job.id },
            btnDungLai,
            'Không gửi được lệnh dựng lại video.'
          );
        }
      },
      'Dựng lại'
    );

    const btnXem = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        onClick: (event) => {
          openVideoDialog(
            record.job.ten || 'Xem video',
            `/api/xuong/video?slug=${encodeURIComponent(record.job.slug)}`,
            event.currentTarget
          );
        }
      },
      'Xem video'
    );

    const btnMo = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        onClick: () => {
          void executeSimpleJobAction(
            record.job,
            'mo',
            '/api/xuong/mo',
            { slug: record.job.slug },
            btnMo,
            'Không mở được thư mục chứa video.'
          );
        }
      },
      'Mở thư mục'
    );

    const btnDung = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn xuong-btn-danger',
        hidden: true,
        onClick: (event) => {
          openStopDialog(record.job, event.currentTarget);
        }
      },
      'Dừng'
    );

    const btnChayTiep = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn lich-dang-btn--primary',
        hidden: true,
        onClick: () => {
          void executeSimpleJobAction(
            record.job,
            'lai',
            '/api/xuong/lai',
            { id: record.job.id },
            btnChayTiep,
            'Không chạy lại được video này.'
          );
        }
      },
      'Chạy lại'
    );

    const btnThuLai = el(
      'button',
      {
        type: 'button',
        className: 'lich-dang-btn',
        hidden: true,
        onClick: () => {
          void executeSimpleJobAction(
            record.job,
            'lai',
            '/api/xuong/lai',
            { id: record.job.id },
            btnThuLai,
            'Không thử lại được video này.'
          );
        }
      },
      'Thử lại'
    );

    record.buttons = {
      duyet: btnDuyet,
      suaChu: btnSuaChu,
      dungLuon: btnDungLuon,
      dungLai: btnDungLai,
      xem: btnXem,
      mo: btnMo,
      dung: btnDung,
      chayTiep: btnChayTiep,
      thuLai: btnThuLai
    };

    record.actionsEl = el(
      'div',
      { className: 'xuong-job-actions' },
      btnDuyet,
      btnSuaChu,
      btnDungLuon,
      btnDungLai,
      btnXem,
      btnMo,
      btnDung,
      btnChayTiep,
      btnThuLai
    );

    const bodyEl = el(
      'div',
      { className: 'xuong-job-body' },
      el('div', { className: 'xuong-job-head' }, record.titleEl, record.newBadgeEl),
      el('div', { className: 'xuong-job-meta' }, record.statusEl, record.metaTextEl, record.timeEl),
      record.pendingEditEl,
      record.msgEl,
      record.warningsEl,
      record.actionsEl,
      record.errorEl
    );

    record.el = el(
      'article',
      {
        className: 'xuong-job',
        dataset: { jobId: job.id },
        'data-testid': `xuong-viec-${job.id}`,
        onClick: () => {
          if (state.newlyFinishedIds.delete(record.id)) {
            record.newBadgeEl.hidden = true;
            record.el.classList.remove('is-new');
          }
        }
      },
      thumbEl,
      bodyEl
    );

    return record;
  }

  function updateJobCard(record, job) {
    record.job = job;

    // Ảnh bìa: chỉ nạp khi co_goi; chỉ đổi src khi thật sự đổi để không nháy ảnh
    const nextThumbSrc = job.co_goi && job.slug ? `/api/xuong/anh?slug=${encodeURIComponent(job.slug)}` : '';
    if (nextThumbSrc !== record.thumbSrc) {
      record.thumbSrc = nextThumbSrc;
      record.thumbBroken = false;
      if (nextThumbSrc) {
        record.imgEl.src = nextThumbSrc;
        record.imgEl.hidden = false;
        record.placeholderEl.hidden = true;
      } else {
        record.imgEl.removeAttribute('src');
        record.imgEl.hidden = true;
        record.placeholderEl.hidden = false;
      }
    } else if (!nextThumbSrc) {
      record.imgEl.hidden = true;
      record.placeholderEl.hidden = false;
    }

    // Tiêu đề + nhãn Mới
    const displayName = job.ten || 'Video';
    if (record.titleEl.textContent !== displayName) {
      record.titleEl.textContent = displayName;
    }
    if (record.titleEl.title !== displayName) {
      record.titleEl.title = displayName;
    }

    const isNew = state.newlyFinishedIds.has(job.id);
    record.newBadgeEl.hidden = !isNew;
    record.el.classList.toggle('is-new', isNew);

    // Trạng thái + phong cách · sản phẩm + thời gian
    const statusText = job.chu_tinh_trang || '';
    if (record.statusEl.textContent !== statusText) {
      record.statusEl.textContent = statusText;
    }
    const statusClass = `xuong-status-pill xuong-status-pill--${job.nhom || 'loi'}`;
    if (record.statusEl.className !== statusClass) {
      record.statusEl.className = statusClass;
    }

    updateJobMetaText(record, job);
    updateJobTimeText(record, job);

    // Huy hiệu chờ dựng lại (B3)
    const rawChoDung = Number(job.cho_dung);
    const choDung = Number.isFinite(rawChoDung) && rawChoDung > 0 ? Math.floor(rawChoDung) : 0;
    if (choDung > 0 && job.nhom !== 'dang-lam') {
      const pendingText = `Có ${choDung} chỗ sửa chưa dựng. Video đang xem là bản cũ.`;
      if (record.pendingEditEl.textContent !== pendingText) {
        record.pendingEditEl.textContent = pendingText;
      }
      record.pendingEditEl.hidden = false;
    } else {
      record.pendingEditEl.hidden = true;
      record.pendingEditEl.textContent = '';
    }

    // Thông điệp lỗi / cần xem
    const msg = typeof job.thong_diep === 'string' ? job.thong_diep.trim() : '';
    if (msg) {
      if (record.msgEl.textContent !== msg) record.msgEl.textContent = msg;
      const msgClass = `xuong-job-msg ${job.nhom === 'can-xem' ? 'xuong-job-msg--can-xem' : 'xuong-job-msg--loi'}`;
      if (record.msgEl.className !== msgClass) record.msgEl.className = msgClass;
      record.msgEl.hidden = false;
    } else {
      record.msgEl.hidden = true;
      record.msgEl.textContent = '';
    }

    // Cảnh báo vàng
    const warns = Array.isArray(job.canh_bao) ? job.canh_bao.filter((w) => typeof w === 'string' && w.trim()) : [];
    const warnsKey = JSON.stringify(warns);
    if (warnsKey !== record.warningsKey) {
      record.warningsKey = warnsKey;
      record.warningsEl.textContent = '';
      for (const w of warns) {
        record.warningsEl.appendChild(el('span', { className: 'xuong-job-warn-pill' }, w));
      }
      record.warningsEl.hidden = warns.length === 0;
    }

    // Nút theo bảng B3 & đợt 1 (ẩn/hiện tại chỗ để không mất tiêu điểm bàn phím)
    const canEdit = Boolean(job.sua_duoc);
    const canRebuild = Boolean(job.dung_lai_duoc);
    const isChoSua = job.tinh_trang === 'cho-sua';
    const canDungLuon = canRebuild && isChoSua;
    const canDungLai = canRebuild && choDung > 0 && !isChoSua;
    const hasRebuildPrimary = canDungLuon || canDungLai;

    const canView = Boolean(job.co_video) && job.nhom !== 'dang-lam';
    const canApprove = Boolean(job.co_goi) && (job.nhom === 'xong' || job.nhom === 'can-xem');
    const canStop = Boolean(job.dung_duoc);
    const canResume = !hasRebuildPrimary && Boolean(job.chay_lai_duoc) && job.tinh_trang === 'bi-ngat';
    const canRetry = !hasRebuildPrimary && Boolean(job.chay_lai_duoc) && job.tinh_trang !== 'bi-ngat';

    const { duyet, suaChu, dungLuon, dungLai, xem, mo, dung, chayTiep, thuLai } = record.buttons;
    duyet.hidden = !canApprove;
    const duyetClass = hasRebuildPrimary ? 'lich-dang-btn' : 'lich-dang-btn lich-dang-btn--primary';
    if (duyet.className !== duyetClass) duyet.className = duyetClass;

    suaChu.hidden = !canEdit;
    dungLuon.hidden = !canDungLuon;
    dungLai.hidden = !canDungLai;
    xem.hidden = !canView;
    mo.hidden = !canView;
    dung.hidden = !canStop;
    chayTiep.hidden = !canResume;
    thuLai.hidden = !canRetry;

    if (state.stoppingIds.has(job.id)) {
      dung.disabled = true;
      dung.textContent = 'Đang dừng…';
    } else {
      dung.disabled = Boolean(state.busyActions.get(actionKey(job.id, 'dung')));
      dung.textContent = 'Dừng';
    }
    const rebuildBusy = Boolean(state.busyActions.get(actionKey(job.id, 'dung-lai')));
    dungLuon.disabled = rebuildBusy;
    dungLai.disabled = rebuildBusy;
    mo.disabled = Boolean(state.busyActions.get(actionKey(job.id, 'mo')));
    chayTiep.disabled = Boolean(state.busyActions.get(actionKey(job.id, 'lai')));
    thuLai.disabled = Boolean(state.busyActions.get(actionKey(job.id, 'lai')));

    record.actionsEl.hidden = !(
      canApprove ||
      canEdit ||
      canDungLuon ||
      canDungLai ||
      canView ||
      canStop ||
      canResume ||
      canRetry
    );

    const errText = state.jobErrors.get(job.id) || '';
    record.errorEl.textContent = errText;
    record.errorEl.hidden = !errText;
  }

  function reconcileContainer(container, targetEls) {
    const wanted = new Set(targetEls);
    for (const child of Array.from(container.children)) {
      if (!wanted.has(child)) {
        child.remove();
      }
    }
    for (let i = 0; i < targetEls.length; i += 1) {
      const node = targetEls[i];
      if (container.children[i] !== node) {
        container.insertBefore(node, container.children[i] || null);
      }
    }
  }

  function renderJobsInPlace(data) {
    const jobs = Array.isArray(data?.viec) ? data.viec : [];
    state.jobs = jobs;
    state.jobsData = data;

    // Phát hiện việc vừa chuyển sang xong hoặc chờ sửa chữ trong lúc đang mở trang
    let newlyCompletedAny = false;
    const announcements = [];

    if (state.hasLoadedJobsOnce) {
      for (const job of jobs) {
        if (job.nhom === 'dang-lam') {
          state.newlyFinishedIds.delete(job.id);
        }
        const prev = state.knownJobStates.get(job.id);
        const transitionedToDone =
          job.nhom === 'xong' &&
          ((prev !== undefined && prev.nhom !== 'xong') ||
            (prev === undefined && state.uploadedJobIds.has(job.id)));
        const transitionedToChoSua =
          job.tinh_trang === 'cho-sua' &&
          ((prev !== undefined && prev.tinh_trang !== 'cho-sua') ||
            (prev === undefined && state.uploadedJobIds.has(job.id)));

        if (transitionedToDone) {
          state.newlyFinishedIds.add(job.id);
          newlyCompletedAny = true;
          announcements.push(`“${job.ten || 'Video'}” đã dựng xong.`);
        } else if (transitionedToChoSua) {
          state.newlyFinishedIds.add(job.id);
          announcements.push(`“${job.ten || 'Video'}” đang chờ bạn sửa chữ.`);
        }
      }
    }

    state.knownJobStates.clear();
    const presentIds = new Set();
    for (const job of jobs) {
      state.knownJobStates.set(job.id, { nhom: job.nhom, tinh_trang: job.tinh_trang });
      presentIds.add(job.id);
    }
    state.hasLoadedJobsOnce = true;

    // Dọn thẻ của việc không còn trong danh sách
    for (const [id, record] of state.jobCards.entries()) {
      if (!presentIds.has(id)) {
        record.el.remove();
        state.jobCards.delete(id);
        state.newlyFinishedIds.delete(id);
        state.jobErrors.delete(id);
      }
    }

    // Dải lỗi từ máy chủ (vd: sổ việc hỏng)
    const serverErr = typeof data?.loi === 'string' ? data.loi.trim() : '';
    if (serverErr) {
      els.serverError.textContent = serverErr;
      els.serverError.hidden = false;
    } else {
      els.serverError.hidden = true;
      els.serverError.textContent = '';
    }

    // Dải "Có video đang chờ nhưng máy dựng chưa chạy." khi đã chờ quá IDLE_WARN_MS
    if (data?.cho_chay && !data?.may_dang_chay) {
      state.idleSince = state.idleSince || Date.now();
    } else {
      state.idleSince = 0;
    }
    const showIdle = state.idleSince > 0 && Date.now() - state.idleSince >= IDLE_WARN_MS;
    els.idleBanner.hidden = !showIdle;
    if (!showIdle) {
      els.idleError.hidden = true;
      els.idleError.textContent = '';
    }

    // Trạng thái trống
    els.emptyState.hidden = jobs.length > 0;

    // Phân nhóm theo đúng thứ tự: Đang làm, Cần xem, Xong, Lỗi
    const grouped = {
      'dang-lam': [],
      'can-xem': [],
      xong: [],
      loi: []
    };
    for (const job of jobs) {
      const bucket = grouped[job.nhom] ? job.nhom : 'loi';
      grouped[bucket].push(job);
    }

    for (const { key, label } of GROUP_ORDER) {
      const list = grouped[key];
      const groupWrap = els.groups[key].wrap;
      const titleEl = els.groups[key].title;
      const listEl = els.groups[key].list;

      groupWrap.hidden = list.length === 0;
      const nextTitle = `${label} (${list.length})`;
      if (titleEl.textContent !== nextTitle) titleEl.textContent = nextTitle;

      let visibleList = list;
      if (key === 'xong') {
        const remaining = list.length - XONG_INITIAL_LIMIT;
        if (!state.xongExpanded && remaining > 0) {
          visibleList = list.slice(0, XONG_INITIAL_LIMIT);
          els.moreXongWrap.hidden = false;
          const btnLabel = `Xem thêm ${remaining} video`;
          if (els.moreXongBtn.textContent !== btnLabel) {
            els.moreXongBtn.textContent = btnLabel;
          }
        } else {
          els.moreXongWrap.hidden = true;
        }
      }

      const targetEls = visibleList.map((job) => {
        let record = state.jobCards.get(job.id);
        if (!record) {
          record = createJobCard(job);
          state.jobCards.set(job.id, record);
        }
        updateJobCard(record, job);
        return record.el;
      });

      reconcileContainer(listEl, targetEls);
    }

    if (announcements.length > 0) {
      announcePolite(announcements.join(' '));
    }

    // B5: khi việc chuyển sang xong, báo Lịch đăng (nếu đang mở) tự tải lại
    if (newlyCompletedAny) {
      window.dispatchEvent(new CustomEvent('lich-dang:mo', { detail: {} }));
    }
  }

  function nextPollDelay() {
    const data = state.jobsData;
    const hasRunningOrWaiting = Boolean(
      data?.may_dang_chay ||
      data?.cho_chay ||
      state.jobs.some((j) => j.nhom === 'dang-lam')
    );
    return hasRunningOrWaiting ? POLL_FAST_MS : POLL_SLOW_MS;
  }

  function scheduleNextPoll() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
    if (document.hidden) return;
    state.pollTimer = setTimeout(() => {
      state.pollTimer = null;
      void pollJobs();
    }, nextPollDelay());
  }

  async function pollJobs({ immediate = false } = {}) {
    if (state.pollInFlight) {
      if (immediate) state.pollPendingImmediate = true;
      return;
    }
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }

    state.pollInFlight = true;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), POLL_TIMEOUT_MS);

    try {
      const response = await fetch('/api/xuong/viec', {
        cache: 'no-store',
        signal: controller.signal
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!data || typeof data !== 'object' || !Array.isArray(data.viec)) {
        throw new Error('Dữ liệu xưởng không hợp lệ.');
      }

      els.offlineBanner.hidden = true;
      renderJobsInPlace(data);
    } catch {
      els.offlineBanner.hidden = false;
    } finally {
      clearTimeout(timeoutId);
      state.pollInFlight = false;
      if (state.pollPendingImmediate) {
        state.pollPendingImmediate = false;
        void pollJobs();
      } else {
        scheduleNextPoll();
      }
    }
  }

  function startElapsedTicker() {
    if (state.elapsedTimer) clearInterval(state.elapsedTimer);
    state.elapsedTimer = setInterval(() => {
      if (document.hidden) return;
      for (const job of state.jobs) {
        if (job.nhom !== 'dang-lam' || !job.bat_dau) continue;
        const record = state.jobCards.get(job.id);
        if (record) updateJobTimeText(record, job);
      }
    }, 1000);
  }

  function bindJobControls() {
    els.moreXongBtn.addEventListener('click', () => {
      state.xongExpanded = true;
      if (state.jobsData) renderJobsInPlace(state.jobsData);
    });

    els.runNowBtn.addEventListener('click', async () => {
      els.runNowBtn.disabled = true;
      els.idleError.hidden = true;
      els.idleError.textContent = '';
      try {
        const res = await postJson('/api/xuong/chay', {});
        if (!res.ok) {
          els.idleError.textContent = res.payload?.output || 'Chưa khởi động được máy dựng.';
          els.idleError.hidden = false;
        } else {
          state.idleSince = 0;
          els.idleBanner.hidden = true;
          await pollJobs({ immediate: true });
        }
      } catch {
        els.idleError.textContent = 'Mất kết nối với xưởng, hãy thử lại.';
        els.idleError.hidden = false;
      } finally {
        els.runNowBtn.disabled = false;
      }
    });

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) {
        if (state.pollTimer) {
          clearTimeout(state.pollTimer);
          state.pollTimer = null;
        }
      } else {
        void pollJobs({ immediate: true });
      }
    });
  }

  function init() {
    els = {
      choicesError: document.getElementById('xuong-choices-error'),
      styleList: document.getElementById('xuong-style-list'),
      stepProduct: document.getElementById('xuong-step-product'),
      productSelect: document.getElementById('xuong-product-select'),
      productNote: document.getElementById('xuong-product-note'),
      choSuaCheckbox: document.getElementById('xuong-cho-sua-checkbox'),
      dropzone: document.getElementById('xuong-dropzone'),
      fileInput: document.getElementById('xuong-file-input'),
      uploadWarnings: document.getElementById('xuong-upload-warnings'),
      uploadList: document.getElementById('xuong-upload-list'),
      offlineBanner: document.getElementById('xuong-offline-banner'),
      serverError: document.getElementById('xuong-server-error'),
      idleBanner: document.getElementById('xuong-idle-banner'),
      runNowBtn: document.getElementById('xuong-run-now-btn'),
      idleError: document.getElementById('xuong-idle-error'),
      emptyState: document.getElementById('xuong-empty-state'),
      moreXongWrap: document.getElementById('xuong-more-xong-wrap'),
      moreXongBtn: document.getElementById('xuong-more-xong-btn'),
      groups: {
        'dang-lam': {
          wrap: document.getElementById('xuong-group-dang-lam'),
          title: document.getElementById('xuong-group-title-dang-lam'),
          list: document.getElementById('xuong-list-dang-lam')
        },
        'can-xem': {
          wrap: document.getElementById('xuong-group-can-xem'),
          title: document.getElementById('xuong-group-title-can-xem'),
          list: document.getElementById('xuong-list-can-xem')
        },
        xong: {
          wrap: document.getElementById('xuong-group-xong'),
          title: document.getElementById('xuong-group-title-xong'),
          list: document.getElementById('xuong-list-xong')
        },
        loi: {
          wrap: document.getElementById('xuong-group-loi'),
          title: document.getElementById('xuong-group-title-loi'),
          list: document.getElementById('xuong-list-loi')
        }
      },
      videoDialog: document.getElementById('xuong-video-dialog'),
      videoDialogTitle: document.getElementById('xuong-video-dialog-title'),
      videoClose: document.getElementById('xuong-video-close'),
      videoPlayer: document.getElementById('xuong-video-player'),
      videoError: document.getElementById('xuong-video-error'),
      stopDialog: document.getElementById('xuong-stop-dialog'),
      stopClose: document.getElementById('xuong-stop-close'),
      stopMessage: document.getElementById('xuong-stop-message'),
      stopCancel: document.getElementById('xuong-stop-cancel'),
      stopConfirm: document.getElementById('xuong-stop-confirm'),
      liveRegion: document.getElementById('xuong-live-region')
    };

    if (!els.styleList || !els.dropzone) return;

    if (els.choSuaCheckbox) els.choSuaCheckbox.checked = false;

    bindDialogs();
    bindDropzone();
    bindJobControls();
    startElapsedTicker();

    void loadChoices();
    void pollJobs();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
