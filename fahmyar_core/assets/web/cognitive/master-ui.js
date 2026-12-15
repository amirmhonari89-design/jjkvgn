(() => {
  'use strict';

  const root = document.documentElement;
  const shell = document.getElementById('fyShell');
  const sidebar = document.getElementById('sidebar');
  const scrim = document.getElementById('scrim');
  const welcome = document.getElementById('welcome');
  const messageList = document.getElementById('messageList');
  const dialog = document.getElementById('fyDialog');
  const dialogTitle = document.getElementById('fyDialogTitle');
  const dialogContent = document.getElementById('fyDialogContent');
  const themeToggle = document.getElementById('themeToggle');
  const ambientLabel = document.getElementById('fyAmbientLabel');
  const motionToggle = document.getElementById('ambientMotionToggle');

  if (!shell || !sidebar || !welcome || !messageList) return;

  const AudioContext = window.AudioContext || window.webkitAudioContext;
  const audioSetting = { context: null, enabled: false, volume: 0.42, master: null, state: 'idle' };
  try {
    const storedVolume = localStorage.getItem('fahmyar-sound-volume');
    if (storedVolume !== null && Number.isFinite(Number(storedVolume))) {
      audioSetting.volume = Math.min(1, Math.max(0, Number(storedVolume)));
    }
  } catch (_) { /* Storage is optional. */ }

  function applyAudioLevel() {
    if (!audioSetting.master || !audioSetting.context) return;
    const gains = { thinking: 1.25, streaming: 1.12, focused: 0.78, success: 1.05, error: 0.66, offline: 0.62, 'provider-disabled': 0.68 };
    const scale = audioSetting.enabled ? 0.018 * audioSetting.volume * (gains[audioSetting.state] || 0.82) : 0;
    audioSetting.master.gain.setTargetAtTime(scale, audioSetting.context.currentTime, 0.22);
  }

  async function setAudioEnabled(enabled, statusNode, button) {
    if (enabled && !AudioContext) {
      if (statusNode) statusNode.textContent = 'این مرورگر از Web Audio پشتیبانی نمی‌کند.';
      return;
    }
    if (enabled) {
      try {
        if (!audioSetting.context) {
          audioSetting.context = new AudioContext();
          audioSetting.master = audioSetting.context.createGain();
          audioSetting.master.gain.value = 0;
          audioSetting.master.connect(audioSetting.context.destination);
          const low = audioSetting.context.createOscillator();
          const high = audioSetting.context.createOscillator();
          const filter = audioSetting.context.createBiquadFilter();
          low.type = 'triangle';
          low.frequency.value = 110;
          high.type = 'sine';
          high.frequency.value = 164.81;
          filter.type = 'lowpass';
          filter.frequency.value = 520;
          low.connect(filter);
          high.connect(filter);
          filter.connect(audioSetting.master);
          low.start();
          high.start();
        }
        await audioSetting.context.resume();
        audioSetting.enabled = true;
        if (statusNode) statusNode.textContent = 'صدای محیطی روشن است و فقط در همین صفحه پخش می‌شود.';
      } catch (error) {
        audioSetting.enabled = false;
        if (statusNode) statusNode.textContent = 'فعال‌سازی صدا انجام نشد؛ اجازهٔ مرورگر را بررسی کن.';
      }
    } else {
      audioSetting.enabled = false;
      if (statusNode) statusNode.textContent = 'صدا خاموش است.';
    }
    if (button) button.setAttribute('aria-checked', String(audioSetting.enabled));
    if (!audioSetting.enabled && audioSetting.context?.state === 'running') {
      await audioSetting.context.suspend();
    }
    applyAudioLevel();
  }

  function playUiCue() {
    if (!audioSetting.enabled || !audioSetting.context || audioSetting.volume === 0) return;
    const context = audioSetting.context;
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    const start = context.currentTime;
    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(660, start);
    oscillator.frequency.exponentialRampToValueAtTime(520, start + 0.075);
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(0.008 * audioSetting.volume, start + 0.012);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.095);
    oscillator.connect(gain);
    gain.connect(audioSetting.master);
    oscillator.start(start);
    oscillator.stop(start + 0.1);
  }

  function makeAudioSettings() {
    return `
      <section class="fy-audio-setting" aria-label="تنظیمات صدا">
        <div class="fy-audio-setting-head"><div><strong>صدای محیطی</strong><small>صدای ظریف و نشانه‌های کوتاه رابط</small></div>
          <button id="fyAudioToggle" type="button" class="fy-switch" role="switch" aria-checked="false" aria-label="روشن یا خاموش کردن صدا"><span></span></button>
        </div>
        <label for="fyAudioVolume">بلندی صدا <input id="fyAudioVolume" type="range" min="0" max="1" step="0.01" value="${audioSetting.volume}" aria-valuetext="${Math.round(audioSetting.volume * 100)} درصد"></label>
        <p class="fy-audio-status" id="fyAudioStatus" role="status" aria-live="polite">${AudioContext ? 'صدا خاموش است. برای فعال‌سازی، کلید را روشن کن.' : 'این مرورگر از Web Audio پشتیبانی نمی‌کند.'}</p>
      </section>`;
  }

  const stateLabels = {
    idle: 'آمادهٔ دریافت پیام',
    focused: 'در انتظار پیام شما',
    thinking: 'در حال پردازش درخواست',
    streaming: 'در حال دریافت پاسخ',
    success: 'پاسخ دریافت شد',
    error: 'در دریافت پاسخ خطا رخ داد',
    offline: 'ارتباط با سرور برقرار نیست',
    'provider-disabled': 'مدل هوش مصنوعی پیکربندی نشده'
  };

  const transitions = {
    idle: new Set(['focused', 'thinking', 'success', 'error', 'offline', 'provider-disabled']),
    focused: new Set(['idle', 'thinking', 'success', 'error', 'offline', 'provider-disabled']),
    thinking: new Set(['idle', 'focused', 'streaming', 'success', 'error', 'offline', 'provider-disabled']),
    streaming: new Set(['idle', 'focused', 'success', 'error', 'offline', 'provider-disabled']),
    success: new Set(['idle', 'focused', 'thinking', 'error', 'offline', 'provider-disabled']),
    error: new Set(['idle', 'focused', 'thinking', 'offline', 'provider-disabled']),
    offline: new Set(['idle', 'focused', 'thinking', 'error', 'provider-disabled']),
    'provider-disabled': new Set(['idle', 'focused', 'thinking', 'error', 'offline'])
  };

  let currentAmbient = root.dataset.ambientState || 'idle';
  let pointerFrame = 0;

  function setAmbientState(next, detail = {}) {
    if (!Object.prototype.hasOwnProperty.call(stateLabels, next)) return;
    const allowed = transitions[currentAmbient];
    if (next !== currentAmbient && allowed && !allowed.has(next)) return;
    currentAmbient = next;
    root.dataset.ambientState = next;
    shell.dataset.ambientState = next;
    if (ambientLabel) ambientLabel.textContent = stateLabels[next];
    if (detail.announce && ambientLabel) ambientLabel.setAttribute('aria-label', stateLabels[next]);
  }

  window.addEventListener('fahmyar:ambient', (event) => {
    const state = event.detail?.state;
    if (state) {
      setAmbientState(state, event.detail);
      audioSetting.state = state;
      applyAudioLevel();
    }
  });

  const updateScreenMode = () => {
    const active = welcome.hidden || messageList.children.length > 0;
    shell.classList.toggle('has-conversation', active);
    root.classList.toggle('fy-conversation-mode', active);
    root.classList.toggle('fy-home-mode', !active);
    if (active) closeSidebar();
  };

  const screenObserver = new MutationObserver(updateScreenMode);
  screenObserver.observe(welcome, { attributes: true, attributeFilter: ['hidden'] });
  screenObserver.observe(messageList, { childList: true });
  updateScreenMode();

  function closeSidebar() {
    sidebar.classList.remove('is-open', 'open');
    scrim?.classList.remove('is-visible', 'show');
  }

  document.getElementById('openSidebar')?.addEventListener('click', () => {
    sidebar.classList.add('is-open', 'open');
    scrim?.classList.add('is-visible', 'show');
  });
  document.getElementById('closeSidebar')?.addEventListener('click', closeSidebar);
  scrim?.addEventListener('click', closeSidebar);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') closeSidebar();
  });

  const setTheme = (theme) => {
    const safeTheme = theme === 'dark' ? 'dark' : 'light';
    root.dataset.theme = safeTheme;
    try { localStorage.setItem('fahmyar-theme', safeTheme); } catch (_) { /* Storage is optional. */ }
    if (themeToggle) {
      themeToggle.setAttribute('aria-pressed', String(safeTheme === 'dark'));
      themeToggle.setAttribute('title', safeTheme === 'dark' ? 'تغییر به پوستهٔ روشن' : 'تغییر به پوستهٔ تاریک');
    }
    document.querySelectorAll('[data-set-theme]').forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.setTheme === safeTheme));
    });
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = safeTheme === 'dark' ? '#071b32' : '#f4e9df';
  };

  let savedTheme = 'light';
  try { savedTheme = localStorage.getItem('fahmyar-theme') || 'light'; } catch (_) { /* Storage is optional. */ }
  setTheme(savedTheme);
  themeToggle?.addEventListener('click', () => setTheme(root.dataset.theme === 'dark' ? 'light' : 'dark'));

  const prefersReduced = window.matchMedia?.('(prefers-reduced-motion: reduce)');
  function setMotionEnabled(enabled) {
    const safe = Boolean(enabled) && !prefersReduced?.matches;
    root.classList.toggle('fy-motion-paused', !safe);
    document.querySelectorAll('.fy-motion-setting .fy-switch').forEach((node) => node.setAttribute('aria-checked', String(safe)));
    try { localStorage.setItem('fahmyar-ambient-motion', enabled ? 'on' : 'off'); } catch (_) { /* Storage is optional. */ }
  }
  let savedMotion = true;
  try { savedMotion = localStorage.getItem('fahmyar-ambient-motion') !== 'off'; } catch (_) { /* Storage is optional. */ }
  setMotionEnabled(savedMotion);
  motionToggle?.addEventListener('click', () => {
    const currentlyEnabled = motionToggle.getAttribute('aria-checked') === 'true';
    setMotionEnabled(!currentlyEnabled);
  });
  prefersReduced?.addEventListener?.('change', () => {
    let desired = true;
    try { desired = localStorage.getItem('fahmyar-ambient-motion') !== 'off'; } catch (_) { /* no-op */ }
    setMotionEnabled(desired);
  });

  const showDialog = (title, html) => {
    if (!dialog || !dialogTitle || !dialogContent) return;
    dialogTitle.textContent = title;
    dialogContent.innerHTML = html;
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
  };

  document.getElementById('openSettings')?.addEventListener('click', () => {
    showDialog('تنظیمات نمایش', `
      <p>پوسته و حرکت‌های محیطی را متناسب با ترجیحت تنظیم کن. این انتخاب‌ها فقط در همین مرورگر نگهداری می‌شوند.</p>
      <div class="fy-theme-options">
        <button type="button" data-set-theme="light" class="fy-theme-option"><span class="fy-theme-swatch light"></span><strong>روشن</strong><small>عاجی و لاجوردی</small></button>
        <button type="button" data-set-theme="dark" class="fy-theme-option"><span class="fy-theme-swatch dark"></span><strong>تاریک</strong><small>سرمه‌ای و فیروزه‌ای</small></button>
      </div>
      <div class="fy-motion-setting"><div><strong>حرکت‌های محیطی</strong><small>نورپردازی و ریزحرکت‌های ظریف رابط</small></div><button id="ambientMotionToggle" type="button" class="fy-switch" role="switch" aria-checked="${!root.classList.contains('fy-motion-paused')}"><span></span></button></div>
      ${makeAudioSettings()}
    `);
    dialogContent.querySelector('#ambientMotionToggle')?.addEventListener('click', (event) => {
      const button = event.currentTarget;
      setMotionEnabled(button.getAttribute('aria-checked') !== 'true');
    });
    const switchNode = dialogContent.querySelector('#ambientMotionToggle');
    if (switchNode) switchNode.setAttribute('aria-checked', String(!root.classList.contains('fy-motion-paused')));
    const audioToggle = dialogContent.querySelector('#fyAudioToggle');
    const audioStatus = dialogContent.querySelector('#fyAudioStatus');
    const volume = dialogContent.querySelector('#fyAudioVolume');
    audioToggle?.addEventListener('click', () => setAudioEnabled(!audioSetting.enabled, audioStatus, audioToggle));
    if (audioToggle) audioToggle.setAttribute('aria-checked', String(audioSetting.enabled));
    volume?.addEventListener('input', () => {
      audioSetting.volume = Number(volume.value);
      volume.setAttribute('aria-valuetext', `${Math.round(audioSetting.volume * 100)} درصد`);
      try { localStorage.setItem('fahmyar-sound-volume', String(audioSetting.volume)); } catch (_) { /* Storage is optional. */ }
      applyAudioLevel();
    });
  });

  document.getElementById('openAbout')?.addEventListener('click', () => {
    showDialog('دربارهٔ فهم‌یار', '<p>فهم‌یار یک دستیار هوشمند فارسی با هویت بصری الهام‌گرفته از معماری و هنر ایران است.</p><p class="fy-dialog-note">وضعیت مدل در نشان اتصال نمایش داده می‌شود. جلوه‌های محیطی فقط به رویدادهای واقعی رابط متصل‌اند و نشان‌دهندهٔ آگاهی یا احساس انسانی نیستند.</p>');
  });

  document.getElementById('openHelp')?.addEventListener('click', () => {
    showDialog('راهنمای استفاده', '<ul class="fy-help-list"><li>پیام را در کادر پایین بنویس و Enter را بزن.</li><li>برای نوشتن چندخطی از Shift + Enter استفاده کن.</li><li>کارت‌های صفحهٔ شروع، نمونه‌درخواست هستند و متن را در کادر پیام قرار می‌دهند.</li><li>برای شروع مکالمهٔ تازه از گزینهٔ خانه استفاده کن.</li><li>با دکمه‌های زیر پاسخ می‌توانی متن را کپی کنی، بازخورد محلی بدهی یا پاسخ را دوباره درخواست کنی.</li><li>پاسخ‌ها در این نسخه در تاریخچهٔ دائمی مرورگر ذخیره نمی‌شوند.</li></ul>');
  });

  document.getElementById('closeDialog')?.addEventListener('click', () => dialog?.close());
  dialog?.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });

  document.addEventListener('click', (event) => {
    if (event.target.closest('button:not(#fyAudioToggle)')) playUiCue();
    const themeButton = event.target.closest('[data-set-theme]');
    if (themeButton) {
      setTheme(themeButton.dataset.setTheme);
      if (dialog?.open) dialog.close();
    }
  });

  window.addEventListener('resize', () => {
    if (window.innerWidth > 760) closeSidebar();
  }, { passive: true });

  // Pointer-responsive light follows user input only; no continuously running loop.
  document.addEventListener('pointermove', (event) => {
    if (event.pointerType !== 'mouse' || root.classList.contains('fy-motion-paused') || pointerFrame) return;
    const x = event.clientX;
    const y = event.clientY;
    pointerFrame = requestAnimationFrame(() => {
      root.style.setProperty('--fy-pointer-x', `${(x / Math.max(1, window.innerWidth)) * 100}%`);
      root.style.setProperty('--fy-pointer-y', `${(y / Math.max(1, window.innerHeight)) * 100}%`);
      pointerFrame = 0;
    });
  }, { passive: true });

  document.addEventListener('visibilitychange', () => {
    root.classList.toggle('fy-tab-hidden', document.hidden);
  });

  // Initialize from the controller's first status check; the controller owns network truth.
  setAmbientState(currentAmbient);
})();
