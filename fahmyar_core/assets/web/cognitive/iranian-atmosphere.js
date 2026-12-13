/* FAHMYAR Iranian Atmosphere 1.2.0 — theme cycle and lightweight message entrances. */
(() => {
  'use strict';
  const root = document.documentElement;
  const themes = [
    { id: 'ivory', label: 'عاجی و لاجوردی' },
    { id: 'midnight', label: 'شب فیروزه‌ای' },
    { id: 'monochrome', label: 'سیاه‌وسفید' },
    { id: 'turquoise', label: 'فیروزه‌ای روشن' }
  ];
  const key = 'fahmyar.ui.theme.v1';
  let active = 'ivory';
  try {
    const saved = localStorage.getItem(key);
    if (themes.some(t => t.id === saved)) active = saved;
  } catch (_) { /* Theme remains session-local when storage is unavailable. */ }

  function applyTheme(id) {
    const theme = themes.find(t => t.id === id) || themes[0];
    active = theme.id;
    root.dataset.fyTheme = theme.id;
    root.style.colorScheme = theme.id === 'midnight' ? 'dark' : 'light';
    const button = document.getElementById('fyThemeToggle');
    if (button) {
      const label = button.querySelector('.fy-theme-label');
      if (label) label.textContent = theme.label;
      button.setAttribute('aria-label', `پوستهٔ فعلی: ${theme.label}. برای تغییر کلیک کنید.`);
      button.title = `پوسته: ${theme.label} — تغییر پوسته`;
      button.dataset.theme = theme.id;
    }
    try { localStorage.setItem(key, theme.id); } catch (_) { /* Nonessential preference. */ }
  }

  function installThemeControl() {
    const topbar = document.querySelector('.topbar');
    if (!topbar || document.getElementById('fyThemeToggle')) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.id = 'fyThemeToggle';
    button.className = 'fy-theme-toggle';
    button.innerHTML = '<span class="fy-theme-orb" aria-hidden="true"></span><span class="fy-theme-label"></span>';
    button.addEventListener('click', () => {
      const index = themes.findIndex(t => t.id === active);
      applyTheme(themes[(index + 1) % themes.length].id);
    });
    topbar.appendChild(button);
    applyTheme(active);
  }

  function decorateMessages(container) {
    if (!container) return;
    const mark = node => {
      if (!(node instanceof HTMLElement)) return;
      if (node.matches('.message')) node.classList.add('fy-message-enter');
      node.querySelectorAll?.('.message').forEach(el => el.classList.add('fy-message-enter'));
    };
    container.querySelectorAll('.message').forEach(mark);
    if (typeof MutationObserver === 'undefined') return;
    const observer = new MutationObserver(records => {
      for (const record of records) for (const node of record.addedNodes) mark(node);
    });
    observer.observe(container, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      installThemeControl();
      decorateMessages(document.getElementById('messageList'));
    }, { once: true });
  } else {
    installThemeControl();
    decorateMessages(document.getElementById('messageList'));
  }
})();
