import * as THREE from 'three';

const stateLight = {
  idle: 0,
  focused: .1,
  thinking: .35,
  streaming: .5,
  success: 1,
  error: -.55,
  offline: -.4,
  'provider-disabled': -.15
};

function createNoiseTexture() {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const context = canvas.getContext('2d');
  const image = context.createImageData(size, size);
  let seed = 872341;
  for (let index = 0; index < image.data.length; index += 4) {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    const grain = 104 + (seed >>> 24) * .17;
    image.data[index] = grain;
    image.data[index + 1] = grain;
    image.data[index + 2] = grain;
    image.data[index + 3] = 255;
  }
  context.putImageData(image, 0, 0);
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(3.5, 2.4);
  texture.anisotropy = 4;
  return texture;
}

function createReflectionEnvironment() {
  const canvas = document.createElement('canvas');
  canvas.width = 768;
  canvas.height = 384;
  const context = canvas.getContext('2d');
  const sky = context.createLinearGradient(0, 0, 0, canvas.height);
  sky.addColorStop(0, '#9bb6b0');
  sky.addColorStop(.38, '#457780');
  sky.addColorStop(.72, '#183a50');
  sky.addColorStop(1, '#c5a96f');
  context.fillStyle = sky;
  context.fillRect(0, 0, canvas.width, canvas.height);

  const glow = context.createRadialGradient(400, 118, 6, 400, 118, 190);
  glow.addColorStop(0, 'rgba(255,235,185,.82)');
  glow.addColorStop(1, 'rgba(255,235,185,0)');
  context.fillStyle = glow;
  context.fillRect(170, 0, 460, 300);
  context.fillStyle = 'rgba(14,39,55,.52)';
  context.fillRect(0, 232, canvas.width, 152);
  context.beginPath();
  context.moveTo(238, 232);
  context.lineTo(272, 140);
  context.quadraticCurveTo(384, 44, 496, 140);
  context.lineTo(530, 232);
  context.closePath();
  context.fillStyle = 'rgba(20,66,79,.62)';
  context.fill();
  for (let x = 25; x < canvas.width; x += 95) {
    context.fillStyle = 'rgba(235,202,141,.13)';
    context.fillRect(x, 236, 2, 148);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function createArchShape() {
  const shape = new THREE.Shape();
  shape.moveTo(-4.9, 0);
  shape.lineTo(4.9, 0);
  shape.lineTo(4.9, 6.35);
  shape.lineTo(-4.9, 6.35);
  shape.closePath();

  const opening = new THREE.Path();
  opening.moveTo(-2.82, .54);
  opening.quadraticCurveTo(-2.72, 4.28, 0, 5.72);
  opening.quadraticCurveTo(2.72, 4.28, 2.82, .54);
  opening.lineTo(-2.82, .54);
  opening.closePath();
  shape.holes.push(opening);
  return shape;
}

function createPortalShape() {
  const shape = new THREE.Shape();
  shape.moveTo(-2.8, .53);
  shape.quadraticCurveTo(-2.7, 4.3, 0, 5.69);
  shape.quadraticCurveTo(2.7, 4.3, 2.8, .53);
  shape.lineTo(-2.8, .53);
  shape.closePath();
  return shape;
}

export function startScene(canvas, stage) {
  const root = document.documentElement;
  let renderer;
  let raf = 0;
  let disposed = false;
  let lastFrame = 0;
  let motionDeadline = 0;
  let pointerX = 0;
  let pointerY = 0;
  let lightTarget = 0;
  let currentLight = 0;
  const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#102c43');
  scene.fog = new THREE.FogExp2('#102c43', .023);
  const camera = new THREE.PerspectiveCamera(39, 1, .1, 60);
  camera.position.set(0, 4.65, 15.7);
  camera.lookAt(0, 3.1, -1.35);

  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: false,
      antialias: true,
      powerPreference: 'low-power',
      logarithmicDepthBuffer: false
    });
  } catch (error) {
    root.dataset.scene = 'fallback';
    throw error;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, window.innerWidth < 760 ? 1.15 : 1.3));
  renderer.setSize(stage.clientWidth, stage.clientHeight, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;
  renderer.info.autoReset = true;

  const environment = createReflectionEnvironment();
  scene.environment = environment;
  scene.environmentIntensity = .72;
  const noise = createNoiseTexture();

  const stone = new THREE.MeshStandardMaterial({
    color: '#777f70', roughness: .9, metalness: .05, bumpMap: noise, bumpScale: .032,
    envMapIntensity: .28
  });
  const limestone = new THREE.MeshStandardMaterial({
    color: '#a69a78', roughness: .76, metalness: .07, bumpMap: noise, bumpScale: .02
  });
  const turquoise = new THREE.MeshPhysicalMaterial({
    color: '#176a72', roughness: .27, metalness: .5, clearcoat: .74, clearcoatRoughness: .2,
    envMapIntensity: 1.2
  });
  const deepBlue = new THREE.MeshStandardMaterial({
    color: '#10445a', roughness: .48, metalness: .26, envMapIntensity: .58
  });
  const gold = new THREE.MeshPhysicalMaterial({
    color: '#a77d42', roughness: .4, metalness: .68, clearcoat: .4, envMapIntensity: 1.2
  });
  const warmIvory = new THREE.MeshPhysicalMaterial({
    color: '#d0bb8b', roughness: .48, metalness: .16, clearcoat: .2, envMapIntensity: .72
  });
  const portal = new THREE.MeshStandardMaterial({
    color: '#133247', roughness: .94, metalness: .02, side: THREE.DoubleSide
  });
  const floorMaterial = new THREE.MeshPhysicalMaterial({
    color: '#3e5b5e', roughness: .34, metalness: .2, clearcoat: .32, clearcoatRoughness: .38,
    bumpMap: noise, bumpScale: .012, envMapIntensity: .78
  });
  const materials = [stone, limestone, turquoise, deepBlue, gold, warmIvory, portal, floorMaterial];

  const addMesh = (geometry, material, position, options = {}) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(...position);
    mesh.castShadow = options.castShadow !== false;
    mesh.receiveShadow = options.receiveShadow !== false;
    scene.add(mesh);
    return mesh;
  };
  const addBox = (position, size, material, options) => addMesh(new THREE.BoxGeometry(...size), material, position, options);
  const addCylinder = (position, top, bottom, height, material, sides = 48) =>
    addMesh(new THREE.CylinderGeometry(top, bottom, height, sides, 1), material, position);

  const hemisphere = new THREE.HemisphereLight('#c4d6d1', '#1b3040', 1.25);
  scene.add(hemisphere);
  const sunlight = new THREE.DirectionalLight('#ffdfaa', 2.35);
  sunlight.position.set(-5.4, 10.5, 7.5);
  sunlight.castShadow = true;
  sunlight.shadow.mapSize.set(768, 768);
  sunlight.shadow.blurSamples = 4;
  sunlight.shadow.camera.left = -10;
  sunlight.shadow.camera.right = 10;
  sunlight.shadow.camera.top = 11;
  sunlight.shadow.camera.bottom = -3;
  sunlight.shadow.camera.near = .5;
  sunlight.shadow.camera.far = 35;
  sunlight.shadow.bias = -.00025;
  sunlight.shadow.normalBias = .025;
  sunlight.shadow.radius = 5;
  scene.add(sunlight);
  const portalBounce = new THREE.PointLight('#4ca3a0', 6.5, 9, 1.8);
  portalBounce.position.set(0, 3, -1.8);
  scene.add(portalBounce);
  const goldBounce = new THREE.PointLight('#dfb56f', 2.2, 12, 1.7);
  goldBounce.position.set(-4.8, 4.8, 1);
  scene.add(goldBounce);
  sunlight.shadow.autoUpdate = false;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;

  // Reflective courtyard with muted inlaid geometry, generated without image assets.
  const floor = addMesh(new THREE.PlaneGeometry(19, 17), floorMaterial, [0, -.035, -1.2], { castShadow: false });
  floor.rotation.x = -Math.PI / 2;
  addBox([0, -.19, -1.2], [12.4, .32, 9.5], deepBlue, { castShadow: false });
  for (let x = -5; x <= 5; x += 1) addBox([x, .012, -1.2], [.009, .008, 8.2], gold, { castShadow: false });
  for (let z = -5; z <= 3; z += 1) addBox([0, .013, z], [10.5, .008, .009], gold, { castShadow: false });

  // Eight-point girih medallions embedded in the courtyard.
  for (const x of [-4, -1.35, 1.35, 4]) {
    for (const z of [-3.6, -.9, 1.8]) {
      const medallionMaterial = Math.round((x + z) * 10) % 2 ? gold : warmIvory;
      const points = [];
      for (let i = 0; i < 16; i += 1) {
        const angle = i * Math.PI / 8;
        const radius = i % 2 ? .18 : .35;
        points.push(new THREE.Vector2(Math.cos(angle) * radius, Math.sin(angle) * radius));
      }
      const shape = new THREE.Shape(points);
      const tile = addMesh(new THREE.ShapeGeometry(shape), medallionMaterial, [x, .022, z], { castShadow: false });
      tile.rotation.x = -Math.PI / 2;
      const ring = addMesh(new THREE.RingGeometry(.39, .405, 8), turquoise, [x, .024, z], { castShadow: false });
      ring.rotation.x = -Math.PI / 2;
    }
  }

  // Extruded iwan wall with a true pointed-arch opening and carved reveals.
  const wallGeometry = new THREE.ExtrudeGeometry(createArchShape(), {
    depth: .5, bevelEnabled: true, bevelSegments: 3, steps: 1, bevelSize: .045, bevelThickness: .06, curveSegments: 24
  });
  addMesh(wallGeometry, stone, [0, 0, -3.2]);
  addMesh(new THREE.ShapeGeometry(createPortalShape(), 32), portal, [0, 0, -3.29], { castShadow: false });
  const innerReveal = addMesh(new THREE.ExtrudeGeometry(createPortalShape(), {
    depth: .12, bevelEnabled: false, curveSegments: 28
  }), deepBlue, [0, 0, -2.96]);

  const archCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-2.86, .51, -2.57),
    new THREE.Vector3(-2.76, 2.25, -2.57),
    new THREE.Vector3(-2.17, 4.37, -2.57),
    new THREE.Vector3(0, 5.76, -2.57),
    new THREE.Vector3(2.17, 4.37, -2.57),
    new THREE.Vector3(2.76, 2.25, -2.57),
    new THREE.Vector3(2.86, .51, -2.57)
  ]);
  addMesh(new THREE.TubeGeometry(archCurve, 112, .095, 12, false), gold, [0, 0, 0]);
  const innerArchCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-2.52, .66, -2.48),
    new THREE.Vector3(-2.39, 2.48, -2.48),
    new THREE.Vector3(-1.82, 4.31, -2.48),
    new THREE.Vector3(0, 5.43, -2.48),
    new THREE.Vector3(1.82, 4.31, -2.48),
    new THREE.Vector3(2.39, 2.48, -2.48),
    new THREE.Vector3(2.52, .66, -2.48)
  ]);
  addMesh(new THREE.TubeGeometry(innerArchCurve, 112, .035, 8, false), warmIvory, [0, 0, 0], { castShadow: false });

  // Pier bases, shafts and capitals carry the arch rather than floating ornament.
  for (const x of [-3.34, -2.78, 2.78, 3.34]) {
    addBox([x, .24, -2.62], [.65, .42, .92], limestone);
    addBox([x, .5, -2.62], [.72, .12, .98], gold);
    addCylinder([x, 2.58, -2.62], .24, .33, 4.05, stone, 32);
    addCylinder([x, 2.58, -2.62], .29, .29, 3.86, limestone, 32);
    addBox([x, 4.62, -2.62], [.83, .23, 1.05], warmIvory);
    addBox([x, 4.81, -2.62], [.7, .14, .92], turquoise);
    addBox([x, 4.91, -2.62], [.91, .08, 1.12], gold);
  }

  // Muqarnas-inspired faceted cells follow the arch crown in stepped courses.
  for (let row = 0; row < 5; row += 1) {
    const count = 7 - row;
    const y = 4.72 - row * .36;
    const span = 2.14 - row * .25;
    for (let index = 0; index < count; index += 1) {
      const x = count === 1 ? 0 : (index / (count - 1) - .5) * span * 2;
      const cell = addMesh(new THREE.ConeGeometry(.18 + row * .012, .27, 4, 1), (row + index) % 2 ? gold : warmIvory, [x, y, -2.47]);
      cell.rotation.y = Math.PI / 4;
    }
  }

  // Drum, bulbous glazed dome, slim gilt bands and side kiosks.
  addBox([0, 6.18, -3.12], [6.9, .28, .72], limestone);
  addCylinder([0, 6.42, -3.12], 1.13, 1.33, .34, warmIvory, 64);
  const centralDome = addMesh(new THREE.SphereGeometry(1.15, 64, 32, 0, Math.PI * 2, 0, Math.PI / 2), turquoise, [0, 6.58, -3.12]);
  centralDome.castShadow = true;
  for (const radius of [.79, 1.07]) {
    const band =     addMesh(new THREE.TorusGeometry(radius, .038, 10, 64), gold, [0, 6.58 + Math.sqrt(Math.max(0, 1 - (radius / 1.15) ** 2)) * 1.15, -3.12]).rotation.x = -Math.PI / 2;
  }
  addCylinder([0, 7.71, -3.12], .16, .2, .28, gold, 32);
  addMesh(new THREE.SphereGeometry(.16, 24, 16), warmIvory, [0, 7.89, -3.12]);
  for (const x of [-4.18, 4.18]) {
    addBox([x, 4.91, -3.08], [1.12, .25, .75], limestone);
    addCylinder([x, 5.18, -3.08], .49, .6, .32, gold, 40);
    addMesh(new THREE.SphereGeometry(.54, 40, 24, 0, Math.PI * 2, 0, Math.PI / 2), deepBlue, [x, 5.3, -3.08]);
    addMesh(new THREE.TorusGeometry(.52, .025, 8, 48), warmIvory, [x, 5.32, -3.08], { castShadow: false }).rotation.x = -Math.PI / 2;
    addCylinder([x, 5.88, -3.08], .075, .11, .13, gold, 24);
  }

  root.dataset.scene = 'ready';
  const resizeObserver = new ResizeObserver(() => {
    if (disposed) return;
    const width = Math.max(1, stage.clientWidth);
    const height = Math.max(1, stage.clientHeight);
    camera.aspect = width / height;
    camera.position.z = width < 600 ? 19 : width < 950 ? 17.5 : 15.7;
    camera.fov = width < 600 ? 43 : 39;
    camera.updateProjectionMatrix();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, width < 760 ? 1 : 1.2));
    renderer.setSize(width, height, false);
    start(900);
  });

  function render(now) {
    if (disposed || document.hidden) return;
    const paused = root.classList.contains('fy-motion-paused') || motionPreference.matches;
    if (!paused && now - lastFrame < 50) {
      raf = requestAnimationFrame(render);
      return;
    }
    lastFrame = now;
    const elapsed = paused ? 0 : now * .001;
    const targetX = pointerX * .46;
    const targetY = 4.55 + pointerY * .13 + Math.sin(elapsed * .18) * .035;
    camera.position.x += (targetX - camera.position.x) * .025;
    camera.position.y += (targetY - camera.position.y) * .025;
    camera.lookAt(pointerX * .1, 3.05 + Math.sin(elapsed * .13) * .035, -1.45);
    currentLight += (lightTarget - currentLight) * .018;
    portalBounce.intensity = 8.5 + currentLight * 1.7;
    goldBounce.intensity = 2.8 + Math.max(0, currentLight) * .8;
    renderer.render(scene, camera);
    if (!paused && now < motionDeadline) raf = requestAnimationFrame(render);
    else raf = 0;
  }

  const start = (duration = 2600) => {
    if (disposed || document.hidden) return;
    motionDeadline = Math.max(motionDeadline, performance.now() + duration);
    if (root.classList.contains('fy-motion-paused') || motionPreference.matches) {
      render(performance.now());
      return;
    }
    if (!raf) raf = requestAnimationFrame(render);
  };
  const stop = () => {
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
    if (!disposed && !document.hidden) render(performance.now());
  };
  const onPointerMove = (event) => {
    if (root.classList.contains('fy-motion-paused') || motionPreference.matches) return;
    const rect = stage.getBoundingClientRect();
    const nextX = Math.max(-1, Math.min(1, ((event.clientX - rect.left) / rect.width - .5) * 2));
    const nextY = Math.max(-1, Math.min(1, ((event.clientY - rect.top) / rect.height - .5) * 2));
    if (Math.abs(nextX - pointerX) + Math.abs(nextY - pointerY) < .02) return;
    pointerX = nextX;
    pointerY = nextY;
    start(1300);
  };
  const onAmbient = (event) => {
    const next = event.detail?.state;
    if (stateLight[next] === undefined) return;
    lightTarget = stateLight[next];
    start(1800);
  };
  const onMotionChange = () => {
    if (root.classList.contains('fy-motion-paused') || motionPreference.matches) stop();
    else start();
  };
  const onVisibilityChange = () => {
    if (document.hidden) {
      if (raf) cancelAnimationFrame(raf);
      raf = 0;
    } else start();
  };

  stage.addEventListener('pointermove', onPointerMove, { passive: true });
  window.addEventListener('fahmyar:ambient', onAmbient);
  document.addEventListener('visibilitychange', onVisibilityChange);
  motionPreference.addEventListener?.('change', onMotionChange);
  const motionObserver = new MutationObserver(onMotionChange);
  motionObserver.observe(root, { attributes: true, attributeFilter: ['class'] });
  resizeObserver.observe(stage);
  start(1800);

  window.addEventListener('pagehide', () => {
    disposed = true;
    if (raf) cancelAnimationFrame(raf);
    resizeObserver.disconnect();
    motionObserver.disconnect();
    stage.removeEventListener('pointermove', onPointerMove);
    window.removeEventListener('fahmyar:ambient', onAmbient);
    document.removeEventListener('visibilitychange', onVisibilityChange);
    motionPreference.removeEventListener?.('change', onMotionChange);
    scene.traverse((object) => {
      if (object.isMesh) object.geometry.dispose();
    });
    materials.forEach((material) => material.dispose());
    environment.dispose();
    noise.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    root.dataset.scene = 'disposed';
  }, { once: true });
}
