import * as THREE from 'three';

export function vector(values) {
  return new THREE.Vector3(...values);
}

export function curveThrough(values, curveType = 'centripetal') {
  return new THREE.CatmullRomCurve3(values.map(vector), false, curveType, 0.35);
}

export function addTube(group, curve, radius, material, segments = 64, sides = 6) {
  const mesh = new THREE.Mesh(
    new THREE.TubeGeometry(curve, segments, radius, sides, false),
    material,
  );
  group.add(mesh);
  return mesh;
}

export function addInstances(group, geometry, material, transforms, dynamic = false) {
  const mesh = new THREE.InstancedMesh(geometry, material, transforms.length);
  const helper = new THREE.Object3D();
  transforms.forEach(({ position, rotation = [0, 0, 0], scale = [1, 1, 1] }, index) => {
    helper.position.set(...position);
    helper.rotation.set(...rotation);
    helper.scale.set(...scale);
    helper.updateMatrix();
    mesh.setMatrixAt(index, helper.matrix);
  });
  if (dynamic) {
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.frustumCulled = false;
  }
  mesh.instanceMatrix.needsUpdate = true;
  group.add(mesh);
  return mesh;
}

export function makeLabelAnchor(group, position, id, text, visibleChapters, className = '') {
  const anchor = new THREE.Object3D();
  anchor.position.set(...position);
  anchor.userData.overviewLabel = { id, text, visibleChapters, className };
  group.add(anchor);
  return anchor;
}

export function createFlow(group, values, count, color, speed, size = 0.07) {
  const curve = curveThrough(values);
  const mesh = addInstances(
    group,
    new THREE.SphereGeometry(size, 8, 6),
    new THREE.MeshBasicMaterial({ color, transparent: true, depthWrite: false }),
    Array.from({ length: count }, () => ({
      position: [0, 0, 0],
      scale: [0, 0, 0],
    })),
    true,
  );
  return {
    curve,
    mesh,
    count,
    speed,
    offsets: Array.from({ length: count }, (_, index) => index / count),
  };
}

export function updateFlow(flow, time, helper, qualityScale = 1) {
  const count = Math.max(1, Math.ceil(flow.count * qualityScale));
  flow.mesh.count = count;
  for (let index = 0; index < count; index += 1) {
    const progress = (time * flow.speed / 1000 + flow.offsets[index]) % 1;
    helper.position.copy(flow.curve.getPointAt(progress));
    helper.scale.setScalar(0.82 + 0.18 * Math.sin(time * 0.004 + index));
    helper.updateMatrix();
    flow.mesh.setMatrixAt(index, helper.matrix);
  }
  flow.mesh.instanceMatrix.needsUpdate = true;
}

export function setGroupOpacity(group, opacity) {
  if (group.userData.overviewAppliedOpacity === opacity) return;
  group.userData.overviewAppliedOpacity = opacity;
  if (!group.userData.overviewOpacityMaterials) {
    const materials = new Set();
    group.traverse((object) => {
      const materialList = Array.isArray(object.material)
        ? object.material
        : object.material ? [object.material] : [];
      materialList.forEach((material) => materials.add(material));
    });
    group.userData.overviewOpacityMaterials = Array.from(materials);
  }
  group.userData.overviewOpacityMaterials.forEach((material) => {
    if (material.userData.overviewOriginalOpacity === undefined) {
      material.userData.overviewOriginalOpacity = material.opacity;
      material.userData.overviewOriginalTransparent = material.transparent;
      material.userData.overviewOriginalDepthWrite = material.depthWrite;
    }
    const base = material.userData.overviewOriginalOpacity;
    material.opacity = base * opacity;
    const transparent = opacity < 0.999 || material.userData.overviewOriginalTransparent;
    if (material.transparent !== transparent) {
      material.transparent = transparent;
      material.needsUpdate = true;
    }
    if (opacity < 0.999) material.depthWrite = false;
    else material.depthWrite = material.userData.overviewOriginalDepthWrite;
  });
}

export function disposeScene(scene) {
  const geometries = new Set();
  const materials = new Set();
  scene.traverse((object) => {
    if (object.geometry) geometries.add(object.geometry);
    const materialList = Array.isArray(object.material)
      ? object.material
      : object.material ? [object.material] : [];
    materialList.forEach((material) => materials.add(material));
  });
  geometries.forEach((geometry) => geometry.dispose());
  materials.forEach((material) => material.dispose());
}
