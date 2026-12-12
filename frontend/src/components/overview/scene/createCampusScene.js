import * as THREE from 'three';
import { STORY_LABELS } from './sceneConstants';
import {
  addInstances,
  addTube,
  createFlow,
  curveThrough,
  makeLabelAnchor,
  updateFlow,
} from './sceneUtils';

const BUILDINGS = [
  { x: -7.0, z: -2.4, width: 2.4, height: 2.5, depth: 2.0 },
  { x: -4.1, z: -3.2, width: 2.2, height: 3.8, depth: 2.0 },
  { x: -1.3, z: -2.8, width: 2.6, height: 2.9, depth: 2.2 },
  { x: 1.8, z: -2.2, width: 2.6, height: 2.2, depth: 2.1 },
  { x: 4.8, z: -1.8, width: 2.2, height: 3.3, depth: 2.0 },
  { x: -4.7, z: 1.0, width: 2.5, height: 2.4, depth: 2.0 },
  { x: 0.1, z: 1.6, width: 2.8, height: 3.0, depth: 2.3 },
];

function addGround(root) {
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(72, 54),
    new THREE.MeshStandardMaterial({ color: 0x10182f, roughness: 0.96, metalness: 0.03 }),
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.46;
  root.add(ground);

  const points = [];
  for (let x = -26; x <= 26; x += 1) {
    points.push(x, -0.42, -20, x, -0.42, 20);
  }
  for (let z = -20; z <= 20; z += 1) {
    points.push(-26, -0.42, z, 26, -0.42, z);
  }
  const gridGeometry = new THREE.BufferGeometry();
  gridGeometry.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
  root.add(new THREE.LineSegments(
    gridGeometry,
    new THREE.LineBasicMaterial({ color: 0x3f79a6, transparent: true, opacity: 0.12 }),
  ));

  const roadMaterial = new THREE.MeshStandardMaterial({ color: 0x151d34, roughness: 0.84 });
  const road = new THREE.Mesh(new THREE.BoxGeometry(28, 0.035, 1.0), roadMaterial);
  road.position.set(-1.5, -0.39, 5.2);
  root.add(road);
  const roadEdge = new THREE.Mesh(
    new THREE.BoxGeometry(25, 0.018, 0.035),
    new THREE.MeshBasicMaterial({ color: 0x58d9ee, transparent: true, opacity: 0.32 }),
  );
  roadEdge.position.set(-1.5, -0.36, 4.75);
  root.add(roadEdge);
}

function addBuildings(root) {
  const bodyMaterial = new THREE.MeshStandardMaterial({
    color: 0x152d4b,
    roughness: 0.76,
    metalness: 0.12,
    emissive: 0x08142b,
    emissiveIntensity: 0.55,
  });
  const roofMaterial = new THREE.MeshStandardMaterial({
    color: 0x294365,
    roughness: 0.62,
    metalness: 0.22,
    emissive: 0x102748,
    emissiveIntensity: 0.36,
  });
  const windows = [];
  BUILDINGS.forEach((building, buildingIndex) => {
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(building.width, building.height, building.depth),
      bodyMaterial,
    );
    body.position.set(building.x, building.height / 2 - 0.2, building.z);
    root.add(body);
    const roof = new THREE.Mesh(
      new THREE.BoxGeometry(building.width + 0.14, 0.16, building.depth + 0.14),
      roofMaterial,
    );
    roof.position.set(building.x, building.height - 0.12, building.z);
    root.add(roof);

    const levels = Math.max(2, Math.floor(building.height / 0.65));
    for (let level = 0; level < levels; level += 1) {
      for (let column = -1; column <= 1; column += 1) {
        const x = building.x + column * 0.55;
        const y = 0.38 + level * 0.62;
        windows.push({
          position: [x, y, building.z + building.depth / 2 + 0.025],
          color: (level + column + buildingIndex) % 3 === 0 ? 0xffc46c : 0x54def4,
        });
        windows.push({
          position: [building.x + building.width / 2 + 0.025, y, building.z + column * 0.45],
          color: (level + column + buildingIndex) % 3 === 0 ? 0xffc46c : 0x54def4,
          side: true,
        });
      }
    }
  });
  const faceWindows = windows.filter(({ side }) => !side);
  const sideWindows = windows.filter(({ side }) => side);
  const faceMesh = addInstances(
    root,
    new THREE.BoxGeometry(0.16, 0.19, 0.035),
    new THREE.MeshBasicMaterial({ color: 0xffffff }),
    faceWindows.map(({ position }) => ({ position })),
  );
  const sideMesh = addInstances(
    root,
    new THREE.BoxGeometry(0.035, 0.19, 0.16),
    new THREE.MeshBasicMaterial({ color: 0xffffff }),
    sideWindows.map(({ position }) => ({ position })),
  );
  [faceWindows, sideWindows].forEach((records, meshIndex) => {
    const mesh = meshIndex === 0 ? faceMesh : sideMesh;
    records.forEach((record, index) => mesh.setColorAt(index, new THREE.Color(record.color)));
  });
  faceMesh.instanceColor.needsUpdate = true;
  sideMesh.instanceColor.needsUpdate = true;
  return { windowMeshes: [faceMesh, sideMesh] };
}

function addSolarPanels(root) {
  const panelTransforms = [];
  const cellTransforms = [];
  const supportTransforms = [];
  const tilt = -0.22;
  for (let row = 0; row < 4; row += 1) {
    for (let column = 0; column < 7; column += 1) {
      const x = -8.0 + column * 1.05;
      const z = 2.4 + row * 1.05;
      panelTransforms.push({ position: [x, 0.16, z], rotation: [tilt, 0, 0] });
      for (let cellRow = 0; cellRow < 2; cellRow += 1) {
        for (let cellColumn = 0; cellColumn < 3; cellColumn += 1) {
          cellTransforms.push({
            position: [
              x - 0.27 + cellColumn * 0.27,
              0.2,
              z - 0.2 + cellRow * 0.4,
            ],
            rotation: [tilt, 0, 0],
          });
        }
      }
      supportTransforms.push({ position: [x - 0.32, -0.06, z] });
      supportTransforms.push({ position: [x + 0.32, -0.06, z] });
    }
  }
  const panelMaterial = new THREE.MeshStandardMaterial({
    color: 0x184b77,
    roughness: 0.28,
    metalness: 0.55,
    emissive: 0x56391a,
    emissiveIntensity: 0.2,
  });
  const cellMaterial = new THREE.MeshStandardMaterial({
    color: 0x20749a,
    roughness: 0.24,
    metalness: 0.48,
    emissive: 0x0b3452,
    emissiveIntensity: 0.5,
  });
  addInstances(root, new THREE.BoxGeometry(0.94, 0.045, 0.82), panelMaterial, panelTransforms);
  addInstances(root, new THREE.BoxGeometry(0.24, 0.012, 0.35), cellMaterial, cellTransforms);
  addInstances(
    root,
    new THREE.BoxGeometry(0.055, 0.34, 0.055),
    new THREE.MeshStandardMaterial({ color: 0x9caec2, metalness: 0.68, roughness: 0.35 }),
    supportTransforms,
  );
  return panelMaterial;
}

function addBattery(root, socMinimum, socMaximum) {
  const x = 6.8;
  const z = 3.6;
  const bodyMaterial = new THREE.MeshStandardMaterial({
    color: 0x152d49,
    roughness: 0.5,
    metalness: 0.38,
    emissive: 0x07192f,
    emissiveIntensity: 0.65,
  });
  const shell = new THREE.Mesh(new THREE.BoxGeometry(2.2, 1.75, 1.6), bodyMaterial);
  shell.position.set(x, 0.42, z);
  root.add(shell);
  const face = new THREE.Mesh(
    new THREE.BoxGeometry(1.82, 1.37, 0.06),
    new THREE.MeshStandardMaterial({ color: 0x08182d, metalness: 0.34, roughness: 0.42 }),
  );
  face.position.set(x, 0.42, z + 0.83);
  root.add(face);

  const trackHeight = 1.14;
  const trackBottom = -0.15;
  const track = new THREE.Mesh(
    new THREE.BoxGeometry(0.44, trackHeight, 0.075),
    new THREE.MeshBasicMaterial({ color: 0x13263b }),
  );
  track.position.set(x, trackBottom + trackHeight / 2, z + 0.88);
  root.add(track);
  const fill = new THREE.Mesh(
    new THREE.BoxGeometry(0.34, trackHeight, 0.09),
    new THREE.MeshStandardMaterial({
      color: 0x42eaff,
      emissive: 0x21dfff,
      emissiveIntensity: 1.2,
      roughness: 0.32,
    }),
  );
  fill.position.set(x, trackBottom + trackHeight / 2, z + 0.94);
  root.add(fill);

  const bandMaterial = new THREE.MeshBasicMaterial({ color: 0xffc266 });
  [socMinimum, socMaximum].forEach((fraction) => {
    const marker = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.022, 0.025), bandMaterial);
    marker.position.set(x, trackBottom + trackHeight * fraction, z + 1.01);
    root.add(marker);
  });
  for (let index = 0; index < 5; index += 1) {
    const vent = new THREE.Mesh(
      new THREE.BoxGeometry(0.12, 0.027, 0.025),
      new THREE.MeshBasicMaterial({ color: 0x80abc4 }),
    );
    vent.position.set(x - 0.68 + index * 0.34, 0.42, z + 0.88);
    root.add(vent);
  }
  makeLabelAnchor(root, [x, 1.66, z + 1.0], 'battery', STORY_LABELS.battery, [4, 7], 'is-cyan');
  return { fill, trackBottom, trackHeight, socMinimum, socMaximum };
}

function addTransformer(root) {
  const transformer = new THREE.Group();
  transformer.position.set(8.8, 0, -2.8);
  root.add(transformer);
  const body = new THREE.Mesh(
    new THREE.BoxGeometry(1.25, 1.25, 1.05),
    new THREE.MeshStandardMaterial({
      color: 0x243b52,
      roughness: 0.56,
      metalness: 0.45,
      emissive: 0x091b30,
      emissiveIntensity: 0.65,
    }),
  );
  body.position.y = 0.3;
  transformer.add(body);
  for (let index = 0; index < 3; index += 1) {
    const coil = new THREE.Mesh(
      new THREE.CylinderGeometry(0.13, 0.13, 0.6, 8),
      new THREE.MeshStandardMaterial({ color: 0x9baec1, metalness: 0.72, roughness: 0.34 }),
    );
    coil.position.set(-0.3 + index * 0.3, 1.18, 0);
    transformer.add(coil);
  }
}

function addTransmission(root) {
  const x = 12.0;
  const z = -6.1;
  const tower = new THREE.Group();
  root.add(tower);
  const metal = new THREE.MeshStandardMaterial({
    color: 0xa2b4c8,
    metalness: 0.72,
    roughness: 0.36,
    emissive: 0x192a3e,
    emissiveIntensity: 0.5,
  });
  const beams = [
    [[x - 1.0, 0, z], [x - 0.35, 5.2, z]],
    [[x + 1.0, 0, z], [x + 0.35, 5.2, z]],
    [[x - 0.35, 5.2, z], [x + 0.35, 5.2, z]],
  ];
  for (let level = 0; level < 6; level += 1) {
    const lowY = level * 0.78;
    const highY = lowY + 0.78;
    const lowHalfWidth = 1.0 - level * 0.1;
    const highHalfWidth = lowHalfWidth - 0.1;
    beams.push(
      [[x - lowHalfWidth, lowY, z], [x + highHalfWidth, highY, z]],
      [[x + lowHalfWidth, lowY, z], [x - highHalfWidth, highY, z]],
    );
  }
  beams.push(
    [[x - 1.7, 4.25, z], [x + 1.7, 4.25, z]],
    [[x - 1.35, 3.3, z], [x + 1.35, 3.3, z]],
  );
  beams.forEach(([start, end]) => {
    const from = new THREE.Vector3(...start);
    const to = new THREE.Vector3(...end);
    const direction = to.clone().sub(from);
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, direction.length(), 5), metal);
    beam.position.copy(from.add(to).multiplyScalar(0.5));
    beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction.normalize());
    tower.add(beam);
  });

  const wirePaths = [];
  [3.3, 3.8, 4.25].forEach((height, index) => {
    const curve = curveThrough([
      [x - 1.5, height, z],
      [7.4, height - 0.76, z + 0.2],
      [0.2, height - 1.05, z + 0.9],
      [-8.0, height - 0.64, z + 1.5],
      [-19, height - 0.1, z + 1.9],
    ]);
    addTube(
      root,
      curve,
      0.017,
      new THREE.MeshBasicMaterial({
        color: index === 1 ? 0xffbe66 : 0x61e5ff,
        transparent: true,
        opacity: 0.72,
      }),
      70,
      5,
    );
    wirePaths.push(curve);
  });
  return { x, z, wirePaths };
}

function addTrees(root) {
  const positions = [
    [-10.2, -2.3], [-9.7, 1.5], [3.5, 6.8], [5.4, 6.1], [10.0, 1.8], [-7.8, 7.4],
  ];
  const transforms = positions.map(([x, z], index) => ({
    position: [x, 0.42 + (index % 2) * 0.18, z],
    scale: [0.8 + (index % 3) * 0.12, 1.0 + (index % 2) * 0.15, 0.8 + (index % 3) * 0.12],
  }));
  addInstances(
    root,
    new THREE.ConeGeometry(0.56, 1.45, 6),
    new THREE.MeshStandardMaterial({
      color: 0x153b43,
      roughness: 0.92,
      emissive: 0x092a34,
      emissiveIntensity: 0.45,
    }),
    transforms,
  );
}

function addForecast(root) {
  const group = new THREE.Group();
  root.add(group);
  const curve = curveThrough([
    [-8.0, 3.4, 2.5],
    [-5.8, 3.8, 3.2],
    [-3.1, 3.35, 4.2],
    [-0.5, 4.0, 4.7],
    [2.4, 3.55, 3.7],
    [5.0, 4.0, 2.7],
  ]);
  addTube(
    group,
    curve,
    0.045,
    new THREE.MeshBasicMaterial({ color: 0x69edfa, transparent: true, opacity: 0.8, depthWrite: false }),
    56,
    5,
  );
  const glow = new THREE.Mesh(
    new THREE.SphereGeometry(0.085, 10, 8),
    new THREE.MeshBasicMaterial({ color: 0xb6fcff }),
  );
  group.add(glow);
  return { group, curve, glow };
}

function addStressWave(root, wirePaths, violationCount) {
  const group = new THREE.Group();
  root.add(group);
  const baseCurve = wirePaths[1];
  const red = addTube(
    group,
    baseCurve,
    0.058,
    new THREE.MeshBasicMaterial({ color: 0xff536f, transparent: true, opacity: 0, depthWrite: false }),
    88,
    6,
  );
  const cyan = addTube(
    group,
    baseCurve,
    0.035,
    new THREE.MeshBasicMaterial({ color: 0x46efff, transparent: true, opacity: 0, depthWrite: false }),
    88,
    6,
  );
  const wave = new THREE.Mesh(
    new THREE.SphereGeometry(0.1, 12, 10),
    new THREE.MeshBasicMaterial({ color: 0xff7185, transparent: true, depthWrite: false }),
  );
  group.add(wave);
  makeLabelAnchor(
    root,
    [-3.0, 4.45, -4.2],
    'stress',
    `${STORY_LABELS.stress} · ${violationCount} violations`,
    [5],
    'is-amber',
  );
  return { group, red, cyan, wave, curve: baseCurve };
}

function addNetwork(root, nodeCount) {
  const group = new THREE.Group();
  root.add(group);
  const positions = Array.from({ length: nodeCount }, (_, index) => {
    const row = Math.floor(index / 6);
    const column = index % 6;
    const building = BUILDINGS[index % BUILDINGS.length];
    return new THREE.Vector3(
      -8.0 + column * 2.35,
      2.8 + row * 0.45 + (index % 3) * 0.16,
      -4.2 + row * 2.2 + (building.z < 0 ? -0.2 : 0.25),
    );
  });
  const edgeVertices = [];
  for (let index = 0; index < positions.length; index += 1) {
    if (index + 1 < positions.length) edgeVertices.push(positions[index], positions[index + 1]);
    if (index + 6 < positions.length) edgeVertices.push(positions[index], positions[index + 6]);
    if (index % 2 === 0 && index + 7 < positions.length) edgeVertices.push(positions[index], positions[index + 7]);
  }
  const lineGeometry = new THREE.BufferGeometry().setFromPoints(edgeVertices);
  group.add(new THREE.LineSegments(
    lineGeometry,
    new THREE.LineBasicMaterial({
      color: 0x64edff,
      transparent: true,
      opacity: 0.34,
      depthWrite: false,
    }),
  ));
  const nodeMesh = addInstances(
    group,
    new THREE.SphereGeometry(0.1, 10, 8),
    new THREE.MeshBasicMaterial({ color: 0xffffff }),
    positions.map((position) => ({ position: position.toArray() })),
    true,
  );
  positions.forEach((_, index) => {
    nodeMesh.setColorAt(index, new THREE.Color(index === 0 ? 0xffbb60 : 0x56e9ff));
  });
  nodeMesh.instanceColor.needsUpdate = true;
  group.visible = false;
  makeLabelAnchor(
    root,
    [0.5, 5.0, -2.7],
    'network',
    `${nodeCount} ${STORY_LABELS.network}`,
    [6],
    'is-cyan',
  );
  return { group, positions, nodeMesh };
}

export function createCampusScene({ facts }) {
  const group = new THREE.Group();
  group.position.x = -1.5;
  addGround(group);
  const { windowMeshes } = addBuildings(group);
  const solarMaterial = addSolarPanels(group);
  const battery = addBattery(group, facts.socMinimum, facts.socMaximum);
  addTransformer(group);
  const tower = addTransmission(group);
  addTrees(group);

  const solarBattery = createFlow(group, [
    [-7.5, 0.42, 3.0], [-4.6, 1.1, 4.2], [0.4, 1.4, 4.0], [4.1, 1.4, 3.9], [6.8, 0.8, 3.6],
  ], 26, 0xffb64c, 0.047, 0.075);
  const solarBuildings = createFlow(group, [
    [-7.4, 0.5, 3.1], [-5.8, 1.7, 0.1], [-2.4, 2.5, -1.8], [0.1, 2.5, 0.8], [2.5, 1.9, -1.8],
  ], 18, 0xfbbf5b, 0.041, 0.067);
  const batteryBuildings = createFlow(group, [
    [6.8, 0.7, 3.5], [5.0, 1.4, 1.5], [2.4, 2.6, 0.5], [-0.6, 2.8, -1.4], [-4.0, 2.1, -2.4],
  ], 26, 0x37e9ff, 0.056, 0.073);
  const gridBuildings = createFlow(group, [
    [18, 3.1, -4.4], [11.0, 3.4, -3.5], [7.2, 2.4, -2.4], [2.3, 2.7, -1.8], [-3.5, 2.6, -2.7],
  ], 20, 0xb4e9ff, 0.05, 0.065);
  const flows = [solarBattery, solarBuildings, batteryBuildings, gridBuildings];

  const forecast = addForecast(group);
  const stress = addStressWave(group, tower.wirePaths, facts.violations);
  const network = addNetwork(group, facts.mcpTools);
  const helper = new THREE.Object3D();
  let chapterStartedAt = 0;
  let previousChapter = -1;

  return {
    group,
    battery,
    solarMaterial,
    windowMeshes,
    flows,
    forecast,
    stress,
    network,
    animate(time, chapter, lowQuality) {
      if (chapter !== previousChapter) {
        previousChapter = chapter;
        chapterStartedAt = time;
      }
      const visibility = {
        forecast: chapter === 3,
        stress: chapter === 5,
        network: chapter === 6,
      };
      forecast.group.visible = visibility.forecast;
      network.group.visible = visibility.network;
      stress.group.visible = visibility.stress;
      flows.forEach((flow, index) => {
        const enabled = chapter >= 3;
        flow.mesh.visible = enabled;
        if (!enabled) return;
        flow.speed = [0.047, 0.041, 0.056, 0.05][index] * (1 + Math.max(0, chapter - 3) * 0.035);
        const density = [0.42, 0.72, 1, 0.86, 0.7, 0.82][chapter - 3] || 0.7;
        updateFlow(flow, time, helper, density * (lowQuality ? 0.5 : 1));
      });

      const midpoint = (facts.socMinimum + facts.socMaximum) / 2;
      const range = facts.socMaximum - facts.socMinimum;
      const state = chapter === 4
        ? midpoint + range * 0.44 * Math.sin(time * 0.00072)
        : midpoint;
      const boundedState = THREE.MathUtils.clamp(state, facts.socMinimum, facts.socMaximum);
      battery.fill.scale.y = boundedState;
      battery.fill.position.y = battery.trackBottom + battery.trackHeight * boundedState / 2;

      if (chapter === 5) {
        const recovery = Math.min(1, (time - chapterStartedAt) / 3500);
        stress.red.material.opacity = 0.74 * (1 - recovery);
        stress.cyan.material.opacity = 0.18 + recovery * 0.48;
        stress.wave.material.color.setRGB(1 - recovery * 0.7, 0.28 + recovery * 0.62, 0.42 + recovery * 0.58);
        stress.wave.position.copy(stress.curve.getPointAt(((time - chapterStartedAt) * 0.00018) % 1));
      } else {
        stress.red.material.opacity = 0;
        stress.cyan.material.opacity = 0;
      }

      forecast.glow.position.copy(forecast.curve.getPointAt((time * 0.00011) % 1));
      network.positions.forEach((position, index) => {
        helper.position.copy(position);
        helper.scale.setScalar(index === 0
          ? 0.9 + 0.35 * (0.5 + 0.5 * Math.sin(time * 0.004))
          : 0.88 + 0.12 * Math.sin(time * 0.0018 + index));
        helper.updateMatrix();
        network.nodeMesh.setMatrixAt(index, helper.matrix);
      });
      network.nodeMesh.instanceMatrix.needsUpdate = true;
      solarMaterial.emissiveIntensity = chapter >= 3 ? 0.28 + 0.14 * Math.sin(time * 0.0007) : 0.12;
      windowMeshes.forEach((mesh) => { mesh.instanceColor.needsUpdate = true; });
    },
  };
}
