(() => {
  'use strict';
  const root = document.documentElement;
  const welcome = document.getElementById('welcome');
  const list = document.getElementById('messageList');
  if (!welcome || !list || welcome.dataset.fyHeritageReady === 'true') return;

  const visual = document.createElement('div');
  visual.className = 'fy-home-heritage';
  visual.setAttribute('aria-label', 'جزئیات الهام‌گرفته از فرش ایرانی و آینه‌کاری');

  const rug = document.createElement('img');
  rug.className = 'fy-rug-fragment';
  rug.src = '/static/cognitive/persian-rug-fragment.webp';
  rug.alt = 'قطعه‌ای از فرش ایرانی با نقش‌های سنتی';
  rug.decoding = 'async';
  rug.fetchPriority = 'high';

  const mirror = document.createElement('img');
  mirror.className = 'fy-mirror-rosette';
  mirror.src = '/static/cognitive/mirror-rosette.svg';
  mirror.alt = 'شمسهٔ آینه‌کاری و گره‌چینی ایرانی';
  mirror.decoding = 'async';

  const caption = document.createElement('span');
  caption.className = 'fy-heritage-caption';
  caption.textContent = 'الهام از هنر و معماری ایرانی';
  visual.append(rug, mirror, caption);

  const copy = document.createElement('div');
  copy.className = 'fy-welcome-copy';
  const existing = Array.from(welcome.childNodes);
  for (const node of existing) copy.append(node);
  welcome.append(visual, copy);
  welcome.dataset.fyHeritageReady = 'true';

  const updateState = () => {
    const active = welcome.hidden || list.children.length > 0;
    root.classList.toggle('fy-conversation-screen', active);
    root.classList.toggle('fy-home-screen', !active);
  };
  const observer = new MutationObserver(updateState);
  observer.observe(welcome, {attributes: true, attributeFilter: ['hidden']});
  observer.observe(list, {childList: true});
  updateState();
})();
