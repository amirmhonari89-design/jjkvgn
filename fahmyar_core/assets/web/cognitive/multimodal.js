(() => {
  "use strict";
  if (window.__fahmyarMultimodalV1) return;
  window.__fahmyarMultimodalV1 = true;

  const IMAGE_MAX = 3 * 1024 * 1024;
  const TEXT_MAX = 64 * 1024;
  const IMAGE_TYPES = new Set(["image/jpeg", "image/png", "image/gif", "image/webp"]);
  const TEXT_EXTS = new Set(["txt", "md", "csv", "json", "py", "js", "ts", "html", "css", "xml", "yaml", "yml", "toml", "sql", "log"]);
  const images = [];
  const textFiles = [];
  let editor = null;
  let destination = "ارائه‌دهندهٔ تنظیم‌شده";
  let providerConfigured = false;
  let visionEnabled = false;
  let statusPromise = null;
  const nativeFetch = window.fetch.bind(window);

  function element(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  async function loadStatus() {
    try {
      const response = await nativeFetch("/api/cognitive/status", {cache: "no-store"});
      if (!response.ok) return;
      const status = await response.json();
      providerConfigured = status.provider_configured === true;
      visionEnabled = status.image_input_enabled === true;
      if (typeof status.provider_name === "string" && status.provider_name) {
        const host = typeof status.provider_destination === "string" ? status.provider_destination : "";
        destination = host ? status.provider_name + " — " + host : status.provider_name;
      }
    } catch (_) { /* local-only fallback label */ }
  }

  function renderQueue(preview) {
    preview.replaceChildren();
    for (const [kind, items] of [["image", images], ["text", textFiles]]) {
      items.forEach((item, index) => {
        const row = element("div", "fh-mm-item");
        if (kind === "image") {
          const thumbnail = element("img", "fh-mm-thumbnail");
          thumbnail.src = "data:" + item.mime_type + ";base64," + item.data_base64;
          thumbnail.alt = item.filename;
          thumbnail.loading = "lazy";
          row.append(thumbnail);
        }
        const label = element("span", "fh-mm-label", (kind === "image" ? "تصویر: " : "فایل: ") + item.filename);
        const remove = element("button", "fh-mm-remove", "حذف");
        remove.type = "button";
        remove.setAttribute("aria-label", "حذف پیوست " + item.filename);
        remove.addEventListener("click", () => {
          items.splice(index, 1);
          renderQueue(preview);
        });
        row.append(label, remove);
        preview.append(row);
      });
    }
    preview.hidden = images.length + textFiles.length === 0;
  }

  function base64FromDataUrl(value) {
    const comma = value.indexOf(",");
    if (comma < 0) throw new Error("دادهٔ فایل معتبر نیست.");
    return value.slice(comma + 1);
  }

  async function addFile(file, preview) {
    if (!file) return;
    const filename = file.name || "attachment";
    const ext = filename.includes(".") ? filename.split(".").pop().toLowerCase() : "";
    if (IMAGE_TYPES.has(file.type)) {
      if (file.size <= 0 || file.size > IMAGE_MAX) {
        window.alert("اندازهٔ هر تصویر باید حداکثر ۳ مگابایت باشد.");
        return;
      }
      if (images.length >= 3 || images.reduce((n, item) => n + item.size_bytes, 0) + file.size > 6 * 1024 * 1024) {
        window.alert("حداکثر ۳ تصویر و در مجموع ۶ مگابایت مجاز است.");
        return;
      }
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onerror = () => reject(new Error("خواندن تصویر ناموفق بود."));
        reader.onload = () => resolve(String(reader.result || ""));
        reader.readAsDataURL(file);
      });
      images.push({filename, mime_type: file.type, data_base64: base64FromDataUrl(dataUrl), size_bytes: file.size});
      renderQueue(preview);
      return;
    }
    if (TEXT_EXTS.has(ext)) {
      if (file.size > TEXT_MAX || textFiles.length >= 4) {
        window.alert("حداکثر ۴ فایل متنی، هرکدام تا ۶۴ کیلوبایت مجاز است.");
        return;
      }
      const text = await file.text();
      if (text.includes("\u0000")) {
        window.alert("این فایل متن ساده نیست و پذیرفته نشد.");
        return;
      }
      if (textFiles.reduce((n, item) => n + item.text.length, 0) + text.length > 160000) {
        window.alert("حجم مجموع فایل‌های متنی بیش از حد مجاز است.");
        return;
      }
      textFiles.push({filename, text});
      renderQueue(preview);
      return;
    }
    if (ext === "pdf") {
      window.alert("PDF هنوز ورودی مستقیم ندارد. صفحات موردنیاز را به تصویر تبدیل کن یا متن آن را در فایل TXT قرار بده.");
      return;
    }
    window.alert("این نوع فایل پشتیبانی نمی‌شود. تصویر یا فایل متنی مجاز انتخاب کن.");
  }

  function injectToolbar() {
    if (document.querySelector(".fh-mm-toolbar")) return true;
    editor = document.querySelector("textarea:not([disabled]), [contenteditable='true']");
    if (!editor) return false;

    const host = editor.closest("form") || editor.parentElement || editor;
    const toolbar = element("div", "fh-mm-toolbar");
    const attachImage = element("button", "fh-mm-button", "＋ تصویر");
    const attachText = element("button", "fh-mm-button", "＋ فایل متنی");
    const note = element("span", "fh-mm-note", "پیوست‌ها فقط برای همین نوبت نگهداری می‌شوند.");
    const preview = element("div", "fh-mm-preview");
    const imageInput = element("input");
    imageInput.type = "file";
    imageInput.accept = "image/jpeg,image/png,image/gif,image/webp";
    imageInput.multiple = true;
    imageInput.hidden = true;
    const textInput = element("input");
    textInput.type = "file";
    textInput.accept = ".txt,.md,.csv,.json,.py,.js,.ts,.html,.css,.xml,.yaml,.yml,.toml,.sql,.log";
    textInput.multiple = true;
    textInput.hidden = true;

    for (const button of [attachImage, attachText]) {
      button.type = "button";
      button.setAttribute("aria-haspopup", "false");
    }
    attachImage.addEventListener("click", () => imageInput.click());
    attachText.addEventListener("click", () => textInput.click());
    imageInput.addEventListener("change", async () => {
      for (const file of Array.from(imageInput.files || [])) {
        try { await addFile(file, preview); } catch (error) { window.alert(error.message || "خطا در خواندن فایل."); }
      }
      imageInput.value = "";
    });
    textInput.addEventListener("change", async () => {
      for (const file of Array.from(textInput.files || [])) {
        try { await addFile(file, preview); } catch (error) { window.alert(error.message || "خطا در خواندن فایل."); }
      }
      textInput.value = "";
    });

    toolbar.append(attachImage, attachText, note, imageInput, textInput);
    const parent = editor.parentElement || host;
    parent.insertBefore(toolbar, editor);
    parent.insertBefore(preview, editor);
    preview.hidden = true;

    editor.addEventListener("paste", async (event) => {
      const pasted = Array.from(event.clipboardData?.items || [])
        .filter(item => item.kind === "file" && IMAGE_TYPES.has(item.type))
        .map(item => item.getAsFile()).filter(Boolean);
      if (!pasted.length) return;
      event.preventDefault();
      for (const file of pasted) {
        try { await addFile(file, preview); } catch (error) { window.alert(error.message || "خطا در دریافت تصویر Clipboard."); }
      }
    });
    host.addEventListener("dragover", (event) => {
      if (Array.from(event.dataTransfer?.types || []).includes("Files")) {
        event.preventDefault();
        host.classList.add("fh-mm-drop-active");
      }
    });
    host.addEventListener("dragleave", () => host.classList.remove("fh-mm-drop-active"));
    host.addEventListener("drop", async (event) => {
      const files = Array.from(event.dataTransfer?.files || []);
      if (!files.length) return;
      event.preventDefault();
      host.classList.remove("fh-mm-drop-active");
      for (const file of files) {
        try { await addFile(file, preview); } catch (error) { window.alert(error.message || "خطا در دریافت فایل."); }
      }
    });
    return true;
  }

  function errorResponse(pathname, status, message) {
    if (pathname === "/api/cognitive/turn/stream") {
      const body = "data: " + JSON.stringify({type: "error", status, message}) + "\n\ndata: [DONE]\n\n";
      return new Response(body, {status: 200, headers: {"Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store"}});
    }
    return new Response(JSON.stringify({status, message}), {status: 503, headers: {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store"}});
  }

  window.fetch = async function(input, init) {
    const url = input instanceof Request ? input.url : String(input);
    const method = String(init?.method || (input instanceof Request ? input.method : "GET")).toUpperCase();
    let pathname = "";
    try { pathname = new URL(url, window.location.href).pathname; } catch (_) { return nativeFetch(input, init); }
    const isTurn = method === "POST" && (pathname === "/api/cognitive/turn" || pathname === "/api/cognitive/turn/stream");
    if (!isTurn) return nativeFetch(input, init);
    if (!statusPromise) statusPromise = loadStatus();
    await statusPromise;

    let bodyText = init?.body;
    if (bodyText == null && input instanceof Request) {
      try { bodyText = await input.clone().text(); } catch (_) { bodyText = null; }
    }
    if (typeof bodyText !== "string") return nativeFetch(input, init);
    let payload;
    try { payload = JSON.parse(bodyText); } catch (_) { return nativeFetch(input, init); }
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) return nativeFetch(input, init);

    const selectedImages = images.slice();
    const selectedText = textFiles.slice();
    let message = typeof payload.message === "string" ? payload.message : "";
    if (!message.trim() && (selectedImages.length || selectedText.length)) {
      message = "لطفاً محتوای پیوست‌شده را بررسی کن.";
      payload.message = message;
    }
    if (!providerConfigured) {
      if (selectedImages.length || selectedText.length) {
        return errorResponse(pathname, "provider_disabled", "مدل زبانی هنوز پیکربندی نشده است؛ پیوست‌ها ارسال نشدند.");
      }
      return nativeFetch(input, init);
    }
    if (selectedImages.length && !visionEnabled) {
      return errorResponse(pathname, "unsupported_input", "ارائه‌دهندهٔ فعال ورودی تصویر را اعلام نکرده است.");
    }
    const names = [...selectedImages.map(item => item.filename), ...selectedText.map(item => item.filename)];
    const attachmentsDescription = names.length ? "\n\nپیوست‌ها: " + names.join("، ") : "";
    const approved = window.confirm(
      "تأیید ارسال به " + destination + "\n\n" +
      "متن پیام، زمینهٔ گفت‌وگوی همین نشست و در صورت وجود تصویر و محتوای فایل‌های متنی برای پردازش به این ارائه‌دهندهٔ بیرونی ارسال می‌شود.\n" +
      "reasoning داخلیِ دریافتی از ارائه‌دهنده در تاریخچهٔ فهم‌یار ذخیره یا در درخواست بعدی بازفرستاده نمی‌شود.\n" +
      "مدت نگهداری داده در سمت ارائه‌دهنده تابع سیاست همان سرویس است و از داخل فهم‌یار قابل‌کنترل نیست.\n" +
      "کلید API در مرورگر قرار نمی‌گیرد. محتوای خام پیوست‌ها پس از این نوبت در حافظهٔ مکالمه نگهداری نمی‌شود.\n\n" +
      message.slice(0, 900) + attachmentsDescription + "\n\nآیا ارسال همین نوبت را تأیید می‌کنی؟"
    );
    if (!approved) {
      return errorResponse(pathname, "consent_required", "ارسال انجام نشد؛ اجازهٔ ارسال به ارائه‌دهنده داده نشد.");
    }

    payload.external_consent = true;
    if (selectedImages.length) payload.images = selectedImages.map(({filename, mime_type, data_base64}) => ({filename, mime_type, data_base64}));
    if (selectedText.length) payload.text_files = selectedText.map(({filename, text}) => ({filename, text}));

    const nextInit = {...(init || {}), method: "POST", body: JSON.stringify(payload)};
    let response;
    if (input instanceof Request) {
      response = await nativeFetch(new Request(input, nextInit));
    } else {
      response = await nativeFetch(input, nextInit);
    }
    if (response.ok) {
      images.splice(0, images.length);
      textFiles.splice(0, textFiles.length);
      const preview = document.querySelector(".fh-mm-preview");
      if (preview) renderQueue(preview);
    }
    return response;
  };

  const stylesheet = element("link");
  stylesheet.rel = "stylesheet";
  stylesheet.href = "/static/cognitive/multimodal.css";
  (document.head || document.documentElement).append(stylesheet);
  loadStatus();
  if (!injectToolbar()) {
    const observer = new MutationObserver(() => {
      if (injectToolbar()) observer.disconnect();
    });
    observer.observe(document.documentElement, {childList: true, subtree: true});
    setTimeout(() => observer.disconnect(), 15000);
  }
})();
