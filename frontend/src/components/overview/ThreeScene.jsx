import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';

const CHAPTER_NAMES = ['hero', 'problem', 'data', 'forecast', 'control', 'risk', 'agent', 'results', 'try'];

function beam(group, start, end, radius, material) {
  const from = new THREE.Vector3(...start);
  const to = new THREE.Vector3(...end);
  const direction = to.clone().sub(from);
  const mesh = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, direction.length(), 5),
    material,
  );
  mesh.position.copy(from.add(to).multiplyScalar(0.5));
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize());
  group.add(mesh);
  return mesh;
}

function createScene() {
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x07152e, 0.026);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
  camera.position.set(9, 6, 11);

  const ambient = new THREE.HemisphereLight(0x9fc8ff, 0x07152e, 2.0);
  scene.add(ambient);
  const keyLight = new THREE.DirectionalLight(0x60dfff, 2.5);
  keyLight.position.set(-5, 9, 8);
  scene.add(keyLight);

  const root = new THREE.Group();
  scene.add(root);
  const groundMaterial = new THREE.MeshStandardMaterial({
    color: 0x102344, roughness: 0.92, metalness: 0.08,
  });
  const ground = new THREE.Mesh(new THREE.CylinderGeometry(11, 12, 0.5, 8), groundMaterial);
  ground.position.y = -0.32;
  root.add(ground);

  const buildingMaterial = new THREE.MeshStandardMaterial({
    color: 0x18365b, roughness: 0.75, emissive: 0x07142b, emissiveIntensity: 0.5,
  });
  const roofMaterial = new THREE.MeshStandardMaterial({
    color: 0x28466a, roughness: 0.68, emissive: 0x0b2548, emissiveIntensity: 0.35,
  });
  [
    { x: -3.4, z: -1.6, w: 2.5, h: 2.3, d: 2.1 },
    { x: 0.0, z: -2.7, w: 2.5, h: 3.2, d: 2.4 },
    { x: 3.4, z: -1.2, w: 2.7, h: 1.8, d: 2.0 },
    { x: -0.5, z: 1.8, w: 2.7, h: 2.1, d: 2.1 },
  ].forEach(({ x, z, w, h, d }) => {
    const building = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), buildingMaterial);
    building.position.set(x, h / 2 - 0.18, z);
    root.add(building);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(w + 0.1, 0.16, d + 0.1), roofMaterial);
    roof.position.set(x, h - 0.1, z);
    root.add(roof);
    for (let row = 0; row < Math.floor(h); row += 1) {
      for (let col = -1; col <= 1; col += 1) {
        const window = new THREE.Mesh(
          new THREE.BoxGeometry(0.12, 0.16, 0.035),
          new THREE.MeshBasicMaterial({ color: (row + col) % 2 ? 0x4fdfff : 0xfbbf24 }),
        );
        window.position.set(x + col * 0.42, 0.38 + row * 0.62, z + d / 2 + 0.025);
        root.add(window);
      }
    }
  });

  const solarMaterial = new THREE.MeshStandardMaterial({
    color: 0x174878, roughness: 0.32, metalness: 0.48,
    emissive: 0xb77918, emissiveIntensity: 0.14,
  });
  const solarGroup = new THREE.Group();
  root.add(solarGroup);
  for (let row = 0; row < 3; row += 1) {
    for (let col = 0; col < 4; col += 1) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.08, 0.65), solarMaterial);
      panel.position.set(-4.4 + col * 1.05, 0.15, 3.2 + row * 0.84);
      panel.rotation.x = -0.16;
      solarGroup.add(panel);
      const stand = new THREE.Mesh(
        new THREE.BoxGeometry(0.08, 0.28, 0.08),
        new THREE.MeshStandardMaterial({ color: 0x93a7c2, metalness: 0.6, roughness: 0.5 }),
      );
      stand.position.set(panel.position.x, -0.02, panel.position.z);
      solarGroup.add(stand);
    }
  }

  const batteryGroup = new THREE.Group();
  root.add(batteryGroup);
  const batteryShell = new THREE.Mesh(
    new THREE.BoxGeometry(2.2, 1.35, 1.2),
    new THREE.MeshStandardMaterial({ color: 0x143457, roughness: 0.58, metalness: 0.25 }),
  );
  batteryShell.position.set(4.5, 0.42, 3.0);
  batteryGroup.add(batteryShell);
  const batteryFill = new THREE.Mesh(
    new THREE.BoxGeometry(1.86, 0.86, 0.08),
    new THREE.MeshStandardMaterial({
      color: 0x3ee8ff, emissive: 0x12d9ff, emissiveIntensity: 1.2, roughness: 0.38,
    }),
  );
  batteryFill.position.set(4.5, 0.42, 3.62);
  batteryFill.scale.y = 0.72;
  batteryGroup.add(batteryFill);
  for (let x = -0.72; x <= 0.72; x += 0.48) {
    const cell = new THREE.Mesh(
      new THREE.BoxGeometry(0.08, 0.92, 0.09),
      new THREE.MeshBasicMaterial({ color: 0x9ab8d5 }),
    );
    cell.position.set(4.5 + x, 0.42, 3.64);
    batteryGroup.add(cell);
  }

  const towerGroup = new THREE.Group();
  root.add(towerGroup);
  const towerMaterial = new THREE.MeshStandardMaterial({
    color: 0xb7c7d8, metalness: 0.72, roughness: 0.38,
    emissive: 0x12223c, emissiveIntensity: 0.5,
  });
  const towerX = 7.0;
  const towerZ = -2.5;
  beam(towerGroup, [towerX - 0.9, 0, towerZ], [towerX - 0.35, 4.7, towerZ], 0.055, towerMaterial);
  beam(towerGroup, [towerX + 0.9, 0, towerZ], [towerX + 0.35, 4.7, towerZ], 0.055, towerMaterial);
  beam(towerGroup, [towerX - 0.35, 4.7, towerZ], [towerX + 0.35, 4.7, towerZ], 0.055, towerMaterial);
  for (let level = 0; level < 5; level += 1) {
    const y0 = level * 0.88;
    const y1 = y0 + 0.88;
    beam(towerGroup, [towerX - 0.9 + level * 0.11, y0, towerZ], [towerX + 0.9 - level * 0.11, y1, towerZ], 0.025, towerMaterial);
    beam(towerGroup, [towerX + 0.9 - level * 0.11, y0, towerZ], [towerX - 0.9 + level * 0.11, y1, towerZ], 0.025, towerMaterial);
  }
  beam(towerGroup, [towerX - 1.45, 4.0, towerZ], [towerX + 1.45, 4.0, towerZ], 0.045, towerMaterial);
  beam(towerGroup, [towerX - 1.15, 3.0, towerZ], [towerX + 1.15, 3.0, towerZ], 0.04, towerMaterial);

  const wireMaterial = new THREE.LineBasicMaterial({ color: 0x3ee8ff, transparent: true, opacity: 0.68 });
  const wire = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(towerX - 1.4, 4.0, towerZ),
    new THREE.Vector3(4.8, 3.3, -2.0),
    new THREE.Vector3(1.0, 3.1, -2.1),
    new THREE.Vector3(-3.2, 2.4, -1.8),
  ]);
  root.add(new THREE.Line(wire, wireMaterial));
  const lowerWire = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(towerX - 1.1, 3.0, towerZ),
    new THREE.Vector3(4.4, 2.5, -0.5),
    new THREE.Vector3(0.0, 2.2, 0.2),
    new THREE.Vector3(-3.0, 1.8, 0.3),
  ]);
  root.add(new THREE.Line(lowerWire, new THREE.LineBasicMaterial({ color: 0xfbbf24, transparent: true, opacity: 0.48 })));

  const forecastGroup = new THREE.Group();
  const forecastCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(-5, 2.5, 0),
    new THREE.Vector3(-3.5, 3.4, 0.5),
    new THREE.Vector3(-2, 2.7, 1.0),
    new THREE.Vector3(0, 3.3, 1.5),
    new THREE.Vector3(2, 2.6, 2.0),
    new THREE.Vector3(4, 3.0, 2.3),
  ]);
  const forecastRibbon = new THREE.Mesh(
    new THREE.TubeGeometry(forecastCurve, 36, 0.045, 6, false),
    new THREE.MeshBasicMaterial({ color: 0x5eead4, transparent: true, opacity: 0.9 }),
  );
  forecastGroup.add(forecastRibbon);
  forecastGroup.visible = false;
  root.add(forecastGroup);

  const networkGroup = new THREE.Group();
  const networkPoints = [
    [-3, 2, 1], [-1, 3, 2], [1, 2.4, 2], [3, 3.4, 2.8], [4.5, 1.8, 2.8], [0, 1.3, -1],
  ].map((point) => new THREE.Vector3(...point));
  const networkLines = [];
  for (let i = 0; i < networkPoints.length - 1; i += 1) {
    networkLines.push(networkPoints[i], networkPoints[(i + 2) % networkPoints.length]);
  }
  const networkGeometry = new THREE.BufferGeometry().setFromPoints(networkLines);
  networkGroup.add(new THREE.LineSegments(
    networkGeometry,
    new THREE.LineBasicMaterial({ color: 0x5eead4, transparent: true, opacity: 0.75 }),
  ));
  networkPoints.forEach((point) => {
    const node = new THREE.Mesh(
      new THREE.SphereGeometry(0.13, 8, 6),
      new THREE.MeshBasicMaterial({ color: 0x5eead4 }),
    );
    node.position.copy(point);
    networkGroup.add(node);
  });
  networkGroup.visible = false;
  root.add(networkGroup);

  const stressGroup = new THREE.Group();
  const stressPulse = new THREE.Mesh(
    new THREE.TorusGeometry(4.6, 0.08, 6, 48),
    new THREE.MeshBasicMaterial({ color: 0xfb7185, transparent: true, opacity: 0.65 }),
  );
  stressPulse.rotation.x = Math.PI / 2;
  stressPulse.position.y = 0.12;
  stressGroup.add(stressPulse);
  stressGroup.visible = false;
  root.add(stressGroup);

  const views = [
    new THREE.Vector3(9, 6, 11), new THREE.Vector3(10, 5, 8), new THREE.Vector3(8, 5.4, 7),
    new THREE.Vector3(6, 5.6, 9), new THREE.Vector3(7, 4.8, 8), new THREE.Vector3(9, 6, 9),
    new THREE.Vector3(8, 7, 10), new THREE.Vector3(6, 5, 11), new THREE.Vector3(10, 6, 12),
  ];

  return {
    scene,
    camera,
    root,
    solarMaterial,
    batteryFill,
    towerMaterial,
    forecastGroup,
    networkGroup,
    stressGroup,
    views,
  };
}

export default function ThreeScene({ activeChapter = 0 }) {
  const wrapperRef = useRef(null);
  const canvasRef = useRef(null);
  const sceneRef = useRef(null);
  const activeChapterRef = useRef(activeChapter);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    activeChapterRef.current = activeChapter;
  }, [activeChapter]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrapper = wrapperRef.current;
    if (!canvas || !wrapper) return undefined;
    if (!window.WebGL2RenderingContext) {
      setFailed(true);
      return undefined;
    }

    let renderer;
    let frameId = 0;
    let visible = false;
    let previousTime = 0;
    try {
      const context = canvas.getContext('webgl2', { alpha: true, antialias: true, powerPreference: 'low-power' });
      if (!context) {
        setFailed(true);
        return undefined;
      }
      renderer = new THREE.WebGLRenderer({ canvas, context, alpha: true, antialias: true, powerPreference: 'low-power' });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
      renderer.setClearColor(0x07152e, 0);
      const composition = createScene();
      sceneRef.current = composition;

      const resize = () => {
        const width = Math.max(1, wrapper.clientWidth);
        const height = Math.max(1, wrapper.clientHeight);
        composition.camera.aspect = width / height;
        composition.camera.updateProjectionMatrix();
        renderer.setSize(width, height, false);
      };
      const resizeObserver = new ResizeObserver(resize);
      resizeObserver.observe(wrapper);
      resize();

      const animate = (time) => {
        frameId = 0;
        if (!visible || document.hidden) return;
        if (previousTime && time - previousTime < 1000 / 60) {
          frameId = window.requestAnimationFrame(animate);
          return;
        }
        const delta = previousTime ? Math.min((time - previousTime) / 1000, 0.05) : 0;
        previousTime = time;
        composition.root.rotation.y += delta * 0.012;
        const currentChapter = activeChapterRef.current;
        const desired = composition.views[currentChapter] || composition.views[0];
        composition.camera.position.lerp(desired, 0.018);
        composition.camera.lookAt(0, 1, 0);
        if (composition.stressGroup.visible) {
          composition.stressGroup.children[0].scale.setScalar(1 + Math.sin(time / 650) * 0.04);
        }
        renderer.render(composition.scene, composition.camera);
        frameId = window.requestAnimationFrame(animate);
      };
      const start = () => {
        if (visible && !document.hidden && !frameId) frameId = window.requestAnimationFrame(animate);
      };
      const stop = () => {
        if (frameId) window.cancelAnimationFrame(frameId);
        frameId = 0;
        previousTime = 0;
      };
      const visibilityObserver = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        if (visible) start();
        else stop();
      }, { threshold: 0.05 });
      visibilityObserver.observe(wrapper);
      const onVisibilityChange = () => (document.hidden ? stop() : start());
      document.addEventListener('visibilitychange', onVisibilityChange);

      const dispose = () => {
        stop();
        resizeObserver.disconnect();
        visibilityObserver.disconnect();
        document.removeEventListener('visibilitychange', onVisibilityChange);
        composition.scene.traverse((object) => {
          if (object.geometry) object.geometry.dispose();
          if (object.material) {
            const materials = Array.isArray(object.material) ? object.material : [object.material];
            materials.forEach((material) => material.dispose());
          }
        });
        renderer.dispose();
        sceneRef.current = null;
      };
      canvas.__disposeOverviewScene = dispose;
    } catch {
      setFailed(true);
      renderer?.dispose();
      return undefined;
    }

    return () => {
      canvas.__disposeOverviewScene?.();
      delete canvas.__disposeOverviewScene;
    };
  }, []);

  useEffect(() => {
    const composition = sceneRef.current;
    if (!composition) return;
    composition.solarMaterial.emissiveIntensity = activeChapter === 2 ? 0.95 : 0.14;
    composition.batteryFill.scale.y = activeChapter === 4 ? 0.88 : 0.62;
    composition.towerMaterial.emissiveIntensity = activeChapter === 5 ? 1.1 : 0.5;
    composition.forecastGroup.visible = activeChapter === 3;
    composition.stressGroup.visible = activeChapter === 5;
    composition.networkGroup.visible = activeChapter === 6;
  }, [activeChapter]);

  return (
    <div ref={wrapperRef} className="overview-three-scene">
      {failed ? (
        <div className={`overview-static-scene chapter-${CHAPTER_NAMES[activeChapter] || 'hero'}`} data-overview-static="webgl-unavailable" aria-hidden="true">
          <div className="overview-static-grid" />
          <span className="static-sun" />
          <span className="static-building building-one" />
          <span className="static-building building-two" />
          <span className="static-solar-row" />
          <span className="static-battery" />
          <span className="static-power-line" />
          <span className="static-highlight" />
          <span className="static-scene-caption">Dusk power grid · static research visualization</span>
        </div>
      ) : (
        <canvas ref={canvasRef} aria-hidden="true" className="overview-three-canvas" />
      )}
    </div>
  );
}
