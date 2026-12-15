(() => {
  'use strict';

  const stage = document.getElementById('sceneStage');
  const canvas = document.getElementById('architectureScene');
  if (!stage || !canvas) return;

  let loading = false;
  const observer = new IntersectionObserver((entries) => {
    if (loading || !entries.some((entry) => entry.isIntersecting)) return;
    loading = true;
    observer.disconnect();
    import('/static/cognitive/scene-engine.min.js')
      .then(({ startScene }) => startScene(canvas, stage))
      .catch((error) => {
        document.documentElement.dataset.scene = 'fallback';
        console.error('FAHMYAR architecture scene failed to load:', error);
      });
  });
  observer.observe(stage);
})();
