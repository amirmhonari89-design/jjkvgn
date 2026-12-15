import * as THREE from './vendor/three.module.min.js';

const palette = {
  idle: { glow: 0.14, tint: 0x7dc7ba },
  focused: { glow: 0.24, tint: 0x99d5c7 },
  thinking: { glow: 0.62, tint: 0x40b6b5 },
  streaming: { glow: 0.48, tint: 0x55c5c1 },
  success: { glow: 0.34, tint: 0xd8bd83 },
  error: { glow: 0.08, tint: 0xd39b83 },
  offline: { glow: 0.07, tint: 0x9caeb2 },
  'provider-disabled': { glow: 0.1, tint: 0xc3aa7a }
};
const MAX_PIXEL_RATIO = 1.25;
const LOW_PIXEL_RATIO = 0.72;

function appendLineSegments(target, points) {
  for (let i = 0; i < points.length - 1; i += 1) {
    const first = points[i].isVector3 ? points[i].toArray() : points[i];
    const second = points[i + 1].isVector3 ? points[i + 1].toArray() : points[i + 1];
    target.push(...first, ...second);
  }
}

function makeGirih(scale, x, y, z, layers) {
  const place = (px, py, pz = 0) => [x + px * scale, y + py * scale, z + pz * scale];
  const star = [];
  for (let i = 0; i <= 16; i += 1) {
    const angle = (i % 16) * Math.PI / 8;
    const radius = i % 2 === 0 ? 1 : 0.64;
    star.push(place(Math.cos(angle), Math.sin(angle)));
  }
  appendLineSegments(layers.gold, star);
  for (const [radius, rotation, layer, zOffset] of [[0.56, 0, layers.teal, 0.002], [0.4, Math.PI / 4, layers.gold, 0.004]]) {
    const square = [];
    for (let i = 0; i <= 4; i += 1) {
      const angle = rotation + Math.PI / 4 + i * Math.PI / 2;
      square.push(place(Math.cos(angle) * radius, Math.sin(angle) * radius, zOffset));
    }
    appendLineSegments(layer, square);
  }
  for (let i = 0; i < 8; i += 1) {
    const angle = i * Math.PI / 4;
    appendLineSegments(layers.teal, [place(0, 0, 0.006), place(Math.cos(angle) * 0.64, Math.sin(angle) * 0.64, 0.006)]);
  }
}

function pointedArchShape(width, height) {
  const shape = new THREE.Shape();
  shape.moveTo(-width / 2, 0);
  shape.lineTo(width / 2, 0);
  shape.lineTo(width / 2, height * 0.55);
  shape.quadraticCurveTo(width / 2, height * 0.86, 0, height);
  shape.quadraticCurveTo(-width / 2, height * 0.86, -width / 2, height * 0.55);
  shape.closePath();
  return shape;
}

export function createIdentityScene(canvas) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: false,
    powerPreference: 'low-power',
    premultipliedAlpha: true
  });
  let pixelRatio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
  const lowPixelRatio = Math.min(pixelRatio, LOW_PIXEL_RATIO);
  let slowFrames = 0;
  renderer.setPixelRatio(pixelRatio);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xc9d9d3, 15, 34);
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 70);
  camera.position.set(0, 5.3, 21);
  camera.lookAt(0, 4.8, 0);
  scene.add(new THREE.HemisphereLight(0xe9f3ec, 0x41536a, 1.85));
  const sun = new THREE.DirectionalLight(0xffe6bd, 3.15);
  sun.position.set(-6, 12, 8);
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0x54b8bf, 0.9);
  fill.position.set(4, 7, 7);
  scene.add(fill);

  const sandstone = new THREE.MeshLambertMaterial({ color: 0xc7a975 });
  const paleStone = new THREE.MeshLambertMaterial({ color: 0xe7d2a8 });
  const darkRecess = new THREE.MeshLambertMaterial({ color: 0x163951 });
  const turquoise = new THREE.MeshPhongMaterial({
    color: 0x168d92,
    specular: 0x8bcfc5,
    shininess: 42,
    emissive: 0x075258,
    emissiveIntensity: 0.14
  });
  const gold = new THREE.MeshPhongMaterial({ color: 0xd8b875, specular: 0xffe6ad, shininess: 36 });
  const girihTeal = new THREE.LineBasicMaterial({ color: 0x54b6b1, transparent: true, opacity: 0.82 });
  const girihGold = new THREE.LineBasicMaterial({ color: 0xd8b875, transparent: true, opacity: 0.95 });
  const stage = new THREE.Group();
  scene.add(stage);

  const wall = new THREE.Shape();
  wall.moveTo(-4.3, 0);
  wall.lineTo(4.3, 0);
  wall.lineTo(4.3, 8.55);
  wall.lineTo(-4.3, 8.55);
  wall.closePath();
  const opening = new THREE.Path();
  opening.moveTo(2.1, 0);
  opening.lineTo(-2.1, 0);
  opening.lineTo(-2.1, 4.25);
  opening.quadraticCurveTo(-2.1, 6.4, 0, 7.75);
  opening.quadraticCurveTo(2.1, 6.4, 2.1, 4.25);
  opening.closePath();
  wall.holes.push(opening);
  const facade = new THREE.Mesh(new THREE.ExtrudeGeometry(wall, { depth: 0.48, bevelEnabled: true, bevelSegments: 2, steps: 1, bevelSize: 0.045, bevelThickness: 0.045 }), sandstone);
  facade.position.set(0, 0.18, -0.7);
  stage.add(facade);

  const recess = new THREE.Mesh(new THREE.ExtrudeGeometry(pointedArchShape(4.05, 7.6), { depth: 0.05, bevelEnabled: false, curveSegments: 20 }), darkRecess);
  recess.position.set(0, 0.2, -0.82);
  stage.add(recess);
  const borderPoints = [];
  const archCurve = new THREE.QuadraticBezierCurve3(new THREE.Vector3(-2.1, 4.25, -0.13), new THREE.Vector3(-2.1, 6.4, -0.13), new THREE.Vector3(0, 7.75, -0.13));
  borderPoints.push(...archCurve.getPoints(32));
  const archRight = new THREE.QuadraticBezierCurve3(new THREE.Vector3(0, 7.75, -0.13), new THREE.Vector3(2.1, 6.4, -0.13), new THREE.Vector3(2.1, 4.25, -0.13));
  borderPoints.push(...archRight.getPoints(32).slice(1));

  const pilasterGeometry = new THREE.BoxGeometry(0.23, 8.1, 0.27);
  for (const x of [-3.35, -2.95, 2.95, 3.35]) {
    const pillar = new THREE.Mesh(pilasterGeometry, paleStone);
    pillar.position.set(x, 4.25, -0.1);
    stage.add(pillar);
  }
  const cap = new THREE.Mesh(new THREE.BoxGeometry(8.7, 0.18, 0.62), gold);
  cap.position.set(0, 8.67, -0.45);
  stage.add(cap);

  const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 28, 0, Math.PI * 2, 0, Math.PI / 2), turquoise);
  dome.scale.set(2.18, 2.35, 1.68);
  dome.position.set(0, 8.73, -0.52);
  stage.add(dome);
  const domeRibVertices = [];
  for (let i = 0; i < 16; i += 1) {
    const angle = i * Math.PI / 8;
    const points = [];
    for (let step = 0; step <= 20; step += 1) {
      const theta = (Math.PI / 2) * (step / 20);
      points.push(new THREE.Vector3(
        2.185 * Math.sin(theta) * Math.cos(angle),
        8.735 + 2.355 * Math.cos(theta),
        -0.52 + 1.685 * Math.sin(theta) * Math.sin(angle)
      ));
    }
    appendLineSegments(domeRibVertices, points);
  }
  const domeRib = new THREE.LineSegments(
    new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(domeRibVertices, 3)),
    new THREE.LineBasicMaterial({ color: 0xead8ad, transparent: true, opacity: 0.52 })
  );
  stage.add(domeRib);
  const finial = new THREE.Group();
  const finialStem = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.08, 0.55, 10), gold);
  finialStem.position.y = 0.24;
  const finialOrb = new THREE.Mesh(new THREE.SphereGeometry(0.13, 16, 12), gold);
  finialOrb.position.y = 0.56;
  finial.add(finialStem, finialOrb);
  finial.position.set(0, 11.04, -0.52);
  stage.add(finial);

  const girihVertices = { gold: [], teal: [] };
  for (const side of [-1, 1]) {
    for (const row of [2.4, 4.6, 6.8]) makeGirih(0.35, side * 3.35, row, -0.06, girihVertices);
  }
  makeGirih(0.55, 0, 4.9, -0.76, girihVertices);
  appendLineSegments(girihVertices.gold, borderPoints.map((point) => [point.x, point.y + 0.2, point.z]));
  for (const [vertices, material] of [[girihVertices.gold, girihGold], [girihVertices.teal, girihTeal]]) {
    const lines = new THREE.LineSegments(
      new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3)),
      material
    );
    stage.add(lines);
  }

  const water = new THREE.Mesh(
    new THREE.PlaneGeometry(13, 18, 1, 1),
    new THREE.MeshPhongMaterial({ color: 0x4d9294, specular: 0xc1e8de, shininess: 70, transparent: true, opacity: 0.83, depthWrite: false })
  );
  water.rotation.x = -Math.PI / 2;
  water.position.set(0, 0.06, 3.8);
  water.renderOrder = 2;
  stage.add(water);
  const reflectedDome = new THREE.Mesh(
    dome.geometry,
    new THREE.MeshBasicMaterial({ color: 0x4fb5b0, transparent: true, opacity: 0.17, side: THREE.DoubleSide, depthWrite: false })
  );
  reflectedDome.scale.set(2.18, -1.05, 1.68);
  reflectedDome.position.set(0, 0.045, -0.52);
  reflectedDome.renderOrder = 1;
  stage.add(reflectedDome);
  const ripples = [];
  const rippleMaterial = new THREE.MeshBasicMaterial({ color: 0xa2d7cc, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false });
  for (let i = 0; i < 5; i += 1) {
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.35 + i * 0.22, 0.37 + i * 0.22, 64), rippleMaterial);
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(0, 0.075, 2.5);
    ring.scale.set(1, 0.42, 1);
    ring.renderOrder = 3;
    stage.add(ring);
    ripples.push(ring);
  }

  const ground = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshLambertMaterial({ color: 0xaab8ad }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(0, -0.12, 0);
  stage.add(ground);

  let animationFrame = 0;
  let lastTime = 0;
  let elapsed = 0;
  let disposed = false;
  let width = 0;
  let height = 0;
  const frameInterval = 1000 / 30;

  function resize() {
    if (disposed) return;
    const rect = canvas.getBoundingClientRect();
    const nextWidth = Math.max(1, Math.floor(rect.width));
    const nextHeight = Math.max(1, Math.floor(rect.height));
    if (nextWidth === width && nextHeight === height) return;
    width = nextWidth;
    height = nextHeight;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
  }

  function render(now) {
    animationFrame = 0;
    if (disposed) return;
    if (lastTime && now - lastTime < frameInterval) {
      animationFrame = window.requestAnimationFrame(render);
      return;
    }
    resize();
    const delta = lastTime ? Math.min((now - lastTime) / 1000, 0.05) : 0;
    lastTime = now;
    if (delta > 0.045 && pixelRatio > lowPixelRatio) {
      slowFrames += 1;
      if (slowFrames >= 3) {
        pixelRatio = lowPixelRatio;
        renderer.setPixelRatio(pixelRatio);
        slowFrames = 0;
      }
    } else {
      slowFrames = 0;
    }
    elapsed += delta;
    for (let i = 0; i < ripples.length; i += 1) {
      const phase = (elapsed * 0.12 + i / ripples.length) % 1;
      ripples[i].scale.set(0.72 + phase * 1.4, (0.72 + phase * 1.4) * 0.42, 1);
      rippleMaterial.opacity = 0.12 * (1 - phase);
    }
    renderer.render(scene, camera);
    animationFrame = window.requestAnimationFrame(render);
  }

  const setState = (state) => {
    if (!Object.prototype.hasOwnProperty.call(palette, state)) return;
    const visual = palette[state];
    fill.color.setHex(visual.tint);
    fill.intensity = 0.55 + visual.glow * 0.65;
    turquoise.emissiveIntensity = visual.glow;
    girihTeal.opacity = 0.45 + visual.glow * 0.62;
  };

  function start() {
    if (disposed || animationFrame) return;
    resize();
    lastTime = 0;
    animationFrame = window.requestAnimationFrame(render);
  }

  function stop() {
    if (!animationFrame) return;
    window.cancelAnimationFrame(animationFrame);
    animationFrame = 0;
    lastTime = 0;
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    stop();
    observer.disconnect();
    canvas.removeEventListener('webglcontextlost', handleContextLost);
    canvas.removeEventListener('webglcontextrestored', handleContextRestored);
    const geometries = new Set();
    const materials = new Set();
    scene.traverse((object) => {
      if (object.geometry) geometries.add(object.geometry);
      if (Array.isArray(object.material)) object.material.forEach((material) => materials.add(material));
      else if (object.material) materials.add(object.material);
    });
    geometries.forEach((geometry) => geometry.dispose());
    materials.forEach((material) => material.dispose());
    renderer.dispose();
    renderer.forceContextLoss();
  }

  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  const handleContextLost = (event) => {
    event.preventDefault();
    stop();
  };
  const handleContextRestored = () => {
    if (!disposed) start();
  };
  canvas.addEventListener('webglcontextlost', handleContextLost);
  canvas.addEventListener('webglcontextrestored', handleContextRestored);
  canvas.dataset.identityScene = 'ready';
  setState('idle');
  resize();
  return { start, stop, dispose, setState };
}
