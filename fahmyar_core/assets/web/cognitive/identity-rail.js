(() => {
  'use strict';

  const root = document.documentElement;
  const card = document.querySelector('.fy-iwan-card');
  let canvas = document.getElementById('fyIdentityCanvas');
  const rail = document.getElementById('identityRail');
  const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)');
  if (!card || !canvas || !rail) return;

  let visible = false;
  let scene = null;
  let modulePromise = null;
  let failed = false;
  let disposed = false;

  function handleCanvasContextLoss() {
    card.classList.remove('fy-identity-3d-ready');
    failed = true;
    stopScene(true);
  }

  function bindCanvasContextLoss() {
    canvas.addEventListener('webglcontextlost', handleCanvasContextLoss, { once: true });
  }

  function resetCanvas() {
    canvas.removeEventListener('webglcontextlost', handleCanvasContextLoss);
    const freshCanvas = canvas.cloneNode(false);
    delete freshCanvas.dataset.identityScene;
    canvas.replaceWith(freshCanvas);
    canvas = freshCanvas;
    bindCanvasContextLoss();
  }

  const isEligible = () => visible
    && !document.hidden
    && !reducedMotion?.matches
    && !root.classList.contains('fy-motion-paused')
    && root.classList.contains('fy-home-mode')
    && window.matchMedia('(min-width: 1041px)').matches;

  function stopScene(dispose = false) {
    scene?.stop();
    if (!dispose || !scene) return;
    canvas.removeEventListener('webglcontextlost', handleCanvasContextLoss);
    scene.dispose();
    scene = null;
    card.classList.remove('fy-identity-3d-ready');
    resetCanvas();
  }

  async function startScene() {
    if (disposed || failed || !isEligible()) return;
    try {
      modulePromise ||= import('./identity-scene.js');
      const { createIdentityScene } = await modulePromise;
      if (disposed || !isEligible()) return;
      if (!scene) {
        scene = createIdentityScene(canvas);
        card.classList.add('fy-identity-3d-ready');
      }
      scene.setState(root.dataset.ambientState || 'idle');
      scene.start();
    } catch (error) {
      failed = true;
      if (scene) stopScene(true);
      else resetCanvas();
      card.classList.remove('fy-identity-3d-ready');
      console.warn('FAHMYAR 3D identity scene unavailable; keeping the image fallback.', error);
    }
  }

  const observer = new IntersectionObserver((entries) => {
    visible = entries.some((entry) => entry.isIntersecting && entry.intersectionRatio >= 0.15);
    if (isEligible()) startScene();
    else stopScene();
  }, { threshold: [0, 0.15] });
  observer.observe(rail);

  const mutations = new MutationObserver(() => {
    if (isEligible()) startScene();
    else stopScene(root.classList.contains('fy-conversation-mode') || root.classList.contains('fy-motion-paused'));
  });
  mutations.observe(root, { attributes: true, attributeFilter: ['class', 'data-ambient-state'] });
  window.addEventListener('fahmyar:ambient', (event) => {
    if (event.detail?.state) scene?.setState(event.detail.state);
  });
  bindCanvasContextLoss();
  document.addEventListener('visibilitychange', () => {
    if (isEligible()) startScene();
    else stopScene();
  });
  reducedMotion?.addEventListener?.('change', () => {
    if (isEligible()) startScene();
    else stopScene(true);
  });
  window.addEventListener('resize', () => {
    if (isEligible()) startScene();
    else stopScene(true);
  }, { passive: true });
  window.addEventListener('pagehide', () => {
    disposed = true;
    observer.disconnect();
    mutations.disconnect();
    stopScene(true);
  }, { once: true });
})();
