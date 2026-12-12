import * as THREE from 'three';
import { createCampusScene } from './createCampusScene';
import { createOrbitScene } from './createOrbitScene';
import { CAMERA_KEYFRAMES } from './sceneConstants';
import { curveThrough, setGroupOpacity, vector } from './sceneUtils';

function createSky(scene) {
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(180, 32, 24),
    new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      vertexShader: `
        varying vec3 vDirection;
        void main() {
          vDirection = normalize(position);
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }
      `,
      fragmentShader: `
        varying vec3 vDirection;
        void main() {
          float h = normalize(vDirection).y;
          vec3 navy = vec3(0.012, 0.028, 0.09);
          vec3 violet = vec3(0.11, 0.075, 0.20);
          vec3 orange = vec3(0.36, 0.16, 0.16);
          float horizon = exp(-pow((h + 0.02) * 7.0, 2.0));
          vec3 color = mix(violet, navy, smoothstep(0.06, 0.32, h));
          color = mix(color, orange, horizon * 0.62);
          gl_FragColor = vec4(color, 1.0);
        }
      `,
    }),
  );
  scene.add(sky);
  return sky;
}

function createStars(scene) {
  const coordinates = [];
  for (let index = 0; index < 280; index += 1) {
    const theta = index * 2.399963;
    const vertical = ((index * 37) % 97) / 97;
    const radius = 74 + (index % 9);
    const y = vertical * 70 + 12;
    const horizontal = Math.sqrt(Math.max(0, radius * radius - y * y));
    coordinates.push(Math.cos(theta) * horizontal, y, Math.sin(theta) * horizontal);
  }
  const stars = new THREE.Points(
    new THREE.BufferGeometry().setAttribute(
      'position',
      new THREE.Float32BufferAttribute(coordinates, 3),
    ),
    new THREE.PointsMaterial({
      color: 0xc9eaff,
      size: 0.07,
      transparent: true,
      opacity: 0.64,
      depthWrite: false,
      sizeAttenuation: true,
    }),
  );
  scene.add(stars);
  return stars;
}

function createTransitionFlash(camera) {
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthTest: false,
    depthWrite: false,
    uniforms: { uProgress: { value: 0 }, uVisible: { value: 0 } },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      varying vec2 vUv;
      uniform float uProgress;
      uniform float uVisible;
      void main() {
        float distanceFromCenter = length((vUv - 0.5) * vec2(0.86, 1.0));
        float cloud = smoothstep(0.58, 0.02, distanceFromCenter);
        float pulse = sin(uProgress * 3.14159265);
        float alpha = cloud * pulse * 0.44 * uVisible;
        gl_FragColor = vec4(0.35, 0.92, 1.0, alpha);
      }
    `,
  });
  const flash = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
  flash.position.set(0, 0, -0.5);
  flash.renderOrder = 20;
  camera.add(flash);
  return material;
}

function collectLabels(scene) {
  const labels = [];
  scene.traverse((object) => {
    if (object.userData.overviewLabel) {
      labels.push({ object, ...object.userData.overviewLabel });
    }
  });
  return labels;
}

function keyframe(index) {
  const config = CAMERA_KEYFRAMES[index] || CAMERA_KEYFRAMES[0];
  return {
    position: vector(config.position),
    target: vector(config.target),
    up: vector(config.up),
  };
}

export function createOverviewScene(mask, facts) {
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(new THREE.Color(0x17142f), 0.0065);
  const sky = createSky(scene);
  const stars = createStars(scene);

  const hemisphere = new THREE.HemisphereLight(0xb9c7ff, 0x1b1935, 1.35);
  scene.add(hemisphere);
  const sunset = new THREE.DirectionalLight(0xffb875, 2.0);
  sunset.position.set(-11, 15, 8);
  scene.add(sunset);
  const warmSunset = new THREE.Color(0xffc882);
  const duskSunset = sunset.color.clone();
  const cyanRim = new THREE.DirectionalLight(0x55dfff, 1.2);
  cyanRim.position.set(9, 8, -10);
  scene.add(cyanRim);

  const orbit = createOrbitScene(mask, facts);
  const campus = createCampusScene({ facts });
  scene.add(orbit.group, campus.group);

  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 260);
  camera.position.copy(keyframe(0).position);
  camera.up.copy(keyframe(0).up);
  camera.lookAt(keyframe(0).target);
  scene.add(camera);
  const flashMaterial = createTransitionFlash(camera);

  let activeChapter = 0;
  let orbitOpacity = 1;
  let campusOpacity = 0;
  let transition = {
    elapsed: 1.5,
    duration: 1.5,
    from: keyframe(0),
    to: keyframe(0),
    fromOrbit: 1,
    toOrbit: 1,
    fromCampus: 0,
    toCampus: 0,
    cameraPath: null,
    showFlash: false,
  };
  const labels = collectLabels(scene);

  const composition = {
    scene,
    camera,
    orbit,
    campus,
    stars,
    labels,
    activeChapter,
    lowQuality: false,
    setChapter(nextChapter) {
      const chapter = Math.max(0, Math.min(CAMERA_KEYFRAMES.length - 1, nextChapter));
      if (chapter === activeChapter) return;
      const from = {
        position: camera.position.clone(),
        target: new THREE.Vector3(),
        up: camera.up.clone(),
      };
      camera.getWorldDirection(from.target);
      from.target.multiplyScalar(8).add(camera.position);
      const to = keyframe(chapter);
      const duration = activeChapter === 2 && chapter === 3 ? 2.5 : 1.5;
      const cameraPath = activeChapter === 2 && chapter === 3
        ? curveThrough([
          from.position.toArray(),
          [0.25, 2.2, 4.2],
          [0.65, 1.0, 2.3],
          to.position.toArray(),
        ])
        : null;
      transition = {
        elapsed: 0,
        duration,
        from,
        to,
        fromOrbit: orbitOpacity,
        toOrbit: chapter <= 2 ? 1 : 0,
        fromCampus: campusOpacity,
        toCampus: chapter <= 2 ? 0 : 1,
        cameraPath,
        showFlash: activeChapter === 2 && chapter === 3,
      };
      activeChapter = chapter;
      composition.activeChapter = chapter;
    },
    setLowQuality() {
      composition.lowQuality = true;
      campus.flows.forEach((flow) => {
        flow.mesh.count = Math.max(1, Math.ceil(flow.count / 2));
      });
    },
    animate(time, delta) {
      transition.elapsed = Math.min(transition.duration, transition.elapsed + delta);
      const progress = transition.elapsed / transition.duration;
      const eased = progress * progress * (3 - 2 * progress);
      if (transition.cameraPath) camera.position.copy(transition.cameraPath.getPoint(eased));
      else camera.position.copy(transition.from.position).lerp(transition.to.position, eased);
      const target = transition.from.target.clone().lerp(transition.to.target, eased);
      camera.up.copy(transition.from.up).lerp(transition.to.up, eased).normalize();
      sunset.color.copy(duskSunset).lerp(warmSunset, activeChapter === 8 ? 0.28 : 0);
      sunset.intensity = activeChapter === 8 ? 2.15 : 2.0;
      if (activeChapter === 8 && progress >= 1) {
        const orbitAngle = time * 0.00001;
        const offset = transition.to.position.clone().sub(transition.to.target);
        const cosine = Math.cos(orbitAngle);
        const sine = Math.sin(orbitAngle);
        camera.position.set(
          transition.to.target.x + offset.x * cosine + offset.z * sine,
          transition.to.position.y,
          transition.to.target.z - offset.x * sine + offset.z * cosine,
        );
      } else {
        camera.position.y += Math.sin(time * 0.00035) * 0.028 * eased;
      }
      camera.lookAt(target);
      sky.position.copy(camera.position);
      sky.quaternion.copy(camera.quaternion);

      orbitOpacity = THREE.MathUtils.lerp(transition.fromOrbit, transition.toOrbit, eased);
      campusOpacity = THREE.MathUtils.lerp(transition.fromCampus, transition.toCampus, eased);
      setGroupOpacity(orbit.group, orbitOpacity);
      setGroupOpacity(campus.group, campusOpacity);
      orbit.animate(time, activeChapter);
      campus.animate(time, activeChapter, composition.lowQuality);
      stars.material.opacity = 0.58 + 0.08 * Math.sin(time * 0.0007);
      flashMaterial.uniforms.uProgress.value = progress;
      flashMaterial.uniforms.uVisible.value = transition.showFlash ? 1 : 0;
    },
  };
  return composition;
}
