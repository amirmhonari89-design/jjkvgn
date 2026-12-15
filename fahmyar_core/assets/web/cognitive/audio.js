(() => {
  'use strict';

  const toggle = document.getElementById('soundToggle');
  const root = document.documentElement;
  const liveRegion = document.getElementById('fyLiveRegion');
  if (!toggle) return;

  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  let context = null;
  let master = null;
  let playing = false;
  let muted = false;
  let volume = .18;
  let layers = [];
  let suspendTimer = 0;
  try {
    const savedVolume = localStorage.getItem('fahmyar-audio-volume');
    const stored = savedVolume === null ? Number.NaN : Number(savedVolume);
    if (Number.isFinite(stored) && stored >= 0 && stored <= 1) volume = stored;
  } catch (_) { /* Volume stays session-local when storage is unavailable. */ }

  function announce(message) {
    if (!liveRegion) return;
    liveRegion.textContent = '';
    window.setTimeout(() => { liveRegion.textContent = message; }, 25);
  }

  function updateToggle() {
    toggle.setAttribute('aria-pressed', String(playing));
    toggle.setAttribute('aria-label', playing ? 'توقف صدای محیط' : 'پخش صدای محیط');
    toggle.title = playing ? 'صدای محیط روشن است؛ برای توقف کلیک کنید' : 'صدای محیط خاموش است';
  }

  function setMasterLevel(seconds = .35) {
    if (!master || !context) return;
    const now = context.currentTime;
    const target = playing && !muted ? volume : 0;
    master.gain.cancelScheduledValues(now);
    master.gain.setTargetAtTime(target, now, Math.max(.02, seconds / 3));
  }

  function buildSoundscape() {
    if (context) return;
    if (!AudioContextClass) throw new Error('Web Audio is not available in this browser.');

    context = new AudioContextClass({ latencyHint: 'playback' });
    master = context.createGain();
    master.gain.value = 0;
    const lowPass = context.createBiquadFilter();
    lowPass.type = 'lowpass';
    lowPass.frequency.value = 520;
    lowPass.Q.value = .45;
    master.connect(lowPass);
    lowPass.connect(context.destination);

    const notes = [
      { frequency: 110, wave: 'sine', gain: .38, detune: -2 },
      { frequency: 164.81, wave: 'sine', gain: .24, detune: 1.5 },
      { frequency: 220, wave: 'triangle', gain: .105, detune: -1 },
      { frequency: 277.18, wave: 'sine', gain: .045, detune: 2 }
    ];
    layers = notes.map((note, index) => {
      const oscillator = context.createOscillator();
      const layerGain = context.createGain();
      const pan = context.createStereoPanner ? context.createStereoPanner() : null;
      oscillator.type = note.wave;
      oscillator.frequency.value = note.frequency;
      oscillator.detune.value = note.detune;
      layerGain.gain.value = note.gain;
      oscillator.connect(layerGain);
      if (pan) {
        pan.pan.value = index % 2 ? .11 : -.11;
        layerGain.connect(pan);
        pan.connect(master);
      } else {
        layerGain.connect(master);
      }
      oscillator.start();
      return oscillator;
    });
  }

  async function start() {
    try {
      window.clearTimeout(suspendTimer);
      buildSoundscape();
      await context.resume();
      playing = true;
      setMasterLevel(.8);
      updateToggle();
      announce('صدای محیط روشن شد.');
    } catch (error) {
      playing = false;
      updateToggle();
      announce('صدای محیط در این مرورگر در دسترس نیست.');
      console.error('FAHMYAR audio could not start:', error);
    }
  }

  function stop(announceChange = true) {
    if (!playing) return;
    playing = false;
    setMasterLevel(.45);
    updateToggle();
    suspendTimer = window.setTimeout(() => {
      if (!playing && context?.state === 'running') context.suspend().catch((error) => console.error('FAHMYAR audio could not suspend:', error));
    }, 850);
    if (announceChange) announce('صدای محیط متوقف شد.');
  }

  function setVolume(value) {
    const next = Number(value);
    if (!Number.isFinite(next)) return;
    volume = Math.max(0, Math.min(1, next));
    try { localStorage.setItem('fahmyar-audio-volume', String(volume)); } catch (_) { /* Volume remains session-local. */ }
    setMasterLevel(.2);
    syncControls();
  }

  function setMuted(value) {
    muted = Boolean(value);
    setMasterLevel(.25);
    syncControls();
    announce(muted ? 'صدای محیط بی‌صدا شد.' : 'صدای محیط از حالت بی‌صدا خارج شد.');
  }

  function syncControls() {
    const slider = document.getElementById('fyAudioVolume');
    const output = document.getElementById('fyAudioVolumeOutput');
    const mute = document.getElementById('fyAudioMute');
    if (slider) slider.value = String(Math.round(volume * 100));
    if (output) output.value = `${Math.round(volume * 100)}٪`;
    if (mute) {
      mute.setAttribute('aria-checked', String(muted));
      mute.setAttribute('aria-label', muted ? 'فعال‌کردن صدا' : 'بی‌صداکردن صدا');
    }
  }

  toggle.addEventListener('click', () => {
    if (playing) stop();
    else start();
  });
  document.addEventListener('input', (event) => {
    if (event.target?.id === 'fyAudioVolume') setVolume(Number(event.target.value) / 100);
  });
  document.addEventListener('click', (event) => {
    if (event.target?.closest('#fyAudioMute')) setMuted(!muted);
  });
  window.addEventListener('fahmyar:settings-open', syncControls);
  window.addEventListener('fahmyar:sound', (event) => {
    if (!playing || muted || !context || context.state !== 'running') return;
    const cue = event.detail?.cue;
    const notes = cue === 'success' ? [220, 329.63] : cue === 'error' ? [146.83, 196] : cue === 'send' ? [196, 246.94] : [];
    if (!notes.length) return;
    const now = context.currentTime;
    notes.forEach((frequency, index) => {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      const filter = context.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = 700;
      oscillator.type = 'sine';
      oscillator.frequency.setValueAtTime(frequency, now);
      gain.gain.setValueAtTime(.0001, now);
      gain.gain.exponentialRampToValueAtTime(index ? .018 : .025, now + .025);
      gain.gain.exponentialRampToValueAtTime(.0001, now + (cue === 'send' ? .13 : .2));
      oscillator.connect(filter);
      filter.connect(gain);
      gain.connect(master);
      oscillator.start(now);
      oscillator.stop(now + .22);
      oscillator.onended = () => {
        oscillator.disconnect();
        filter.disconnect();
        gain.disconnect();
      };
    });
  });

  document.addEventListener('visibilitychange', () => {
    if (!context || !playing) return;
    if (document.hidden) context.suspend().catch((error) => console.error('FAHMYAR audio could not pause in background:', error));
    else context.resume().catch((error) => console.error('FAHMYAR audio could not resume:', error));
  });
  window.addEventListener('pagehide', () => {
    playing = false;
    updateToggle();
    window.clearTimeout(suspendTimer);
    for (const oscillator of layers) {
      try { oscillator.stop(); oscillator.disconnect(); } catch (_) { /* A stopped node is already disposed. */ }
    }
    layers = [];
    context?.close().catch((error) => console.error('FAHMYAR audio context could not close:', error));
  }, { once: true });

  updateToggle();
  window.FahmyarAudio = Object.freeze({ playCue: (cue) => window.dispatchEvent(new CustomEvent('fahmyar:sound', { detail: { cue } })) });
})();
