/*
 * KTB Media Downloader v3.0 — Web UI Controller
 * Ported Lucian UX/UI Prompt behaviors (MIT License (c) 2026 Seokwoooo):
 * #219, #416, #025, #031, #432, #004, #083, #070, #072, #440, #436, #238
 * https://lucianlabs.dev/uxui-prompt/
 */
(function () {
  'use strict';

  var rm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (id) { return document.getElementById(id); };

  var state = {
    config: null,
    options: null,
    lastHealth: null,
    lang: 'en',
    langChosen: false,
    cookieFile: { present: false, filename: '', count: 0, size: 0 },
    profiles: [],
    scanned: null,
    scannedUrl: '',
    items: new Map(),
    primaryJobId: null,
    playlistEntries: [],
    confirmCb: null,
    selects: {},
    tabGroups: {},
    alerts: new Map(),
  };

  var I18N = {
    en: {
      url_title: 'Target URL',
      url_label: 'Paste video or playlist URL',
      url_invalid: 'Enter a valid http:// or https:// URL',
      btn_paste: 'Paste',
      btn_batch: 'Batch',
      btn_scan: 'Scan',
      btn_scanning: 'Scanning…',
      preview_empty: 'Paste a URL and click Scan to inspect metadata',
      chip_time: 'TIME',
      chip_src: 'SRC',
      chip_views: 'VIEWS',
      params_title: 'Parameters',
      tab_video: 'Video',
      tab_audio: 'Audio',
      tab_subs: 'Subtitles',
      tab_thumb: 'Thumbnail',
      sub_placeholder: '— Select language —',
      sub_only_quality: 'Subtitles only',
      sub_pick_err: 'Please select a subtitle language',
      lbl_quality: 'Quality',
      lbl_bitrate: 'Bitrate',
      lbl_container: 'Container',
      lbl_sub_lang: 'Subtitles',
      lbl_browser: 'Browser',
      lbl_profile: 'Profile',
      chk_subs: 'Subtitles',
      chk_thumb: 'Embed thumbnail',
      chk_meta: 'Metadata',
      chk_overwrite: 'Overwrite existing',
      dir_title: 'Output Directory',
      dir_label: 'Save folder path',
      btn_browse: 'Browse',
      btn_open: 'Open',
      btn_add_queue: '+ Add to queue',
      btn_download: 'Download',
      dl_saved: 'Saved',
      btn_start_queue: 'Start queue',
      btn_stop_all: 'Stop all',
      stopped_title: 'Stopped all',
      stopped_sub: 'target(s) cancelled',
      btn_clear: 'Clear',
      cookies_title: 'Cookies',
      cookies_sub: 'Browser profile or Netscape .txt',
      cookie_none: 'None',
      cookie_browser: 'Browser',
      cookie_none_note: 'Anonymous mode. Works for public videos; switch to Browser or cookies.txt for members-only or age-restricted content.',
      cookie_custom_profile: 'Custom profile name (optional)',
      cookie_custom_ph: 'Leave blank for selected profile',
      cookie_chromium_hint: 'Chrome/Edge/Brave on Windows lock cookies while running and use App-Bound Encryption. Prefer Firefox or export a cookies.txt file if extraction fails.',
      btn_remove: 'Remove',
      cookie_drop_idle: 'Drop cookies.txt here',
      cookie_drop_hover: 'Release to upload',
      cookie_drop_hint: 'or click to browse · Netscape format, max 5 MB',
      queue_title: 'Queue & Activity',
      empty_title: 'Queue is empty',
      empty_sub: 'Paste a link above or import multiple URLs in one batch.',
      empty_cta: 'Import URLs',
      log_title: 'Live log',
      btn_clear_log: 'Clear log',
      batch_title: 'Batch URL Import',
      batch_hint: 'Paste one http:// or https:// URL per line. Duplicates are removed automatically.',
      batch_submit: 'Add URLs to queue',
      pl_title: 'Playlist Detected',
      pl_all: 'Select all',
      pl_none: 'None',
      pl_add: 'Add selected',
      btn_cancel: 'Cancel',
      env_ok: 'All ready',
      env_warn: 'warning(s)',
      q_idle: 'Idle',
      q_queued: 'Queued',
      q_ready: 'Ready',
      q_done_all: 'Finished',
      q_targets: 'target(s)',
      st_pending: 'Standby',
      st_downloading: 'Downloading',
      st_processing: 'Processing',
      st_done: 'Complete',
      st_error: 'Error',
      st_cancelled: 'Cancelled',
      confirm_clear_t: 'Clear finished items?',
      confirm_clear_d: 'Remove finished/error/cancelled items from the list?',
      confirm_cookie_t: 'Remove cookies.txt?',
      confirm_cookie_d: 'The saved active cookie file will be deleted from local disk.',
    },
    vi: {
      url_title: 'Đường dẫn đích',
      url_label: 'Dán link video hoặc playlist',
      url_invalid: 'Nhập đường dẫn http:// hoặc https:// hợp lệ',
      btn_paste: 'Dán',
      btn_batch: 'Hàng loạt',
      btn_scan: 'Quét',
      btn_scanning: 'Đang quét…',
      preview_empty: 'Dán URL và bấm Quét để xem thông tin video',
      chip_time: 'THỜI LƯỢNG',
      chip_src: 'KÊNH',
      chip_views: 'LƯỢT XEM',
      params_title: 'Tùy chọn tải',
      tab_video: 'Video',
      tab_audio: 'Âm thanh',
      tab_subs: 'Phụ đề',
      tab_thumb: 'Ảnh bìa',
      sub_placeholder: '— Chọn ngôn ngữ —',
      sub_only_quality: 'Chỉ tải phụ đề',
      sub_pick_err: 'Vui lòng chọn ngôn ngữ phụ đề',
      lbl_quality: 'Chất lượng',
      lbl_bitrate: 'Bitrate',
      lbl_container: 'Định dạng',
      lbl_sub_lang: 'Phụ đề',
      lbl_browser: 'Trình duyệt',
      lbl_profile: 'Hồ sơ',
      chk_subs: 'Phụ đề',
      chk_thumb: 'Nhúng ảnh bìa',
      chk_meta: 'Metadata',
      chk_overwrite: 'Ghi đè file cũ',
      dir_title: 'Thư mục lưu',
      dir_label: 'Đường dẫn thư mục lưu',
      btn_browse: 'Chọn',
      btn_open: 'Mở',
      btn_add_queue: '+ Thêm hàng đợi',
      btn_download: 'Tải ngay',
      dl_saved: 'Đã lưu',
      btn_start_queue: 'Chạy hàng đợi',
      btn_stop_all: 'Dừng tất cả',
      stopped_title: 'Đã dừng hàng loạt',
      stopped_sub: 'mục đã hủy',
      btn_clear: 'Dọn',
      cookies_title: 'Cookies',
      cookies_sub: 'Hồ sơ trình duyệt hoặc file Netscape .txt',
      cookie_none: 'Không',
      cookie_browser: 'Trình duyệt',
      cookie_none_note: 'Chế độ ẩn danh cho video công khai. Chọn Trình duyệt hoặc cookies.txt để tải video hội viên / giới hạn tuổi.',
      cookie_custom_profile: 'Tên profile tùy chỉnh (tùy chọn)',
      cookie_custom_ph: 'Để trống nếu dùng profile đã chọn',
      cookie_chromium_hint: 'Chrome/Edge/Brave trên Windows khóa cookie khi đang mở và dùng App-Bound Encryption. Khuyên dùng Firefox hoặc xuất file cookies.txt nếu lỗi.',
      btn_remove: 'Xóa',
      cookie_drop_idle: 'Thả file cookies.txt vào đây',
      cookie_drop_hover: 'Thả ra để tải lên',
      cookie_drop_hint: 'hoặc bấm để chọn · chuẩn Netscape, tối đa 5 MB',
      queue_title: 'Hàng đợi & Nhật ký',
      empty_title: 'Hàng đợi trống',
      empty_sub: 'Dán link ở trên hoặc nhập nhiều URL cùng lúc.',
      empty_cta: 'Nhập nhiều URL',
      log_title: 'Nhật ký trực tiếp',
      btn_clear_log: 'Xóa log',
      batch_title: 'Nhập nhiều URL',
      batch_hint: 'Dán mỗi dòng một link http:// hoặc https://. Link trùng sẽ tự lọc bỏ.',
      batch_submit: 'Thêm vào hàng đợi',
      pl_title: 'Phát hiện Playlist',
      pl_all: 'Chọn tất cả',
      pl_none: 'Bỏ chọn',
      pl_add: 'Thêm mục đã chọn',
      btn_cancel: 'Hủy',
      env_ok: 'Sẵn sàng',
      env_warn: 'cảnh báo',
      q_idle: 'Rảnh',
      q_queued: 'Chờ chạy',
      q_ready: 'Hoàn tất',
      q_done_all: 'Đã xong',
      q_targets: 'mục',
      st_pending: 'Chờ',
      st_downloading: 'Đang tải',
      st_processing: 'Đang xử lý',
      st_done: 'Xong',
      st_error: 'Lỗi',
      st_cancelled: 'Đã hủy',
      confirm_clear_t: 'Dọn các mục đã kết thúc?',
      confirm_clear_d: 'Xóa các mục đã xong / lỗi / đã hủy khỏi danh sách?',
      confirm_cookie_t: 'Xóa file cookies.txt?',
      confirm_cookie_d: 'File cookie đang lưu trên máy sẽ bị xóa.',
    },
  };

  function tr(key) {
    return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
  }

  function applyLang(lang, saveLocal) {
    state.lang = lang === 'vi' ? 'vi' : 'en';
    document.documentElement.lang = state.lang;
    var toggle = $('langToggle');
    if (toggle) {
      toggle.querySelectorAll('span[data-l]').forEach(function (sp) {
        sp.classList.toggle('is-active', sp.getAttribute('data-l') === state.lang);
      });
      toggle.title = state.lang === 'vi' ? 'Chuyển sang Tiếng Anh (EN)' : 'Switch to Vietnamese (VI)';
      toggle.setAttribute('aria-label', toggle.title);
    }
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var k = el.getAttribute('data-i18n');
      if (k) el.textContent = tr(k);
    });
    document.querySelectorAll('[data-i18n-ph]').forEach(function (el) {
      var k = el.getAttribute('data-i18n-ph');
      if (k) el.setAttribute('placeholder', tr(k));
    });
    if (state.selects.quality && state.tabGroups.format) {
      var isAudio = state.tabGroups.format.getMode() === 'audio';
      state.selects.quality.setLabel(isAudio ? tr('lbl_bitrate') : tr('lbl_quality'));
    }
    if (state.selects.container) state.selects.container.setLabel(tr('lbl_container'));
    if (state.selects.subLang) {
      state.selects.subLang.setLabel(tr('lbl_sub_lang'));
      if (state.options && state.options.sub_langs) {
        var curSub = state.selects.subLang.getValue();
        renderSubLangOptions(curSub !== '' ? curSub : (state.config ? state.config.sub_lang_index : 0));
      }
    }
    if (state.selects.browser) state.selects.browser.setLabel(tr('lbl_browser'));
    if (state.selects.profile) state.selects.profile.setLabel(tr('lbl_profile'));
    if (typeof urlField !== 'undefined' && urlField) urlField.lift();
    if (typeof dirField !== 'undefined' && dirField) dirField.lift();
    if (state.lastHealth) renderHealth(state.lastHealth);
    if (state.tabGroups.format) renderQueue();
    if (saveLocal !== false) {
      state.langChosen = true;
      try { localStorage.setItem('ktb-lang', state.lang); } catch (_) {}
    }
  }

  function api(method, path, body) {
    var opts = { method: method, headers: {} };
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    return fetch(path, opts).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) throw new Error(data.error || ('HTTP ' + res.status));
        return data;
      });
    });
  }

  function isValidHttpUrl(v) {
    try {
      var u = new URL(v.trim());
      return u.protocol === 'http:' || u.protocol === 'https:';
    } catch (_) {
      return false;
    }
  }

  function fmtDur(s) {
    if (!s && s !== 0) return '--:--';
    s = Math.max(0, Math.floor(s));
    var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
    return h ? h + ':' + String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0')
             : m + ':' + String(sec).padStart(2, '0');
  }

  function fmtViews(n) {
    if (!n) return '--';
    if (n >= 1e9) return (n / 1e9).toFixed(1) + 'B';
    if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
    if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
    return String(n);
  }

  function nowTime() {
    var d = new Date();
    return [d.getHours(), d.getMinutes(), d.getSeconds()].map(function (n) {
      return String(n).padStart(2, '0');
    }).join(':');
  }

  /* ── #219 Circular-reveal dark mode ─────────────────────────── */
  function applyTheme(theme, originEl) {
    var next = theme === 'dark' ? 'dark' : 'light';
    var btn = $('themeToggle');
    function commit() {
      document.documentElement.dataset.theme = next;
      btn.setAttribute('aria-pressed', String(next === 'dark'));
      btn.setAttribute('aria-label', next === 'dark' ? 'Switch to light mode' : 'Switch to dark mode');
      try { localStorage.setItem('ktb-theme', next); } catch (_) {}
    }
    if (!originEl || rm || document.documentElement.dataset.theme === next) {
      commit();
      return;
    }
    var r = originEl.getBoundingClientRect();
    var cx = (r.left + r.width / 2).toFixed(0) + 'px';
    var cy = (r.top + r.height / 2).toFixed(0) + 'px';
    var overlay = document.createElement('div');
    overlay.className = 'u219-ripple';
    overlay.style.setProperty('--cx', cx);
    overlay.style.setProperty('--cy', cy);
    overlay.style.background = next === 'dark' ? '#07080D' : '#F4F2EE';
    document.body.appendChild(overlay);
    void overlay.offsetWidth;
    overlay.classList.add('is-on');
    setTimeout(function () {
      commit();
      overlay.remove();
    }, 520);
  }

  /* ── #070 Stacking toasts ───────────────────────────────────── */
  var toastList = [], toastOpen = false, toastDur = 4200, toastLast = performance.now();
  var toastZone = $('toastZone'), toastLive = $('toastLive');
  var TOAST_ICON = {
    ok: '<svg viewBox="0 0 18 18"><path d="M4 9.4l3.2 3.2L14 5.6"/></svg>',
    err: '<svg viewBox="0 0 18 18"><path d="M9 5v5M9 13h.01"/></svg>',
    info: '<svg viewBox="0 0 18 18"><path d="M9 8v5M9 5.2h.01"/></svg>',
    warn: '<svg viewBox="0 0 18 18"><path d="M9 3l7 12H2zM9 8v3M9 13h.01"/></svg>',
  };
  var TOAST_COLOR = {
    ok: 'var(--ux-mint)', err: 'var(--ux-danger)', info: 'var(--ux-accent)', warn: 'var(--ux-warn)'
  };

  function layoutToasts() {
    var acc = 0;
    toastList.forEach(function (t, i) {
      var el = t.el;
      el.classList.toggle('back', !toastOpen && i > 0);
      if (toastOpen) {
        el.style.setProperty('--y', -acc + 'px');
        el.style.setProperty('--s', 1);
        el.style.setProperty('--o', 1);
        acc += el.offsetHeight + 8;
      } else {
        el.style.setProperty('--y', -(i * 12) + 'px');
        el.style.setProperty('--s', (1 - i * 0.05).toFixed(2));
        el.style.setProperty('--o', i > 2 ? 0 : 1);
      }
      el.style.zIndex = 50 - i;
    });
  }

  function removeToast(t, dir) {
    var i = toastList.indexOf(t);
    if (i < 0) return;
    toastList.splice(i, 1);
    t.el.classList.add('leave');
    if (dir) { t.el.style.setProperty('--dir', dir); t.el.classList.add('side'); }
    setTimeout(function () { t.el.remove(); }, 380);
    layoutToasts();
  }

  function toast(kind, title, sub) {
    var k = TOAST_COLOR[kind] ? kind : 'info';
    var el = document.createElement('div');
    el.className = 'u070-t enter';
    el.style.setProperty('--c', TOAST_COLOR[k]);
    el.setAttribute('role', k === 'err' ? 'alert' : 'status');
    el.innerHTML =
      '<span class="u070-ic" aria-hidden="true">' + TOAST_ICON[k] + '</span>' +
      '<span class="u070-tx"><b></b><small></small></span>' +
      '<button class="u070-x" type="button" aria-label="Dismiss"><svg viewBox="0 0 14 14"><path d="M3.5 3.5l7 7M10.5 3.5l-7 7"/></svg></button>' +
      '<span class="u070-bar" aria-hidden="true"></span>';
    el.querySelector('b').textContent = title;
    el.querySelector('small').textContent = sub || '';
    var t = { el: el, left: toastDur };
    toastZone.appendChild(el);
    toastList.unshift(t);
    while (toastList.length > 4) removeToast(toastList[toastList.length - 1]);
    void el.offsetWidth;
    el.classList.remove('enter');
    layoutToasts();
    toastLive.textContent = title;
    el.querySelector('.u070-x').addEventListener('click', function () { removeToast(t); });
    var sx = 0, dx = 0, down = false;
    el.addEventListener('pointerdown', function (e) {
      if (e.target.closest('button')) return;
      down = true; sx = e.clientX; dx = 0; el.classList.add('drag');
    });
    el.addEventListener('pointermove', function (e) {
      if (!down) return;
      dx = e.clientX - sx;
      el.style.setProperty('--dx', dx + 'px');
      el.style.setProperty('--o', Math.max(0.2, 1 - Math.abs(dx) / 260));
    });
    function end() {
      if (!down) return;
      down = false; el.classList.remove('drag');
      if (Math.abs(dx) > 90) removeToast(t, dx > 0 ? 1 : -1);
      else { el.style.setProperty('--dx', '0px'); layoutToasts(); }
    }
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
  }

  (function toastLoop(now) {
    var dt = now - toastLast; toastLast = now;
    if (!toastOpen) {
      toastList.slice().forEach(function (t, i) {
        if (i > 0) return;
        t.left -= dt;
        t.el.style.setProperty('--left', Math.max(0, t.left / toastDur).toFixed(3));
        if (t.left <= 0) removeToast(t);
      });
    }
    requestAnimationFrame(toastLoop);
  })(toastLast);
  toastZone.addEventListener('pointerenter', function () { toastOpen = true; layoutToasts(); });
  toastZone.addEventListener('pointerleave', function () { toastOpen = false; layoutToasts(); });

  /* ── #072 Collapsing inline alerts ──────────────────────────── */
  function showAlert(key, kind, title, message, details) {
    var list = $('alertList');
    if (state.alerts.has(key)) {
      state.alerts.get(key).remove();
      state.alerts.delete(key);
    }
    var col = kind === 'err' ? 'var(--ux-danger)' : (kind === 'warn' ? 'var(--ux-warn)' : 'var(--ux-accent)');
    var li = document.createElement('li');
    li.className = 'u072-it';
    li.innerHTML =
      '<div><div class="u072-a" role="' + (kind === 'err' ? 'alert' : 'status') + '" style="--c:' + col + '">' +
      '<span class="u072-ic" aria-hidden="true"><svg viewBox="0 0 16 16"><path d="M8 4.5v4M8 11.2h.01"/></svg></span>' +
      '<div class="u072-tx"><b></b><p></p>' +
      (details ? '<button class="u072-more" type="button" aria-expanded="false">Details <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3"/></svg></button><div class="u072-log"><div><code></code></div></div>' : '') +
      '</div><button class="u072-x" type="button" aria-label="Dismiss alert"><svg viewBox="0 0 13 13"><path d="M3 3l7 7M10 3l-7 7"/></svg></button></div></div>';
    li.querySelector('b').textContent = title;
    li.querySelector('p').textContent = message;
    if (details) {
      li.querySelector('code').textContent = details;
      var more = li.querySelector('.u072-more');
      var log = li.querySelector('.u072-log');
      more.addEventListener('click', function () {
        var on = more.getAttribute('aria-expanded') !== 'true';
        more.setAttribute('aria-expanded', String(on));
        more.firstChild.textContent = on ? 'Hide ' : 'Details ';
        log.classList.toggle('on', on);
      });
    }
    li.querySelector('.u072-x').addEventListener('click', function () {
      li.classList.add('gone');
      setTimeout(function () { li.remove(); state.alerts.delete(key); }, 420);
    });
    list.appendChild(li);
    state.alerts.set(key, li);
  }

  /* ── #025 Notched floating label field ──────────────────────── */
  function initNotched(fieldId, validator) {
    var f = $(fieldId);
    var input = f.querySelector('.u025-in');
    var lab = f.querySelector('.u025-lab');
    var line = f.querySelector('.u025-line');
    var msg = f.querySelector('.u025-help span');
    function lift() {
      var up = document.activeElement === input || input.value.length > 0;
      f.classList.toggle('is-up', up);
      line.style.setProperty('--gap', up ? (lab.offsetWidth * 0.8 + 4) + 'px' : '0px');
    }
    function check(strict) {
      if (!validator) return true;
      var v = input.value.trim();
      var res = validator(v);
      f.classList.toggle('is-ok', !!v && res === true);
      if (!v || res === true) {
        f.classList.remove('is-bad');
        input.removeAttribute('aria-invalid');
        if (msg) msg.textContent = '';
        return res === true;
      }
      if (strict) {
        f.classList.add('is-bad');
        input.setAttribute('aria-invalid', 'true');
        if (msg) msg.textContent = res;
        f.classList.remove('is-shake');
        void f.offsetWidth;
        f.classList.add('is-shake');
      }
      return false;
    }
    input.addEventListener('focus', function () { f.classList.add('is-focus'); lift(); });
    input.addEventListener('blur', function () { f.classList.remove('is-focus'); lift(); check(!!input.value.trim()); });
    input.addEventListener('input', function () { lift(); check(f.classList.contains('is-bad')); });
    lift();
    return { lift: lift, check: check, input: input };
  }

  /* ── #416 Segmented Tabs with jelly thumb ───────────────────── */
  function initTabs(containerId, onSelect) {
    var root = $(containerId);
    var tl = root.querySelector('.u416-tl');
    var th = root.querySelector('.u416-th');
    var tabs = Array.prototype.slice.call(root.querySelectorAll('.u416-tab'));
    var cur = 0;

    function thumb(i, dir) {
      var t = tabs[i], W = tl.clientWidth;
      th.style.setProperty('--tl', dir > 0 ? '.62s' : '.38s');
      th.style.setProperty('--tr', dir > 0 ? '.38s' : '.62s');
      th.style.setProperty('--l', t.offsetLeft + 'px');
      th.style.setProperty('--r', (W - t.offsetLeft - t.offsetWidth) + 'px');
    }
    function select(i, focus, silent) {
      var d = i >= cur ? 1 : -1;
      tabs.forEach(function (t, k) {
        t.setAttribute('aria-selected', String(k === i));
        t.tabIndex = k === i ? 0 : -1;
      });
      thumb(i, d);
      cur = i;
      if (focus) tabs[i].focus({ preventScroll: true });
      if (!silent && onSelect) onSelect(tabs[i].dataset.mode, i);
    }
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(i, false, false); });
    });
    tl.addEventListener('keydown', function (e) {
      var n = tabs.length;
      var to = e.key === 'ArrowRight' ? cur + 1 : e.key === 'ArrowLeft' ? cur - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? n - 1 : null;
      if (to === null) return;
      e.preventDefault();
      select((to + n) % n, true, false);
    });
    function setMode(mode, silent) {
      var idx = tabs.findIndex(function (t) { return t.dataset.mode === mode; });
      if (idx >= 0) select(idx, false, silent);
    }
    window.addEventListener('resize', function () { th.style.transition = 'none'; thumb(cur, 1); void th.offsetWidth; th.style.transition = ''; });
    th.style.transition = 'none'; thumb(0, 1); void th.offsetWidth; th.style.transition = '';
    return { setMode: setMode, getMode: function () { return tabs[cur].dataset.mode; } };
  }

  /* ── #031 Custom Select Listbox ─────────────────────────────── */
  function createSelect(mountId, label, options, onChange) {
    var mount = $(mountId);
    var uid = 'u031-' + Math.random().toString(36).slice(2, 7);
    var wrap = document.createElement('div');
    wrap.className = 'u031-f';
    wrap.innerHTML =
      '<span class="u031-lab"></span>' +
      '<button class="u031-btn" type="button" aria-haspopup="listbox" aria-expanded="false">' +
      '<span class="u031-flag" aria-hidden="true"></span>' +
      '<span class="u031-v"><b></b><small></small></span>' +
      '<svg class="u031-car" viewBox="0 0 18 18" aria-hidden="true"><path d="M4.5 7l4.5 4.5L13.5 7"/></svg>' +
      '</button>' +
      '<ul class="u031-list" role="listbox" tabindex="-1"><li class="u031-hl" role="presentation" aria-hidden="true"></li></ul>';
    wrap.querySelector('.u031-lab').textContent = label;
    mount.innerHTML = '';
    mount.appendChild(wrap);

    var btn = wrap.querySelector('.u031-btn');
    var list = wrap.querySelector('.u031-list');
    var hl = wrap.querySelector('.u031-hl');
    list.id = uid;
    list.setAttribute('aria-label', label);
    btn.setAttribute('aria-controls', uid);

    var opts = [], items = [], sel = 0, act = 0, typed = '', tt = 0;

    function mark() {
      hl.style.setProperty('--i', act);
      if (items[act]) list.setAttribute('aria-activedescendant', items[act].id);
    }
    function open() {
      if (!opts.length || btn.disabled) return;
      wrap.classList.add('is-open');
      btn.setAttribute('aria-expanded', 'true');
      list.classList.add('is-open');
      act = sel; mark();
      list.focus({ preventScroll: true });
    }
    function close(refocus) {
      wrap.classList.remove('is-open');
      btn.setAttribute('aria-expanded', 'false');
      list.classList.remove('is-open');
      if (refocus) btn.focus({ preventScroll: true });
    }
    function renderBtn() {
      var o = opts[sel] || { badge: '--', label: 'None', sub: '', color: 'var(--ux-ink-3)' };
      var fl = btn.querySelector('.u031-flag');
      fl.textContent = o.badge;
      fl.style.setProperty('--c', o.color || 'linear-gradient(140deg,#6A57F2,#2F8FE0)');
      btn.querySelector('.u031-v b').textContent = o.label;
      var sm = btn.querySelector('.u031-v small');
      sm.textContent = o.sub || '';
      sm.hidden = !o.sub;
    }
    function choose(i, silent) {
      if (i < 0 || i >= opts.length) return;
      sel = i;
      items.forEach(function (li, k) { li.setAttribute('aria-selected', String(k === i)); });
      renderBtn();
      close(!silent);
      if (!silent && onChange) onChange(opts[i].value, opts[i]);
    }
    function setOptions(newOpts, value) {
      opts = newOpts || [];
      Array.prototype.slice.call(list.querySelectorAll('.u031-o')).forEach(function (n) { n.remove(); });
      items = opts.map(function (o, i) {
        var li = document.createElement('li');
        li.className = 'u031-o';
        li.id = uid + '-' + i;
        li.setAttribute('role', 'option');
        li.innerHTML =
          '<span class="u031-flag" aria-hidden="true"></span>' +
          '<span class="u031-o-tx"></span>' +
          '<svg class="u031-ck" viewBox="0 0 18 18" aria-hidden="true"><path d="M4 9.5l3.5 3.5L14 6"/></svg>';
        var fl = li.querySelector('.u031-flag');
        fl.textContent = o.badge;
        fl.style.setProperty('--c', o.color || 'linear-gradient(140deg,#6A57F2,#2F8FE0)');
        li.querySelector('.u031-o-tx').textContent = o.label;
        li.addEventListener('pointermove', function () { if (act !== i) { act = i; mark(); } });
        li.addEventListener('click', function () { choose(i, false); });
        list.appendChild(li);
        return li;
      });
      var idx = value !== undefined ? opts.findIndex(function (o) { return String(o.value) === String(value); }) : 0;
      sel = idx >= 0 ? idx : 0;
      act = sel;
      items.forEach(function (li, k) { li.setAttribute('aria-selected', String(k === sel)); });
      renderBtn();
    }
    btn.addEventListener('click', function () { list.classList.contains('is-open') ? close(true) : open(); });
    btn.addEventListener('keydown', function (e) { if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(); } });
    list.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); act = Math.min(items.length - 1, act + 1); mark(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); act = Math.max(0, act - 1); mark(); }
      else if (e.key === 'Home') { e.preventDefault(); act = 0; mark(); }
      else if (e.key === 'End') { e.preventDefault(); act = items.length - 1; mark(); }
      else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(act, false); }
      else if (e.key === 'Escape') { e.preventDefault(); close(true); }
      else if (e.key === 'Tab') close(false);
      else if (e.key.length === 1) {
        typed += e.key.toLowerCase();
        clearTimeout(tt); tt = setTimeout(function () { typed = ''; }, 600);
        var hit = opts.findIndex(function (o) { return o.label.toLowerCase().indexOf(typed) === 0; });
        if (hit >= 0) { act = hit; mark(); }
      }
    });
    list.addEventListener('blur', function () { setTimeout(function () { if (!wrap.contains(document.activeElement)) close(false); }, 0); });
    document.addEventListener('pointerdown', function (e) { if (list.classList.contains('is-open') && !wrap.contains(e.target)) close(false); });
    setOptions(options);
    return {
      setOptions: setOptions,
      setValue: function (v) {
        var idx = opts.findIndex(function (o) { return String(o.value) === String(v); });
        if (idx >= 0) { sel = idx; items.forEach(function (li, k) { li.setAttribute('aria-selected', String(k === sel)); }); renderBtn(); }
      },
      getValue: function () { return opts[sel] ? opts[sel].value : ''; },
      setDisabled: function (d) { btn.disabled = !!d; if (d) close(false); },
      setLabel: function (t) { wrap.querySelector('.u031-lab').textContent = t; list.setAttribute('aria-label', t); },
    };
  }

  /* ── #436 Delete confirmation modal ─────────────────────────── */
  function openConfirm(title, desc, yesLabel, cb) {
    $('confirmTitle').textContent = title;
    $('confirmDesc').textContent = desc;
    $('confirmYes').textContent = yesLabel || 'Delete';
    $('confirmRoot').classList.remove('is-del', 'is-gone');
    $('confirmBackdrop').hidden = false;
    state.confirmCb = cb;
    $('confirmNo').focus({ preventScroll: true });
  }
  function closeConfirm() {
    var root = $('confirmRoot');
    root.classList.add('is-gone');
    setTimeout(function () {
      $('confirmBackdrop').hidden = true;
      root.classList.remove('is-del', 'is-gone');
      state.confirmCb = null;
    }, rm ? 50 : 240);
  }
  $('confirmNo').addEventListener('click', closeConfirm);
  $('confirmYes').addEventListener('click', function () {
    var cb = state.confirmCb;
    $('confirmRoot').classList.add('is-del');
    setTimeout(function () {
      if (cb) cb();
      closeConfirm();
    }, rm ? 120 : 750);
  });

  /* ── Log & Queue Rendering (#083 + #440) ────────────────────── */
  function addLog(message, level) {
    var log = $('logList');
    var li = document.createElement('li');
    if (level === 'warn') li.className = 'warn';
    else if (level === 'error') li.className = 'error';
    else if (message.indexOf('[OK]') === 0) li.className = 'ok';
    var t = document.createElement('time');
    t.textContent = nowTime();
    var sp = document.createElement('span');
    sp.textContent = message;
    li.appendChild(t);
    li.appendChild(sp);
    log.appendChild(li);
    while (log.children.length > 80) log.firstChild.remove();
    log.scrollTop = log.scrollHeight;
  }

  function renderQueue() {
    var items = Array.from(state.items.values());
    $('emptyState').hidden = items.length > 0;
    var list = $('queueList');
    list.innerHTML = '';

    var active = 0, done = 0, totalPct = 0, hasPending = false;
    items.forEach(function (it) {
      if (it.status === 'downloading' || it.status === 'processing') active++;
      if (it.status === 'done') done++;
      if (it.status === 'pending') hasPending = true;
      totalPct += it.status === 'done' ? 100 : (it.progress || 0);

      var card = document.createElement('div');
      card.className = 'q-item';
      card.innerHTML =
        '<div class="q-thumb"></div>' +
        '<div class="q-main">' +
        '<div class="q-title"></div>' +
        '<div class="q-meta">' +
        '<span class="q-badge"></span><span class="q-badge"></span>' +
        '<span class="q-status"></span><span class="q-spd"></span>' +
        '</div>' +
        '<div class="q-bar"><i></i></div>' +
        '</div>' +
        '<div class="q-actions"></div>';

      var thumb = card.querySelector('.q-thumb');
      if (it.thumbnail_url) {
        var img = document.createElement('img');
        img.src = it.thumbnail_url;
        img.alt = '';
        img.loading = 'lazy';
        thumb.appendChild(img);
      } else {
        thumb.textContent = it.mode_tag || 'VID';
      }

      card.querySelector('.q-title').textContent = it.title || it.url;
      var badges = card.querySelectorAll('.q-badge');
      badges[0].textContent = it.mode_tag || 'VID';
      badges[1].textContent = it.ext_tag || 'MP4';

      var stEl = card.querySelector('.q-status');
      stEl.className = 'q-status ' + it.status;
      var labelMap = {
        pending: tr('st_pending'),
        downloading: tr('st_downloading'),
        processing: tr('st_processing'),
        done: tr('st_done'),
        error: tr('st_error'),
        cancelled: tr('st_cancelled'),
      };
      stEl.textContent = it.status === 'error' && it.error_msg
        ? labelMap.error + ': ' + it.error_msg.slice(0, 44)
        : (labelMap[it.status] || it.status);

      var spd = [it.progress + '%', it.speed, it.eta].filter(Boolean).join(' · ');
      card.querySelector('.q-spd').textContent = it.status === 'done' ? '100%' : spd;

      var bar = card.querySelector('.q-bar');
      bar.className = 'q-bar ' + it.status;
      bar.firstChild.style.width = (it.status === 'done' ? 100 : (it.progress || 0)) + '%';

      var acts = card.querySelector('.q-actions');
      if (it.status === 'done') {
        var openBtn = document.createElement('button');
        openBtn.type = 'button'; openBtn.className = 'icon-btn'; openBtn.textContent = '↗'; openBtn.title = 'Open saved file';
        openBtn.addEventListener('click', function () {
          api('POST', '/api/open-dir', { path: it.output_path || $('dirInput').value.trim() }).catch(function (e) { toast('err', 'Open failed', e.message); });
        });
        acts.appendChild(openBtn);
      }
      if (it.status === 'downloading' || it.status === 'processing') {
        var cancelBtn = document.createElement('button');
        cancelBtn.type = 'button'; cancelBtn.className = 'icon-btn'; cancelBtn.textContent = '■'; cancelBtn.title = 'Cancel download';
        cancelBtn.addEventListener('click', function () { api('POST', '/api/queue/' + it.id + '/cancel').catch(function () {}); });
        acts.appendChild(cancelBtn);
      } else if (it.status === 'error' || it.status === 'cancelled') {
        var retryBtn = document.createElement('button');
        retryBtn.type = 'button'; retryBtn.className = 'icon-btn'; retryBtn.textContent = '↻'; retryBtn.title = 'Retry';
        retryBtn.addEventListener('click', function () { api('POST', '/api/queue/' + it.id + '/retry').catch(function (e) { toast('err', 'Retry failed', e.message); }); });
        acts.appendChild(retryBtn);
      }
      var rmBtn = document.createElement('button');
      rmBtn.type = 'button'; rmBtn.className = 'icon-btn'; rmBtn.textContent = '×'; rmBtn.title = 'Remove';
      rmBtn.addEventListener('click', function () { api('DELETE', '/api/queue/' + it.id).catch(function () {}); });
      acts.appendChild(rmBtn);
      list.appendChild(card);
    });

    // Update #083 aggregate bar
    var mon = $('queueMonitor'), pill = $('queuePill'), fill = $('queueFill');
    var stopBtn = $('btnStopAll');
    if (stopBtn) stopBtn.disabled = (active === 0 && !hasPending);
    var agg = items.length ? Math.round(totalPct / items.length) : 0;
    mon.classList.remove('is-queue', 'is-det', 'is-done', 'is-active');
    if (!items.length) {
      pill.textContent = tr('q_idle'); pill.style.setProperty('--c', 'var(--ux-ink-3)');
      $('queueMetaLeft').textContent = '0 ' + tr('q_targets'); $('queueMetaRight').textContent = '';
    } else if (active > 0) {
      mon.classList.add('is-det', 'is-active');
      fill.style.setProperty('--p', (agg / 100).toFixed(3));
      pill.textContent = tr('st_downloading') + ' · ' + active; pill.style.setProperty('--c', 'var(--ux-accent)');
      $('queueMetaLeft').textContent = done + '/' + items.length + ' ' + tr('st_done');
      $('queueMetaRight').textContent = agg + '%';
    } else if (hasPending) {
      mon.classList.add('is-queue');
      pill.textContent = tr('q_queued'); pill.style.setProperty('--c', 'var(--ux-warn)');
      $('queueMetaLeft').textContent = items.length + ' ' + tr('q_targets');
      $('queueMetaRight').textContent = done ? done + ' ' + tr('st_done') : '';
    } else if (done === items.length) {
      mon.classList.add('is-det', 'is-done');
      fill.style.setProperty('--p', '1');
      pill.textContent = tr('q_ready'); pill.style.setProperty('--c', 'var(--ux-mint)');
      $('queueMetaLeft').textContent = done + '/' + items.length + ' ' + tr('st_done');
      $('queueMetaRight').textContent = '100%';
    } else {
      mon.classList.add('is-det');
      fill.style.setProperty('--p', (agg / 100).toFixed(3));
      pill.textContent = tr('q_done_all'); pill.style.setProperty('--c', 'var(--ux-ink-2)');
      $('queueMetaLeft').textContent = done + '/' + items.length + ' ' + tr('st_done');
      $('queueMetaRight').textContent = agg + '%';
    }

    // Update #004 primary CTA state if bound to single download
    if (state.primaryJobId && state.items.has(state.primaryJobId)) {
      var pj = state.items.get(state.primaryJobId);
      var cta = $('dlCta'), btn = $('btnDownload');
      if (pj.status === 'downloading' || pj.status === 'processing') {
        cta.dataset.state = 'run';
        btn.style.setProperty('--p', ((pj.progress || 0) / 100).toFixed(3));
        btn.querySelector('.u004-pct').textContent = (pj.progress || 0) + '%';
        btn.querySelector('.u004-eta').textContent = pj.status === 'processing' ? 'Merging…' : (pj.eta || pj.speed || 'Downloading…');
      } else if (pj.status === 'done') {
        cta.dataset.state = 'fold';
        setTimeout(function () { if (cta.dataset.state === 'fold') cta.dataset.state = 'done'; }, rm ? 60 : 500);
        setTimeout(function () { cta.dataset.state = 'idle'; state.primaryJobId = null; }, rm ? 1200 : 2800);
      } else {
        cta.dataset.state = 'idle';
        state.primaryJobId = null;
      }
    }
  }

  /* ── Helpers for Config & Params ────────────────────────────── */
  function renderSubLangOptions(selectedVal) {
    if (!state.options || !state.selects.subLang) return;
    state.selects.subLang.setOptions(state.options.sub_langs.map(function (s) {
      if (!s.label) {
        return { value: s.index, badge: '--', label: tr('sub_placeholder'), color: 'var(--ux-ink-3)' };
      }
      return { value: s.index, badge: 'SUB', label: s.label, color: 'linear-gradient(140deg,#6A57F2,#119C72)' };
    }), selectedVal);
  }

  function updateModeHint() {
    var mode = state.tabGroups.format.getMode();
    var mTag = mode === 'thumb' ? 'IMG' : (mode === 'subs' ? 'SUB' : (mode === 'audio' ? 'AUD' : 'VID'));
    var ext = String(state.selects.container.getValue() || 'mp4').toUpperCase();
    $('dlModeHint').textContent = mTag + '/' + ext;
  }

  function syncFormatSelects(mode, preserveCfg) {
    if (!state.options) return;
    var isThumb = mode === 'thumb';
    var isSubs = mode === 'subs';
    var qSel = state.selects.quality, cSel = state.selects.container;
    var cfg = state.config || {};
    if (mode === 'video') {
      qSel.setLabel(tr('lbl_quality'));
      qSel.setOptions(state.options.qualities.map(function (q) {
        return { value: q.index, badge: q.index === 0 ? 'MAX' : 'HD', label: q.label, color: 'linear-gradient(140deg,#6A57F2,#2F8FE0)' };
      }), preserveCfg ? cfg.quality_index : 0);
      qSel.setDisabled(false);
      cSel.setOptions(state.options.video_containers.map(function (c) {
        return { value: c, badge: c.toUpperCase(), label: c.toUpperCase(), color: 'linear-gradient(140deg,#2F8FE0,#1FB89A)' };
      }), preserveCfg ? cfg.container : 'mp4');
    } else if (mode === 'audio') {
      qSel.setLabel(tr('lbl_bitrate'));
      qSel.setOptions(state.options.audio_bitrates.map(function (b) {
        return { value: b.index, badge: 'HQ', label: b.label, color: 'linear-gradient(140deg,#D6731E,#EAB308)' };
      }), preserveCfg ? cfg.audio_bitrate_index : 0);
      qSel.setDisabled(false);
      cSel.setOptions(state.options.audio_containers.map(function (c) {
        return { value: c, badge: c.toUpperCase(), label: c.toUpperCase(), color: 'linear-gradient(140deg,#D6731E,#D93A55)' };
      }), preserveCfg ? cfg.container : 'mp3');
    } else if (isSubs) {
      qSel.setLabel(tr('lbl_quality'));
      qSel.setOptions([{ value: 0, badge: 'SRT', label: tr('sub_only_quality'), color: 'var(--ux-accent)' }], 0);
      qSel.setDisabled(true);
      cSel.setOptions((state.options.sub_containers || ['srt', 'vtt', 'ass', 'lrc']).map(function (c) {
        return { value: c, badge: c.toUpperCase(), label: c.toUpperCase(), color: 'linear-gradient(140deg,#6A57F2,#119C72)' };
      }), preserveCfg ? cfg.container : 'srt');
    } else {
      qSel.setLabel(tr('lbl_quality'));
      qSel.setOptions([{ value: 0, badge: 'MAX', label: 'Source max resolution', color: 'var(--ux-mint)' }], 0);
      qSel.setDisabled(true);
      cSel.setOptions(state.options.thumb_containers.map(function (c) {
        return { value: c, badge: c.toUpperCase(), label: c.toUpperCase(), color: 'linear-gradient(140deg,#119C72,#2F8FE0)' };
      }), preserveCfg ? cfg.container : 'jpg');
    }
    var disableChecks = isThumb || isSubs;
    ['lblSubs', 'lblThumb', 'lblMeta'].forEach(function (id) { $(id).classList.toggle('is-disabled', disableChecks); });
    ['chkSubs', 'chkThumb', 'chkMeta'].forEach(function (id) { $(id).disabled = disableChecks; });
    state.selects.subLang.setDisabled(isThumb || (!isSubs && !$('chkSubs').checked));
    updateModeHint();
  }

  function currentParams() {
    var mode = state.tabGroups.format.getMode();
    var cMode = state.tabGroups.cookies.getMode();
    var manualProf = $('manualProfileInput').value.trim();
    var selProf = state.selects.profile.getValue() || '';
    return {
      save_path: $('dirInput').value.trim(),
      format_mode: mode,
      quality_index: mode === 'video' ? Number(state.selects.quality.getValue() || 0) : (state.config ? state.config.quality_index : 0),
      audio_bitrate_index: mode === 'audio' ? Number(state.selects.quality.getValue() || 0) : (state.config ? state.config.audio_bitrate_index : 0),
      container: state.selects.container.getValue(),
      sub_lang_index: Number(state.selects.subLang.getValue() || 0),
      chk_subs: $('chkSubs').checked,
      chk_thumb: $('chkThumb').checked,
      chk_meta: $('chkMeta').checked,
      chk_overwrite: $('chkOverwrite').checked,
      cookies_mode: cMode,
      cookies_browser: state.selects.browser.getValue() || 'firefox',
      cookies_profile: manualProf || selProf,
      theme: document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light',
      lang: state.langChosen ? state.lang : '',
    };
  }

  var saveTimer = 0;
  function persistConfig() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(function () {
      var p = currentParams();
      state.config = Object.assign({}, state.config, p);
      api('POST', '/api/config', p).catch(function () {});
    }, 180);
  }

  function updateCookiePane(mode) {
    $('cookiePaneNone').hidden = mode !== 'none';
    $('cookiePaneBrowser').hidden = mode !== 'browser';
    $('cookiePaneFile').hidden = mode !== 'file';
    updateChromiumHint();
  }

  function updateChromiumHint() {
    var b = state.selects.browser ? state.selects.browser.getValue() : 'firefox';
    $('chromiumHint').hidden = b === 'firefox' || state.tabGroups.cookies.getMode() !== 'browser';
  }

  function loadBrowserProfiles(browser, preferred) {
    api('GET', '/api/cookies/profiles?browser=' + encodeURIComponent(browser)).then(function (data) {
      var list = [{ value: '', badge: 'AUTO', label: 'Default profile', color: 'var(--ux-ink-3)' }];
      (data.profiles || []).forEach(function (p) {
        list.push({ value: p.id, badge: 'PRO', label: p.label, sub: p.id, color: 'linear-gradient(140deg,#119C72,#2F8FE0)' });
      });
      state.selects.profile.setOptions(list, preferred || '');
    }).catch(function () {
      state.selects.profile.setOptions([{ value: '', badge: 'AUTO', label: 'Default profile', color: 'var(--ux-ink-3)' }], '');
    });
  }

  function renderCookieFileStatus(st) {
    state.cookieFile = st || { present: false, filename: '', count: 0, size: 0 };
    $('cookieActiveBar').hidden = !state.cookieFile.present;
    if (state.cookieFile.present) {
      $('cookieFileName').textContent = state.cookieFile.filename || 'cookies.txt';
      $('cookieFileMeta').textContent = state.cookieFile.count + ' cookies';
    }
  }

  /* ── #432 cookies.txt Upload ────────────────────────────────── */
  function initCookieUpload() {
    var root = $('cookieDrop'), dz = $('cookieDz'), fileInput = $('cookieFileInput');
    var ring = root.querySelector('.u432-ring .pg'), nm = $('cookieUploadName'), live = $('cookieUploadLive');
    var busy = false;

    function handleFile(f) {
      if (busy || !f) return;
      busy = true;
      root.classList.remove('is-done', 'is-out', 'is-err', 'is-drag');
      root.classList.add('is-up');
      ring.style.strokeDashoffset = 200;
      nm.textContent = f.name + ' · validating…';

      if (f.size > 5 * 1024 * 1024) {
        fail('File exceeds 5 MB limit');
        return;
      }
      var reader = new FileReader();
      reader.onload = function () {
        ring.style.strokeDashoffset = 100;
        api('POST', '/api/cookies/upload', { filename: f.name, content: String(reader.result || '') })
          .then(function (data) {
            ring.style.strokeDashoffset = 0;
            root.classList.add('is-done');
            nm.textContent = f.name + ' · ' + data.cookie_file.count + ' cookies';
            live.textContent = 'Cookies uploaded';
            renderCookieFileStatus(data.cookie_file);
            toast('ok', 'cookies.txt saved', data.cookie_file.count + ' entries validated');
            resetSoon();
          })
          .catch(function (err) {
            fail(err.message);
          });
      };
      reader.onerror = function () { fail('Could not read file'); };
      reader.readAsText(f, 'utf-8');
    }

    function fail(msg) {
      root.classList.add('is-err');
      nm.textContent = msg;
      live.textContent = msg;
      toast('err', 'Invalid cookies.txt', msg);
      resetSoon();
    }

    function resetSoon() {
      setTimeout(function () {
        root.classList.add('is-out');
        setTimeout(function () {
          root.classList.remove('is-up', 'is-done', 'is-out', 'is-err');
          busy = false;
        }, rm ? 60 : 320);
      }, rm ? 700 : 1400);
    }

    dz.addEventListener('click', function (e) { if (!busy && e.target !== fileInput) fileInput.click(); });
    dz.addEventListener('keydown', function (e) { if ((e.key === 'Enter' || e.key === ' ') && !busy) { e.preventDefault(); fileInput.click(); } });
    fileInput.addEventListener('change', function () { handleFile(fileInput.files[0]); fileInput.value = ''; });
    var depth = 0;
    dz.addEventListener('dragenter', function (e) { e.preventDefault(); depth++; if (!busy) root.classList.add('is-drag'); });
    dz.addEventListener('dragover', function (e) { e.preventDefault(); });
    dz.addEventListener('dragleave', function () { depth = Math.max(0, depth - 1); if (!depth) root.classList.remove('is-drag'); });
    dz.addEventListener('drop', function (e) { e.preventDefault(); depth = 0; root.classList.remove('is-drag'); if (e.dataTransfer && e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]); });
  }

  /* ── #238 Environment health widget ─────────────────────────── */
  function renderHealth(data) {
    state.lastHealth = data;
    var env = data.env || {};
    var warns = env.warnings || [];
    var btn = $('envBtn'), pop = $('envPop');
    btn.classList.toggle('is-warn', warns.length > 0);
    $('envLabel').textContent = warns.length ? warns.length + ' ' + tr('env_warn') : tr('env_ok');
    var rows = [
      ['yt-dlp', env.yt_dlp && env.yt_dlp.ok, env.yt_dlp ? env.yt_dlp.version : 'missing'],
      ['yt-dlp-ejs', env.yt_dlp_ejs && env.yt_dlp_ejs.ok, env.yt_dlp_ejs && env.yt_dlp_ejs.version ? env.yt_dlp_ejs.version : 'missing'],
      ['FFmpeg', env.ffmpeg && env.ffmpeg.ok, env.ffmpeg && env.ffmpeg.ok ? 'ready' : 'missing'],
      ['JS Runtime', env.js_runtimes && env.js_runtimes.ok, env.js_runtimes && env.js_runtimes.available.length ? env.js_runtimes.available.join(', ') : 'none'],
    ];
    pop.innerHTML = '';
    rows.forEach(function (r) {
      var d = document.createElement('div');
      d.className = 'u238-row';
      var dot = document.createElement('i');
      if (!r[1]) dot.className = 'w';
      var b = document.createElement('b'); b.textContent = r[0];
      var em = document.createElement('em'); em.textContent = r[2];
      d.appendChild(dot); d.appendChild(b); d.appendChild(em);
      pop.appendChild(d);
    });
    warns.forEach(function (w, i) { showAlert('env-' + i, 'warn', 'Environment warning', w); });
  }
  $('envBtn').addEventListener('click', function () {
    var pop = $('envPop'), on = pop.hidden;
    pop.hidden = !on;
    $('envBtn').setAttribute('aria-expanded', String(on));
  });
  document.addEventListener('pointerdown', function (e) {
    if (!$('envWidget').contains(e.target)) { $('envPop').hidden = true; $('envBtn').setAttribute('aria-expanded', 'false'); }
  });

  /* ── Scan / Playlist / Batch / Download ─────────────────────── */
  function scanUrl() {
    var url = $('urlInput').value.trim();
    if (!urlField.check(true)) return;
    $('btnScan').disabled = true;
    $('btnScan').textContent = 'Scanning…';
    $('previewTitle').textContent = 'Scanning target metadata…';
    addLog('[NET] Scanning ' + url);
    var p = currentParams();
    api('POST', '/api/scan', {
      url: url,
      cookies_mode: p.cookies_mode,
      cookies_browser: p.cookies_browser,
      cookies_profile: p.cookies_profile,
    }).then(function (info) {
      $('btnScan').disabled = false;
      $('btnScan').textContent = 'Scan';
      state.scannedUrl = url;
      if (info.type === 'playlist') {
        $('previewTitle').textContent = '[Playlist] ' + info.title + ' (' + info.count + ' items)';
        $('chipTime').textContent = '--:--';
        $('chipSrc').textContent = info.uploader || '--';
        $('chipViews').textContent = info.count + ' items';
        openPlaylistModal(info);
        toast('info', 'Playlist detected', info.count + ' items found');
        return;
      }
      state.scanned = info;
      $('previewTitle').textContent = info.title;
      $('chipTime').textContent = fmtDur(info.duration);
      $('chipSrc').textContent = info.uploader || '--';
      $('chipViews').textContent = fmtViews(info.view_count);
      var tb = $('thumbBox');
      tb.innerHTML = '';
      if (info.thumbnail_url) {
        var img = document.createElement('img');
        img.src = info.thumbnail_url;
        img.alt = info.title;
        tb.appendChild(img);
      } else {
        tb.textContent = 'NO THUMB';
      }
      addLog('[OK] Target acquired: ' + info.title);
      toast('ok', 'Scan complete', info.title);
    }).catch(function (err) {
      $('btnScan').disabled = false;
      $('btnScan').textContent = 'Scan';
      $('previewTitle').textContent = 'Scan failed';
      addLog('[ERR] ' + err.message, 'error');
      showAlert('scan-err', 'err', 'Cannot retrieve target', 'Check cookies/login status or URL.', err.message);
      toast('err', 'Scan failed', err.message.slice(0, 60));
    });
  }

  function openPlaylistModal(info) {
    state.playlistEntries = info.entries || [];
    $('playlistTitle').textContent = info.title + ' (' + state.playlistEntries.length + ')';
    var list = $('plList');
    list.innerHTML = '';
    state.playlistEntries.forEach(function (e, i) {
      var lbl = document.createElement('label');
      lbl.className = 'pl-row';
      var cb = document.createElement('input');
      cb.type = 'checkbox'; cb.checked = true; cb.dataset.idx = String(i);
      var sp = document.createElement('span'); sp.textContent = e.title || e.url;
      var sm = document.createElement('small'); sm.textContent = fmtDur(e.duration);
      lbl.appendChild(cb); lbl.appendChild(sp); lbl.appendChild(sm);
      list.appendChild(lbl);
    });
    $('playlistModal').hidden = false;
  }

  function enqueueSingle(startNow) {
    var url = $('urlInput').value.trim();
    if (!urlField.check(true)) return;
    var p = currentParams();
    if ((p.format_mode === 'subs' || ((p.format_mode === 'video' || p.format_mode === 'audio') && p.chk_subs)) && !p.sub_lang_index) {
      toast('warn', tr('sub_pick_err'));
      return;
    }
    var info = state.scanned && state.scannedUrl === url ? state.scanned : null;
    api('POST', '/api/queue', {
      url: url,
      title: info ? info.title : url,
      duration: info ? info.duration : null,
      thumbnail_url: info ? info.thumbnail_url : null,
      params: p,
      start_immediately: !!startNow,
    }).then(function (data) {
      var added = (data.added || [])[0];
      if (added && startNow) {
        state.primaryJobId = added.id;
        $('dlCta').dataset.state = 'run';
      }
      toast('ok', startNow ? 'Download started' : 'Added to queue', added ? added.title : url);
    }).catch(function (err) {
      toast('err', 'Queue error', err.message);
      addLog('[ERR] ' + err.message, 'error');
    });
  }

  /* ── SSE Realtime Connection ────────────────────────────────── */
  function connectSSE() {
    var es = new EventSource('/api/events');
    es.addEventListener('snapshot', function (ev) {
      var d = JSON.parse(ev.data);
      state.items.clear();
      (d.items || []).forEach(function (it) { state.items.set(it.id, it); });
      if (d.cookie_file) renderCookieFileStatus(d.cookie_file);
      renderQueue();
    });
    es.addEventListener('queue_update', function (ev) {
      var it = JSON.parse(ev.data);
      state.items.set(it.id, it);
      renderQueue();
    });
    es.addEventListener('queue_removed', function (ev) {
      var d = JSON.parse(ev.data);
      state.items.delete(d.id);
      renderQueue();
    });
    es.addEventListener('progress', function (ev) {
      var p = JSON.parse(ev.data);
      var it = state.items.get(p.id);
      if (it) {
        it.progress = p.progress; it.speed = p.speed; it.eta = p.eta; it.status = p.status;
        renderQueue();
      }
    });
    es.addEventListener('log', function (ev) {
      var l = JSON.parse(ev.data);
      addLog(l.message, l.level);
    });
  }

  /* ── Bootstrap ──────────────────────────────────────────────── */
  var storedTheme = null, storedLang = null;
  try { storedTheme = localStorage.getItem('ktb-theme'); storedLang = localStorage.getItem('ktb-lang'); } catch (_) {}
  if (storedTheme) applyTheme(storedTheme);
  if (storedLang === 'en' || storedLang === 'vi') { state.lang = storedLang; state.langChosen = true; }

  var urlField = initNotched('urlField', function (v) {
    return isValidHttpUrl(v) ? true : tr('url_invalid');
  });
  var dirField = initNotched('dirField');

  state.tabGroups.format = initTabs('formatTabs', function (mode) {
    syncFormatSelects(mode, false);
    persistConfig();
  });
  state.tabGroups.cookies = initTabs('cookieTabs', function (mode) {
    updateCookiePane(mode);
    persistConfig();
  });

  state.selects.quality = createSelect('selQualityMount', 'Quality', [], persistConfig);
  state.selects.container = createSelect('selContainerMount', 'Container', [], function () { updateModeHint(); persistConfig(); });
  state.selects.subLang = createSelect('selSubLangMount', 'Subtitles', [], persistConfig);
  state.selects.browser = createSelect('selBrowserMount', 'Browser', [], function (b) {
    updateChromiumHint();
    loadBrowserProfiles(b, '');
    persistConfig();
  });
  state.selects.profile = createSelect('selProfileMount', 'Profile', [], persistConfig);

  initCookieUpload();

  // Wire buttons & shortcuts
  $('langToggle').addEventListener('click', function () {
    applyLang(state.lang === 'vi' ? 'en' : 'vi', true);
    persistConfig();
  });
  $('btnPickEn').addEventListener('click', function () {
    applyLang('en', true);
    $('langModal').hidden = true;
    persistConfig();
  });
  $('btnPickVi').addEventListener('click', function () {
    applyLang('vi', true);
    $('langModal').hidden = true;
    persistConfig();
  });
  $('themeToggle').addEventListener('click', function () {
    var next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme(next, this);
    persistConfig();
  });
  $('btnScan').addEventListener('click', scanUrl);
  $('urlInput').addEventListener('keydown', function (e) { if (e.key === 'Enter') scanUrl(); });
  $('btnPaste').addEventListener('click', function () {
    if (!navigator.clipboard || !navigator.clipboard.readText) { toast('warn', 'Clipboard unavailable', 'Press Ctrl+V in URL box'); return; }
    navigator.clipboard.readText().then(function (txt) {
      var lines = txt.split(/\r?\n/).map(function (s) { return s.trim(); }).filter(Boolean);
      if (lines.length > 1) {
        $('batchTextarea').value = lines.join('\n');
        $('batchModal').hidden = false;
      } else if (lines.length === 1) {
        $('urlInput').value = lines[0];
        urlField.lift(); urlField.check(true);
      }
    }).catch(function () { toast('warn', 'Clipboard blocked', 'Press Ctrl+V in URL box'); });
  });
  $('btnBatch').addEventListener('click', function () { $('batchModal').hidden = false; $('batchTextarea').focus(); });
  $('btnEmptyBatch').addEventListener('click', function () { $('batchModal').hidden = false; $('batchTextarea').focus(); });
  $('btnBatchCancel').addEventListener('click', function () { $('batchModal').hidden = true; });
  $('btnBatchSubmit').addEventListener('click', function () {
    var seen = new Set();
    var items = $('batchTextarea').value.split(/\r?\n/).map(function (s) { return s.trim(); })
      .filter(function (u) { if (!u || seen.has(u) || !isValidHttpUrl(u)) return false; seen.add(u); return true; })
      .map(function (u) { return { url: u, title: u }; });
    if (!items.length) { toast('warn', 'No valid URLs', 'Use http:// or https:// lines'); return; }
    api('POST', '/api/queue', { items: items, params: currentParams() })
      .then(function () {
        $('batchModal').hidden = true;
        $('batchTextarea').value = '';
        toast('ok', 'Batch imported', items.length + ' target(s) queued');
      })
      .catch(function (err) { toast('err', 'Batch failed', err.message); });
  });

  $('btnPlAll').addEventListener('click', function () { $('plList').querySelectorAll('input').forEach(function (c) { c.checked = true; }); });
  $('btnPlNone').addEventListener('click', function () { $('plList').querySelectorAll('input').forEach(function (c) { c.checked = false; }); });
  $('btnPlCancel').addEventListener('click', function () { $('playlistModal').hidden = true; });
  $('btnPlAdd').addEventListener('click', function () {
    var selected = [];
    $('plList').querySelectorAll('input:checked').forEach(function (c) {
      var e = state.playlistEntries[Number(c.dataset.idx)];
      if (e && e.url) selected.push({ url: e.url, title: e.title, duration: e.duration, thumbnail_url: e.thumbnail_url });
    });
    if (!selected.length) { toast('warn', 'Select at least 1 item'); return; }
    api('POST', '/api/queue', { items: selected, params: currentParams() })
      .then(function () {
        $('playlistModal').hidden = true;
        toast('ok', 'Playlist queued', selected.length + ' target(s) added');
      })
      .catch(function (err) { toast('err', 'Playlist enqueue failed', err.message); });
  });

  $('btnBrowse').addEventListener('click', function () {
    api('POST', '/api/browse-dir', { initial_dir: $('dirInput').value.trim() }).then(function (d) {
      if (d.path) { $('dirInput').value = d.path; dirField.lift(); persistConfig(); }
    }).catch(function () {});
  });
  $('btnOpenDir').addEventListener('click', function () {
    api('POST', '/api/open-dir', { path: $('dirInput').value.trim() }).catch(function (e) { toast('err', 'Open folder failed', e.message); });
  });
  $('btnAddQueue').addEventListener('click', function () { enqueueSingle(false); });
  $('btnDownload').addEventListener('click', function () {
    if ($('dlCta').dataset.state === 'run' && state.primaryJobId) {
      api('POST', '/api/queue/' + state.primaryJobId + '/cancel').catch(function () {});
      return;
    }
    enqueueSingle(true);
  });
  $('btnStartQueue').addEventListener('click', function () {
    api('POST', '/api/queue/start').then(function (d) {
      toast(d.started ? 'info' : 'warn', d.started ? 'Queue started' : 'Nothing to start', d.started ? d.started + ' active' : 'No standby targets');
    }).catch(function (e) { toast('err', 'Start failed', e.message); });
  });
  $('btnStopAll').addEventListener('click', function () {
    api('POST', '/api/queue/stop').then(function (d) {
      state.primaryJobId = null;
      $('dlCta').dataset.state = 'idle';
      if (d.stopped > 0) toast('warn', tr('stopped_title'), d.stopped + ' ' + tr('stopped_sub'));
    }).catch(function (e) { toast('err', 'Stop failed', e.message); });
  });
  $('btnClearQueue').addEventListener('click', function () {
    var fin = Array.from(state.items.values()).filter(function (i) { return i.status === 'done' || i.status === 'error' || i.status === 'cancelled'; });
    if (!fin.length) { toast('info', tr('q_idle')); return; }
    openConfirm(tr('confirm_clear_t'), tr('confirm_clear_d'), tr('btn_clear'), function () {
      api('POST', '/api/queue/clear').catch(function () {});
    });
  });
  $('btnRemoveCookie').addEventListener('click', function () {
    openConfirm(tr('confirm_cookie_t'), tr('confirm_cookie_d'), tr('btn_remove'), function () {
      api('DELETE', '/api/cookies/upload').then(function (d) {
        renderCookieFileStatus(d.cookie_file);
        toast('info', tr('confirm_cookie_t'));
      }).catch(function () {});
    });
  });
  $('btnClearLog').addEventListener('click', function () { $('logList').innerHTML = ''; });

  ['chkSubs', 'chkThumb', 'chkMeta', 'chkOverwrite'].forEach(function (id) {
    $(id).addEventListener('change', function () {
      if (id === 'chkSubs') {
        var mode = state.tabGroups.format.getMode();
        state.selects.subLang.setDisabled(mode === 'thumb' || (mode !== 'subs' && !$('chkSubs').checked));
      }
      persistConfig();
    });
  });
  $('dirInput').addEventListener('change', persistConfig);
  $('manualProfileInput').addEventListener('change', persistConfig);

  // Escape closes modals
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    if (!$('confirmBackdrop').hidden) closeConfirm();
    else if (!$('batchModal').hidden) $('batchModal').hidden = true;
    else if (!$('playlistModal').hidden) $('playlistModal').hidden = true;
    else if (!$('envPop').hidden) { $('envPop').hidden = true; $('envBtn').setAttribute('aria-expanded', 'false'); }
  });

  // Load config & environment health
  Promise.all([api('GET', '/api/config'), api('GET', '/api/health')]).then(function (res) {
    var cfgData = res[0], healthData = res[1];
    state.config = cfgData.config;
    state.options = cfgData.options;
    renderCookieFileStatus(cfgData.cookie_file);
    renderHealth(healthData);

    if (!storedTheme && state.config.theme) applyTheme(state.config.theme);
    var chosenLang = (storedLang === 'en' || storedLang === 'vi') ? storedLang : ((state.config.lang === 'en' || state.config.lang === 'vi') ? state.config.lang : '');
    if (chosenLang) {
      applyLang(chosenLang, true);
    } else {
      applyLang('en', false);
    }
    $('dirInput').value = state.config.save_path || '';
    dirField.lift();
    $('chkSubs').checked = !!state.config.chk_subs;
    $('chkThumb').checked = !!state.config.chk_thumb;
    $('chkMeta').checked = state.config.chk_meta !== false;
    $('chkOverwrite').checked = !!state.config.chk_overwrite;
    $('manualProfileInput').value = '';

    renderSubLangOptions(state.config.sub_lang_index || 0);

    var browserColors = {
      firefox: 'linear-gradient(140deg,#F97316,#E11D48)',
      chrome: 'linear-gradient(140deg,#3B82F6,#10B981)',
      edge: 'linear-gradient(140deg,#0EA5E9,#6366F1)',
      brave: 'linear-gradient(140deg,#FB7185,#F97316)',
    };
    state.selects.browser.setOptions(state.options.browsers.map(function (b) {
      return { value: b, badge: b.slice(0, 2).toUpperCase(), label: b.charAt(0).toUpperCase() + b.slice(1), color: browserColors[b] || 'var(--ux-accent)' };
    }), state.config.cookies_browser);

    state.tabGroups.format.setMode(state.config.format_mode || 'video', true);
    syncFormatSelects(state.config.format_mode || 'video', true);
    state.tabGroups.cookies.setMode(state.config.cookies_mode || 'none', true);
    updateCookiePane(state.config.cookies_mode || 'none');
    loadBrowserProfiles(state.config.cookies_browser || 'firefox', state.config.cookies_profile || '');
    applyLang(chosenLang || 'en', !!chosenLang);
    if (!chosenLang) {
      $('langModal').hidden = false;
      $('btnPickEn').focus({ preventScroll: true });
    }
    connectSSE();
  }).catch(function (err) {
    showAlert('boot-err', 'err', 'Could not reach local backend', 'Restart KTB Media Downloader via run.bat.', err.message);
  });
})();
