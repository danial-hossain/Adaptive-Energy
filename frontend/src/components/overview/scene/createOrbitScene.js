import * as THREE from 'three';
import { STORY_LABELS } from './sceneConstants';
import {
  addTube,
  makeLabelAnchor,
} from './sceneUtils';

const EARTH_RADIUS = 2.25;
const DHAKA = { longitude: 90.41, latitude: 23.81 };

function surfacePoint(longitude, latitude, radius = EARTH_RADIUS) {
  const lat = THREE.MathUtils.degToRad(latitude);
  const lon = THREE.MathUtils.degToRad(longitude);
  return new THREE.Vector3(
    radius * Math.cos(lat) * Math.sin(lon),
    radius * Math.sin(lat),
    radius * Math.cos(lat) * Math.cos(lon),
  );
}

function landCoordinates(mask) {
  const points = [];
  const stride = 2;
  for (let y = 2; y < mask.height - 2; y += stride) {
    for (let x = 0; x < mask.width; x += stride) {
      const offset = (y * mask.width + x) * 4;
      if (mask.data[offset] < 128) continue;
      const longitude = (x / mask.width) * 360 - 180;
      const latitude = 90 - (y / mask.height) * 180;
      const position = surfacePoint(longitude, latitude, EARTH_RADIUS + 0.025);
      points.push(position.x, position.y, position.z);
    }
  }
  return points;
}

function addAtmosphere(earth) {
  const geometry = new THREE.SphereGeometry(EARTH_RADIUS * 1.035, 48, 32);
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.BackSide,
    vertexShader: `
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        vNormal = normalize(normalMatrix * normal);
        vView = normalize(-mvPosition.xyz);
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: `
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        float fresnel = pow(1.0 - max(dot(normalize(vNormal), normalize(vView)), 0.0), 2.8);
        vec3 cyan = vec3(0.12, 0.78, 1.0);
        vec3 dusk = vec3(0.98, 0.39, 0.23);
        vec3 rim = mix(cyan, dusk, smoothstep(-0.2, 0.8, vNormal.y));
        gl_FragColor = vec4(rim, fresnel * 0.84);
      }
    `,
  });
  const atmosphere = new THREE.Mesh(geometry, material);
  earth.add(atmosphere);
}

function addSatellite(earth, position) {
  const satellite = new THREE.Group();
  satellite.position.copy(position.clone().multiplyScalar(1.2));
  satellite.lookAt(position.clone().multiplyScalar(2.2));
  const hull = new THREE.Mesh(
    new THREE.BoxGeometry(0.13, 0.1, 0.12),
    new THREE.MeshStandardMaterial({
      color: 0xf6d58a,
      emissive: 0xc36a2d,
      emissiveIntensity: 1.3,
      metalness: 0.55,
      roughness: 0.36,
    }),
  );
  satellite.add(hull);
  const panelMaterial = new THREE.MeshStandardMaterial({
    color: 0x1d7da8,
    emissive: 0x0b3765,
    emissiveIntensity: 0.8,
    metalness: 0.62,
    roughness: 0.28,
  });
  [-0.25, 0.25].forEach((x) => {
    const panel = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.035, 0.14), panelMaterial);
    panel.position.x = x;
    satellite.add(panel);
  });
  earth.add(satellite);
  return satellite;
}

export function createOrbitScene(mask, facts) {
  const group = new THREE.Group();
  group.position.set(-3.05, 0, 0);
  const earth = new THREE.Group();
  group.add(earth);

  earth.add(new THREE.Mesh(
    new THREE.SphereGeometry(EARTH_RADIUS, 48, 32),
    new THREE.MeshStandardMaterial({
      color: 0x16355f,
      roughness: 0.88,
      metalness: 0.08,
      transparent: true,
      opacity: 0.3,
    }),
  ));

  const pointsGeometry = new THREE.BufferGeometry();
  pointsGeometry.setAttribute('position', new THREE.Float32BufferAttribute(landCoordinates(mask), 3));
  const land = new THREE.Points(
    pointsGeometry,
    new THREE.PointsMaterial({
      color: 0xaaf7ff,
      size: 0.035,
      transparent: true,
      opacity: 0.95,
      depthWrite: false,
      sizeAttenuation: true,
    }),
  );
  earth.add(land);
  addAtmosphere(earth);

  const dhakaPoint = surfacePoint(DHAKA.longitude, DHAKA.latitude, EARTH_RADIUS + 0.04);
  const beacon = new THREE.Group();
  beacon.position.copy(dhakaPoint);
  beacon.lookAt(dhakaPoint.clone().multiplyScalar(2));
  earth.add(beacon);
  beacon.add(new THREE.Mesh(
    new THREE.SphereGeometry(0.07, 16, 10),
    new THREE.MeshBasicMaterial({ color: 0xffc15d }),
  ));
  const beaconStem = new THREE.Mesh(
    new THREE.CylinderGeometry(0.018, 0.035, 0.35, 8),
    new THREE.MeshBasicMaterial({ color: 0xffa53d }),
  );
  beaconStem.position.y = 0.18;
  beacon.add(beaconStem);
  const beaconHalo = new THREE.Mesh(
    new THREE.TorusGeometry(0.18, 0.012, 8, 40),
    new THREE.MeshBasicMaterial({ color: 0xffb74d, transparent: true, opacity: 0.9 }),
  );
  beaconHalo.rotation.x = Math.PI / 2;
  beaconHalo.position.y = 0.04;
  beacon.add(beaconHalo);
  const beaconLight = new THREE.PointLight(0xffa94a, 2.3, 1.7);
  beacon.add(beaconLight);
  const dhakaLabelPosition = dhakaPoint.clone().multiplyScalar(1.18);
  dhakaLabelPosition.x -= 0.8;
  makeLabelAnchor(earth, dhakaLabelPosition.toArray(), 'dhaka', STORY_LABELS.dhaka, [0, 1, 2], 'is-amber');

  const satellitePosition = surfacePoint(DHAKA.longitude + 8, DHAKA.latitude + 6, EARTH_RADIUS + 0.5);
  addSatellite(earth, satellitePosition);

  const sourceSpecs = [
    { id: 'nsrdb', text: STORY_LABELS.nsrdb, coordinate: [DHAKA.longitude + 8, DHAKA.latitude + 6], lift: 0.6, color: 0xffbd63, satellite: true },
    { id: 'noaa', text: `${STORY_LABELS.noaa} ${facts.noaaStation}`, coordinate: [DHAKA.longitude - 2.2, DHAKA.latitude + 0.5], lift: 0.45, color: 0x56e5ff },
    { id: 'opsd', text: STORY_LABELS.opsd, coordinate: [10.4, 51.2], lift: 0.9, color: 0x85e8ff },
    { id: 'owid', text: STORY_LABELS.owid, coordinate: [40, -8], lift: 0.85, color: 0xffbd63 },
    { id: 'synthetic', text: STORY_LABELS.synthetic, coordinate: [-110, 30], lift: 1.05, color: 0xaa85ff },
  ];
  const target = dhakaPoint.clone().multiplyScalar(1.02);
  const arcs = sourceSpecs.map((source, index) => {
    const start = surfacePoint(source.coordinate[0], source.coordinate[1], EARTH_RADIUS + source.lift);
    const midpoint = start.clone().add(target).multiplyScalar(0.5);
    midpoint.normalize().multiplyScalar(EARTH_RADIUS + 1.25 + index * 0.08);
    const curve = new THREE.QuadraticBezierCurve3(start, midpoint, target);
    const arcGroup = new THREE.Group();
    earth.add(arcGroup);
    addTube(
      arcGroup,
      curve,
      source.id === 'synthetic' ? 0.012 : 0.015,
      new THREE.MeshBasicMaterial({
        color: source.color,
        transparent: true,
        opacity: source.id === 'synthetic' ? 0.62 : 0.82,
        depthWrite: false,
      }),
      64,
      5,
    );
    const pulse = new THREE.Mesh(
      new THREE.SphereGeometry(0.052, 10, 8),
      new THREE.MeshBasicMaterial({ color: source.color, transparent: true, depthWrite: false }),
    );
    arcGroup.add(pulse);
    const labelPosition = source.satellite ? start.clone().multiplyScalar(1.06) : curve.getPoint(0.22);
    if (['nsrdb', 'noaa', 'owid'].includes(source.id)) labelPosition.x -= 0.8;
    makeLabelAnchor(earth, labelPosition.toArray(), source.id, source.text, [0, 1, 2], source.id === 'synthetic' ? 'is-violet' : '');
    return { curve, pulse, phase: index * 0.19 };
  });

  return {
    group,
    earth,
    beacon,
    beaconHalo,
    arcs,
    animate(time, chapter) {
      earth.rotation.y = Math.sin(time * 0.00005) * 0.14 + time * 0.000018;
      const pulse = 0.82 + 0.18 * Math.sin(time * 0.0031);
      beacon.scale.setScalar(pulse);
      beaconHalo.scale.setScalar(0.82 + 0.22 * (0.5 + 0.5 * Math.sin(time * 0.0022)));
      arcs.forEach(({ curve, pulse: movingPulse, phase }, index) => {
        const progress = (time * 0.00013 + phase) % 1;
        movingPulse.position.copy(curve.getPointAt(progress));
        movingPulse.visible = chapter === 2 || (index === 0 && chapter < 2);
      });
    },
  };
}
