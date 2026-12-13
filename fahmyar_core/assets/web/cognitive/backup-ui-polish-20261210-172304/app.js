(() => {
  const form = document.getElementById('chatForm');
  const input = document.getElementById('chatInput');
  const list = document.getElementById('messageList');
  const welcome = document.getElementById('welcome');
  const send = document.getElementById('sendButton');
  const status = document.getElementById('providerStatus');
  const sidebar = document.getElementById('sidebar');
  const scrim = document.getElementById('scrim');
  let sessionId = null;
  let busy = false;

  function appendMessage(role, text, error = false, definitelyNotSent = false) {
    welcome.hidden = true;
    const row = document.createElement('article');
    row.className = `message ${role}`;
    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? 'ش' : 'ف';
    const body = document.createElement('div');
    body.className = 'message-body';
    const label = document.createElement('div');
    label.className = 'message-role';
    label.textContent = role === 'user' ? 'شما' : 'فهم‌یار';
    const content = document.createElement('div');
    content.className = 'message-text';
    content.textContent = text;
    body.append(label, content);
    if (error) {
      const notice = document.createElement('div');
      notice.className = 'message-error';
      notice.textContent = definitelyNotSent
        ? 'به‌دلیل غیرفعال‌بودن یا ناقص‌بودن تنظیمات، این پیام به سرویس بیرونی ارسال نشد.'
        : 'درخواست به مسیر مدل ارسال شد یا تلاش شد؛ وضعیت دریافت آن از پاسخ خطا قابل تشخیص نیست.';
      body.append(notice);
    }
    row.append(avatar, body);
    list.append(row);
    document.getElementById('conversation').scrollTop = document.getElementById('conversation').scrollHeight;
  }

  async function sendMessage(value) {
    const message = value.trim();
    if (!message || busy) return;
    appendMessage('user', message);
    input.value = '';
    resizeInput();
    busy = true;
    send.disabled = true;
    send.innerHTML = '<span>…</span>';
    try {
      const response = await fetch('/api/cognitive/turn', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        cache: 'no-store',
        body: JSON.stringify({message, session_id: sessionId})
      });
      const data = await response.json();
      if (!response.ok) {
        const detail = data.detail || {};
        const userText = typeof detail === 'object' ? (detail.message || 'مدل فعلاً در دسترس نیست.') : String(detail);
        appendMessage('assistant', userText, true);
      } else {
        sessionId = data.session_id || sessionId;
        appendMessage('assistant', data.message || 'پاسخ خالی دریافت شد.');
      }
    } catch (_) {
      appendMessage('assistant', 'ارتباط با سرور فهم‌یار برقرار نشد.', true);
    } finally {
      busy = false;
      send.disabled = false;
      send.innerHTML = '<span>↑</span>';
      input.focus();
    }
  }

  function resizeInput() {
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
  }
  input.addEventListener('input', resizeInput);
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    sendMessage(input.value);
  });
  document.querySelectorAll('[data-prompt]').forEach(button => button.addEventListener('click', () => {
    input.value = button.dataset.prompt || '';
    resizeInput();
    input.focus();
  }));
  function newChat() {
    sessionId = null;
    list.replaceChildren();
    welcome.hidden = false;
    input.value = '';
    resizeInput();
    input.focus();
    closeSidebar();
  }
  document.getElementById('newChat').addEventListener('click', newChat);
  document.getElementById('clearCurrent').addEventListener('click', newChat);
  document.getElementById('openSidebar').addEventListener('click', () => { sidebar.classList.add('open'); scrim.classList.add('show'); });
  document.getElementById('closeSidebar').addEventListener('click', closeSidebar);
  scrim.addEventListener('click', closeSidebar);
  function closeSidebar() { sidebar.classList.remove('open'); scrim.classList.remove('show'); }

  fetch('/api/cognitive/status', {cache:'no-store'}).then(r => r.json()).then(data => {
    status.textContent = data.provider_configured ? 'مدل پیکربندی شده' : 'مدل هنوز پیکربندی نشده';
  }).catch(() => { status.textContent = 'سرور در دسترس نیست'; });
})();
