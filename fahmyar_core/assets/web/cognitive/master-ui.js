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
    if (state) setAmbientState(state, event.detail);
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
    document.getElementById('ambientMotionToggle')?.setAttribute('aria-checked', String(safe));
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
    window.dispatchEvent(new CustomEvent('fahmyar:settings-open'));
  };

  document.getElementById('openSettings')?.addEventListener('click', () => {
    showDialog('تنظیمات نمایش', `
      <p>پوسته و حرکت‌های محیطی را متناسب با ترجیحت تنظیم کن. این انتخاب‌ها فقط در همین مرورگر نگهداری می‌شوند.</p>
      <div class="fy-theme-options">
        <button type="button" data-set-theme="light" class="fy-theme-option"><span class="fy-theme-swatch light"></span><strong>روشن</strong><small>عاجی و لاجوردی</small></button>
        <button type="button" data-set-theme="dark" class="fy-theme-option"><span class="fy-theme-swatch dark"></span><strong>تاریک</strong><small>سرمه‌ای و فیروزه‌ای</small></button>
      </div>
      <div class="fy-motion-setting"><div><strong>حرکت‌های محیطی</strong><small>نورپردازی و ریزحرکت‌های ظریف رابط</small></div><button id="ambientMotionToggle" type="button" class="fy-switch" role="switch" aria-checked="${!root.classList.contains('fy-motion-paused')}"><span></span></button></div>
      <div class="fy-audio-setting"><div><strong>صدای محیط</strong><small>لایه‌های صوتی آرام و ساخته‌شده با Web Audio؛ خاموش تا انتخاب شما</small></div><div class="fy-audio-control"><button id="fyAudioMute" class="fy-switch" type="button" role="switch" aria-checked="false" aria-label="بی‌صداکردن صدا"><span></span></button><label for="fyAudioVolume">بلندی</label><input id="fyAudioVolume" type="range" min="0" max="100" step="1" value="18" aria-label="بلندی صدای محیط"><output id="fyAudioVolumeOutput" for="fyAudioVolume">۱۸٪</output></div></div>
    `);
    dialogContent.querySelector('#ambientMotionToggle')?.addEventListener('click', (event) => {
      const button = event.currentTarget;
      setMotionEnabled(button.getAttribute('aria-checked') !== 'true');
    });
    const switchNode = dialogContent.querySelector('#ambientMotionToggle');
    if (switchNode) switchNode.setAttribute('aria-checked', String(!root.classList.contains('fy-motion-paused')));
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
