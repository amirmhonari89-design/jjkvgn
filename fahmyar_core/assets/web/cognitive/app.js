(() => {
  'use strict';

  const form = document.getElementById('chatForm');
  const input = document.getElementById('chatInput');
  const list = document.getElementById('messageList');
  const welcome = document.getElementById('welcome');
  const send = document.getElementById('sendButton');
  const status = document.getElementById('providerStatus');
  const connectionText = document.getElementById('fyConnectionText');
  const connectionLight = document.getElementById('fyConnectionLight');
  const conversation = document.getElementById('conversation');
  const scrollLatest = document.getElementById('scrollToLatest');
  const composerHint = document.getElementById('fyComposerHint');
  const liveRegion = document.getElementById('fyLiveRegion');
  const sidebar = document.getElementById('sidebar');
  const scrim = document.getElementById('scrim');

  if (!form || !input || !list || !welcome || !send || !conversation) return;

  let sessionId = null;
  let busy = false;
  let lastSubmitted = '';
  let messageSequence = 0;
  let requestSequence = 0;
  let successTimer = 0;
  let currentTypingRow = null;
  let userIsReadingHistory = false;
  let activeController = null;

  const dispatchAmbient = (state, detail = {}) => {
    window.dispatchEvent(new CustomEvent('fahmyar:ambient', { detail: { state, ...detail } }));
  };

  function setConnectionState(state, label) {
    if (connectionText) connectionText.textContent = label;
    if (connectionLight) {
      connectionLight.classList.remove('is-waiting', 'is-offline', 'is-disabled', 'is-error');
      if (state === 'waiting') connectionLight.classList.add('is-waiting');
      else if (state === 'offline') connectionLight.classList.add('is-offline');
      else if (state === 'disabled') connectionLight.classList.add('is-disabled');
      else if (state === 'error') connectionLight.classList.add('is-error');
    }
  }

  const announce = (message) => {
    if (!liveRegion) return;
    liveRegion.textContent = '';
    window.setTimeout(() => { liveRegion.textContent = message; }, 25);
  };

  const closeSidebar = () => {
    sidebar?.classList.remove('is-open', 'open');
    scrim?.classList.remove('is-visible', 'show');
  };

  const nearBottom = () => {
    const remaining = conversation.scrollHeight - conversation.scrollTop - conversation.clientHeight;
    return remaining < 135;
  };

  const scrollToBottom = () => {
    requestAnimationFrame(() => {
      conversation.scrollTo({ top: conversation.scrollHeight, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      if (scrollLatest) scrollLatest.hidden = true;
      userIsReadingHistory = false;
    });
  };

  const updateScrollAffordance = () => {
    const show = !nearBottom() && list.children.length > 0;
    if (scrollLatest) scrollLatest.hidden = !show;
  };

  conversation.addEventListener('scroll', () => {
    userIsReadingHistory = !nearBottom();
    updateScrollAffordance();
  }, { passive: true });
  scrollLatest?.addEventListener('click', scrollToBottom);

  function resizeInput() {
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
  }

  input.addEventListener('input', resizeInput);
  input.addEventListener('focus', () => {
    if (!busy) dispatchAmbient('focused');
  });
  input.addEventListener('blur', () => {
    if (!busy) dispatchAmbient('idle');
  });

  function formatTime(date = new Date()) {
    try { return new Intl.DateTimeFormat('fa-IR', { hour: '2-digit', minute: '2-digit' }).format(date); }
    catch (_) { return date.toLocaleTimeString().slice(0, 5); }
  }

  function addAvatar(role) {
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    if (role === 'assistant') {
      const image = document.createElement('img');
      image.src = '/static/cognitive/master-brand-mark.png';
      image.alt = '';
      image.width = 34;
      image.height = 34;
      avatar.append(image);
    } else {
      avatar.textContent = 'ش';
      avatar.setAttribute('aria-label', 'شما');
    }
    return avatar;
  }

  function makeAction(label, action, symbol) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'fy-message-action';
    button.dataset.messageAction = action;
    button.setAttribute('aria-label', label);
    button.title = label;
    button.innerHTML = symbol;
    const text = document.createElement('span');
    text.textContent = label;
    button.append(text);
    return button;
  }

  function addAssistantActions(body, text) {
    const actions = document.createElement('div');
    actions.className = 'fy-message-actions';
    actions.setAttribute('aria-label', 'عملیات روی پاسخ');
    actions.append(
      makeAction('کپی پاسخ', 'copy', '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>'),
      makeAction('مفید بود', 'like', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10v11H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2zm0 11h10.5a2 2 0 0 0 2-1.6l1.4-7A2 2 0 0 0 19 10h-6l.8-4.2A2 2 0 0 0 12 3.5L7 10"/></svg>'),
      makeAction('مفید نبود', 'dislike', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 14V3H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2zm0-11h10.5a2 2 0 0 1 2 1.6l1.4 7A2 2 0 0 1 19 14h-6l.8 4.2A2 2 0 0 1 12 20.5L7 14"/></svg>'),
      makeAction('درخواست پاسخ دوباره', 'regenerate', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.6 9A7 7 0 0 1 18 6l2 6M4 12l2 6a7 7 0 0 0 12.4-3"/></svg>')
    );
    body.dataset.assistantTextLength = String(text.length);
    body.append(actions);
  }

  function appendMessage(role, text, options = {}) {
    const shouldStick = options.forceScroll === true || nearBottom();
    welcome.hidden = true;
    const row = document.createElement('article');
    row.className = `message ${role}`;
    row.dataset.messageId = `fy-message-${++messageSequence}`;
    if (options.error) row.dataset.messageState = 'error';

    const body = document.createElement('div');
    body.className = 'message-body';
    const label = document.createElement('div');
    label.className = 'message-role';
    label.textContent = role === 'user' ? 'شما' : 'فهم‌یار';
    const content = document.createElement('div');
    content.className = 'message-text';
    content.textContent = String(text ?? '');
    const time = document.createElement('time');
    time.className = 'message-time';
    time.dateTime = new Date().toISOString();
    time.textContent = formatTime();
    body.append(label, content, time);

    if (options.error) {
      const notice = document.createElement('div');
      notice.className = 'message-error';
      notice.textContent = options.offline
        ? 'ارتباط با سرور برقرار نشد. اتصال را بررسی و دوباره تلاش کن.'
        : 'این درخواست با موفقیت پاسخ نگرفت. می‌توانی دوباره تلاش کنی.';
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'fy-retry-button';
      retry.dataset.retryLast = 'true';
      retry.textContent = 'تلاش دوباره';
      notice.append(document.createElement('br'), retry);
      body.append(notice);
    } else if (role === 'assistant') {
      addAssistantActions(body, String(text ?? ''));
    }

    row.append(addAvatar(role), body);
    list.append(row);
    if (shouldStick) scrollToBottom(); else updateScrollAffordance();
    return row;
  }

  function showTyping() {
    removeTyping();
    currentTypingRow = document.createElement('article');
    currentTypingRow.className = 'message assistant typing-row';
    currentTypingRow.setAttribute('aria-label', 'فهم‌یار در حال پردازش درخواست');
    const body = document.createElement('div');
    body.className = 'message-body';
    const label = document.createElement('div');
    label.className = 'message-role';
    label.textContent = 'فهم‌یار';
    const text = document.createElement('div');
    text.className = 'message-text';
    const dots = document.createElement('span');
    dots.className = 'typing-dots';
    for (let index = 0; index < 3; index += 1) {
      const dot = document.createElement('span');
      dot.setAttribute('aria-hidden', 'true');
      dots.append(dot);
    }
    const labelText = document.createElement('span');
    labelText.className = 'typing-label';
    labelText.textContent = 'در حال دریافت پاسخ…';
    text.append(dots, labelText);
    body.append(label, text);
    currentTypingRow.append(addAvatar('assistant'), body);
    list.append(currentTypingRow);
    scrollToBottom();
  }

  function removeTyping() {
    currentTypingRow?.remove();
    currentTypingRow = null;
  }

  function setBusy(value) {
    busy = value;
    send.disabled = value;
    send.setAttribute('aria-busy', String(value));
    form.setAttribute('aria-busy', String(value));
    input.readOnly = value;
    if (composerHint) composerHint.textContent = value ? 'در حال دریافت پاسخ از سرویس…' : 'برای ارسال Enter و برای خط جدید Shift + Enter';
  }

  function endAmbient(state) {
    dispatchAmbient(state);
    if (state === 'success' || state === 'error') window.FahmyarAudio?.playCue(state);
    window.clearTimeout(successTimer);
    successTimer = window.setTimeout(() => {
      dispatchAmbient(input === document.activeElement ? 'focused' : 'idle');
    }, state === 'success' ? 850 : 1250);
  }

  function createStreamingAssistant() {
    removeTyping();
    const row = document.createElement('article');
    row.className = 'message assistant is-streaming';
    row.dataset.messageId = `fy-message-${++messageSequence}`;
    const body = document.createElement('div');
    body.className = 'message-body';
    const label = document.createElement('div');
    label.className = 'message-role';
    label.textContent = 'فهم‌یار';
    const content = document.createElement('div');
    content.className = 'message-text';
    body.append(label, content);
    row.append(addAvatar('assistant'), body);
    list.append(row);
    scrollToBottom();
    return { row, body, content };
  }

  function finishStreamingAssistant(streamed) {
    if (!streamed) return;
    streamed.row.classList.remove('is-streaming');
    const time = document.createElement('time');
    time.className = 'message-time';
    time.dateTime = new Date().toISOString();
    time.textContent = formatTime();
    streamed.body.append(time);
    addAssistantActions(streamed.body, streamed.content.textContent || '');
  }

  function appendStreamError(streamed, message) {
    const body = streamed?.body;
    if (!body) return;
    const notice = document.createElement('div');
    notice.className = 'message-error';
    notice.textContent = message;
    const retry = document.createElement('button');
    retry.type = 'button';
    retry.className = 'fy-retry-button';
    retry.dataset.retryLast = 'true';
    retry.textContent = 'تلاش دوباره';
    notice.append(document.createElement('br'), retry);
    body.append(notice);
    streamed.row.classList.remove('is-streaming');
    if (!streamed.body.querySelector('.message-time')) {
      const time = document.createElement('time');
      time.className = 'message-time';
      time.dateTime = new Date().toISOString();
      time.textContent = formatTime();
      streamed.body.append(time);
    }
    if (!streamed.body.querySelector('.fy-message-actions')) addAssistantActions(streamed.body, streamed.content.textContent || '');
  }

  async function consumeSSE(response, onEvent) {
    if (!response.body || typeof response.body.getReader !== 'function') throw new Error('stream_body_unavailable');
    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let finished = false;
    const processFrame = (frame) => {
      const dataLines = frame.split(/\r?\n/).filter(line => line.startsWith('data:'));
      if (!dataLines.length) return;
      const raw = dataLines.map(line => line.slice(5).trimStart()).join('\n');
      if (raw === '[DONE]') { finished = true; return; }
      try { onEvent(JSON.parse(raw)); } catch (_) { /* Ignore malformed keepalive frames; the server emits JSON data only. */ }
    };
    while (true) {
      const result = await reader.read();
      buffer += decoder.decode(result.value || new Uint8Array(), { stream: !result.done });
      let boundary;
      while ((boundary = buffer.search(/\r?\n\r?\n/)) >= 0) {
        const frame = buffer.slice(0, boundary);
        const match = buffer.slice(boundary).match(/^\r?\n\r?\n/);
        buffer = buffer.slice(boundary + (match ? match[0].length : 2));
        processFrame(frame);
        if (finished) { try { await reader.cancel(); } catch (_) { /* no-op */ } return; }
      }
      if (result.done) break;
    }
    if (buffer.trim()) processFrame(buffer);
    if (!finished) throw new Error('stream_ended_without_done');
  }

  async function sendMessage(value, options = {}) {
    const message = String(value ?? '').trim();
    if (!message || busy) return;
    lastSubmitted = message;
    const currentRequest = ++requestSequence;
    activeController?.abort();
    const controller = new AbortController();
    activeController = controller;
    appendMessage('user', message, { forceScroll: true });
    window.FahmyarAudio?.playCue('send');
    input.value = '';
    resizeInput();
    closeSidebar();
    setBusy(true);
    showTyping();
    dispatchAmbient('thinking', { requestId: currentRequest });

    let streamed = null;
    let streamFailure = null;
    let completed = false;
    try {
      let response = await fetch('/api/cognitive/turn/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
        cache: 'no-store',
        signal: controller.signal,
        body: JSON.stringify({ message, session_id: sessionId })
      });

      // Backward-compatible fallback if an older backend has not yet mounted the SSE route.
      if (response.status === 404 || response.status === 405) {
        response = await fetch('/api/cognitive/turn', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          cache: 'no-store', signal: controller.signal,
          body: JSON.stringify({ message, session_id: sessionId })
        });
        const data = await response.json().catch(() => ({}));
        if (currentRequest !== requestSequence || controller.signal.aborted) return;
        removeTyping();
        if (!response.ok) {
          const detail = data.detail || {};
          const userText = typeof detail === 'object'
            ? (detail.message || (response.status === 503 ? 'مدل فعلاً در دسترس نیست یا پیکربندی نشده است.' : 'درخواست قابل پردازش نیست.'))
            : String(detail);
          appendMessage('assistant', userText, { error: true, forceScroll: nearBottom() });
          endAmbient('error');
          announce('دریافت پاسخ ناموفق بود. امکان تلاش دوباره وجود دارد.');
        } else {
          sessionId = data.session_id || sessionId;
          appendMessage('assistant', data.message || 'پاسخ خالی دریافت شد.', { forceScroll: nearBottom() });
          endAmbient('success');
          announce('پاسخ فهم‌یار دریافت شد.');
        }
        completed = true;
        return;
      }

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        const detail = data.detail || {};
        const messageText = typeof detail === 'object' ? (detail.message || 'درخواست قابل پردازش نیست.') : String(detail);
        throw new Error(messageText);
      }
      const contentType = (response.headers.get('Content-Type') || '').toLowerCase();
      if (!contentType.includes('text/event-stream')) {
        const data = await response.json().catch(() => ({}));
        if (currentRequest !== requestSequence) return;
        removeTyping();
        if (data.session_id) sessionId = data.session_id;
        if (data.message) appendMessage('assistant', data.message, { forceScroll: nearBottom() });
        else appendMessage('assistant', 'پاسخ متنی معتبری از سرویس دریافت نشد.', { error: true, forceScroll: nearBottom() });
        endAmbient(data.message ? 'success' : 'error');
        completed = true;
        return;
      }

      await consumeSSE(response, (event) => {
        if (currentRequest !== requestSequence || controller.signal.aborted || !event || typeof event !== 'object') return;
        if (event.type === 'delta' && typeof event.text === 'string' && event.text) {
          if (!streamed) streamed = createStreamingAssistant();
          streamed.content.append(document.createTextNode(event.text));
          dispatchAmbient('streaming', { requestId: currentRequest });
          if (nearBottom()) scrollToBottom(); else updateScrollAffordance();
        } else if (event.type === 'replace' && typeof event.text === 'string') {
          if (!streamed) streamed = createStreamingAssistant();
          streamed.content.textContent = event.text;
          streamed.row.dataset.messageState = 'safety-adjusted';
          if (nearBottom()) scrollToBottom(); else updateScrollAffordance();
        } else if (event.type === 'status' && typeof event.message === 'string') {
          const label = currentTypingRow?.querySelector('.typing-label');
          if (label) label.textContent = event.message;
          const ambientLabel = document.getElementById('fyAmbientLabel');
          if (ambientLabel) ambientLabel.textContent = event.message;
        } else if (event.type === 'done') {
          sessionId = event.session_id || sessionId;
          completed = true;
        } else if (event.type === 'error') {
          streamFailure = event.message || 'مدل گفت‌وگویی در دسترس نیست یا پاسخ معتبری نداد.';
        }
      });

      if (currentRequest !== requestSequence || controller.signal.aborted) return;
      removeTyping();
      if (streamFailure) {
        if (streamed) appendStreamError(streamed, streamFailure);
        else appendMessage('assistant', streamFailure, { error: true, forceScroll: nearBottom() });
        endAmbient('error');
        announce('دریافت پاسخ ناموفق بود.');
      } else if (completed) {
        if (streamed) finishStreamingAssistant(streamed);
        else appendMessage('assistant', 'پاسخ متنی معتبری از سرویس دریافت نشد.', { error: true, forceScroll: nearBottom() });
        endAmbient('success');
        announce('پاسخ فهم‌یار دریافت شد.');
      } else {
        throw new Error('stream_completion_missing');
      }
    } catch (error) {
      if (error?.name === 'AbortError' || currentRequest !== requestSequence) return;
      removeTyping();
      const offline = navigator.onLine === false || error?.name === 'TypeError';
      const text = error?.message && error.message !== 'stream_ended_without_done'
        ? error.message
        : (offline ? 'ارتباط با سرور فهم‌یار برقرار نشد.' : 'جریان پاسخ ناتمام ماند. می‌توانی دوباره تلاش کنی.');
      if (streamed) appendStreamError(streamed, text);
      else appendMessage('assistant', text, { error: true, offline, forceScroll: nearBottom() });
      endAmbient(offline ? 'offline' : 'error');
      announce(offline ? 'ارتباط با سرور برقرار نیست.' : 'در دریافت پاسخ خطا رخ داد.');
    } finally {
      if (currentRequest === requestSequence) {
        setBusy(false);
        if (activeController === controller) activeController = null;
        input.focus({ preventScroll: true });
      }
    }
  }

  async function checkServiceStatus() {
    if (navigator.onLine === false) {
      if (status) { status.textContent = 'اینترنت در دسترس نیست'; status.className = 'fy-provider-pill is-offline'; }
      setConnectionState('offline', 'ارتباط برقرار نیست');
      dispatchAmbient('offline');
      return;
    }
    setConnectionState('waiting', 'در حال بررسی سرویس…');
    try {
      const response = await fetch('/api/cognitive/status', { cache: 'no-store' });
      if (!response.ok) throw new Error(`status_${response.status}`);
      const data = await response.json();
      if (data.provider_configured) {
        if (status) { status.textContent = 'مدل پیکربندی شده · اتصال هنگام درخواست بررسی می‌شود'; status.className = 'fy-provider-pill is-ready'; }
        setConnectionState('ready', 'پیکربندی مدل انجام شده؛ اتصال هنوز آزمایش نشده است');
        dispatchAmbient('idle');
      } else {
        if (status) {
          status.textContent = data.local_tools?.includes('math_solve')
            ? 'ابزارهای محلی فعال · مدل عمومی خاموش'
            : 'مدل هنوز پیکربندی نشده';
          status.className = 'fy-provider-pill is-unconfigured';
        }
        setConnectionState('disabled', data.local_tools?.includes('math_solve')
          ? 'محاسبات محلی فعال است؛ مدل عمومی خاموش است'
          : 'مدل هنوز فعال نشده است');
        dispatchAmbient('provider-disabled');
      }
    } catch (_) {
      if (status) { status.textContent = 'سرور در دسترس نیست'; status.className = 'fy-provider-pill is-offline'; }
      setConnectionState('offline', 'سرور در دسترس نیست');
      dispatchAmbient('offline');
    }
  }

  function newChat() {
    const oldSession = sessionId;
    activeController?.abort();
    activeController = null;
    sessionId = null;
    requestSequence += 1;
    removeTyping();
    setBusy(false);
    list.replaceChildren();
    welcome.hidden = false;
    input.value = '';
    resizeInput();
    scrollLatest && (scrollLatest.hidden = true);
    closeSidebar();
    dispatchAmbient('idle');
    if (oldSession) {
      fetch('/api/cognitive/reset', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, cache: 'no-store',
        body: JSON.stringify({ session_id: oldSession })
      }).catch(() => { /* The local UI reset does not depend on remote reset availability. */ });
    }
    input.focus({ preventScroll: true });
    announce('گفت‌وگوی تازه آغاز شد.');
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const helper = document.createElement('textarea');
        helper.value = text;
        helper.style.position = 'fixed'; helper.style.opacity = '0';
        document.body.append(helper); helper.select();
        const copied = document.execCommand('copy'); helper.remove();
        if (!copied) throw new Error('copy_unavailable');
      }
      announce('متن پاسخ کپی شد.');
    } catch (_) {
      announce('کپی خودکار در این مرورگر در دسترس نیست.');
    }
  }

  list.addEventListener('click', (event) => {
    const retryButton = event.target.closest('[data-retry-last]');
    if (retryButton) {
      if (lastSubmitted && !busy) sendMessage(lastSubmitted);
      return;
    }
    const action = event.target.closest('[data-message-action]');
    if (!action) return;
    const row = action.closest('.message.assistant');
    if (!row) return;
    const text = row.querySelector('.message-text')?.textContent || '';
    const kind = action.dataset.messageAction;
    if (kind === 'copy') {
      copyText(text);
    } else if (kind === 'like' || kind === 'dislike') {
      const toolbar = action.parentElement;
      toolbar?.querySelectorAll('[data-message-action="like"],[data-message-action="dislike"]').forEach(button => button.setAttribute('aria-pressed', String(button === action && button.getAttribute('aria-pressed') !== 'true')));
      announce(kind === 'like' ? 'بازخورد مثبت در همین صفحه ثبت شد.' : 'بازخورد در همین صفحه ثبت شد.');
    } else if (kind === 'regenerate') {
      if (busy) return;
      const previousUser = [...list.children].slice(0, [...list.children].indexOf(row)).reverse().find(item => item.classList.contains('user'));
      const previousText = previousUser?.querySelector('.message-text')?.textContent || lastSubmitted;
      if (previousText) sendMessage(previousText);
    }
  });

  document.querySelectorAll('[data-prompt]').forEach(button => {
    button.addEventListener('click', () => {
      if (busy) return;
      input.value = button.dataset.prompt || '';
      resizeInput();
      input.focus();
    });
  });

  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });
  document.getElementById('newChat')?.addEventListener('click', newChat);
  document.getElementById('clearCurrent')?.addEventListener('click', newChat);
  window.addEventListener('online', () => { checkServiceStatus(); if (!busy) dispatchAmbient('idle'); });
  window.addEventListener('offline', () => {
    if (status) { status.textContent = 'اینترنت در دسترس نیست'; status.className = 'fy-provider-pill is-offline'; }
    setConnectionState('offline', 'ارتباط برقرار نیست');
    dispatchAmbient('offline');
  });
  checkServiceStatus();
  resizeInput();
})();
