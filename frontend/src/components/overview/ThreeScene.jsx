import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import landMaskUrl from '../../assets/overview/landmask.png';
import { storyFactsById } from '../../config/storyFacts';
import { createOverviewScene } from './scene/createOverviewScene';
import { disposeScene } from './scene/sceneUtils';

const CHAPTER_NAMES = ['hero', 'problem', 'data', 'forecast', 'control', 'risk', 'agent', 'results', 'try'];
const VIGNETTE_SHADER = {
  uniforms: { tDiffuse: { value: null }, amount: { value: 0.3 } },
  vertexShader: `
    varying vec2 vUv;
    void main() {
      vUv = uv;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  fragmentShader: `
    uniform sampler2D tDiffuse;
    uniform float amount;
    varying vec2 vUv;
    void main() {
      vec4 color = texture2D(tDiffuse, vUv);
      vec2 centered = (vUv - 0.5) * vec2(1.0, 0.82);
      float vignette = 1.0 - smoothstep(0.18, 0.82, dot(centered, centered));
      color.rgb *= mix(1.0 - amount, 1.0, vignette);
      gl_FragColor = color;
    }
  `,
};

function loadLandMask() {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const context = canvas.getContext('2d', { willReadFrequently: true });
      if (!context) {
        reject(new Error('Could not read the bundled land mask.'));
        return;
      }
      context.drawImage(image, 0, 0);
      resolve(context.getImageData(0, 0, canvas.width, canvas.height));
    };
    image.onerror = () => reject(new Error('Could not load the bundled Natural Earth land mask.'));
    image.src = landMaskUrl;
  });
}

function StaticScene({ activeChapter }) {
  return (
    <div
      className={`overview-static-scene chapter-${CHAPTER_NAMES[activeChapter] || 'hero'}`}
      data-overview-static="webgl-unavailable"
      aria-hidden="true"
    >
      <div className="overview-static-grid" />
      <span className="static-sun" />
      <span className="static-building building-one" />
      <span className="static-building building-two" />
      <span className="static-solar-row" />
      <span className="static-battery" />
      <span className="static-power-line" />
      <span className="static-highlight" />
      <span className="static-scene-caption">Dusk power grid · research visualization</span>
    </div>
  );
}

function labelPosition(label, camera, width, height) {
  const world = label.object.getWorldPosition(new THREE.Vector3());
  const projected = world.project(camera);
  const visible = projected.z > -1 && projected.z < 1
    && Math.abs(projected.x) < 1.08
    && Math.abs(projected.y) < 1.08;
  return {
    visible,
    left: `${((projected.x + 1) / 2) * width}px`,
    top: `${((1 - projected.y) / 2) * height}px`,
  };
}

export default function ThreeScene({ activeChapter = 0 }) {
  const wrapperRef = useRef(null);
  const canvasRef = useRef(null);
  const compositionRef = useRef(null);
  const labelRefs = useRef(new Map());
  const activeChapterRef = useRef(activeChapter);
  const [failed, setFailed] = useState(false);
  const [labels, setLabels] = useState([]);

  useEffect(() => {
    activeChapterRef.current = activeChapter;
    compositionRef.current?.setChapter(activeChapter);
  }, [activeChapter]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrapper = wrapperRef.current;
    if (!canvas || !wrapper) return undefined;

    let cancelled = false;
    let cleanup = () => {};
    loadLandMask().then((mask) => {
      if (cancelled) return;
      let renderer;
      let composer;
      let composition;
      let bloomPass;
      let vignettePass;
      let outputPass;
      let frameId = 0;
      let visible = false;
      let previousFrame = 0;
      let lowQuality = false;
      let overBudgetSince = null;
      const frameSamples = [];
      let resizeObserver;
      let visibilityObserver;

      try {
        renderer = new THREE.WebGLRenderer({
          canvas,
          alpha: true,
          antialias: true,
          powerPreference: 'low-power',
        });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.08;

        const facts = {
          socMinimum: storyFactsById.batterySocMinimum.value,
          socMaximum: storyFactsById.batterySocMaximum.value,
          violations: storyFactsById.adaptiveViolations.value,
          mcpTools: storyFactsById.mcpTools.value,
          noaaStation: storyFactsById.noaaStation.value,
        };
        composition = createOverviewScene(mask, facts);
        compositionRef.current = composition;

        const renderPass = new RenderPass(composition.scene, composition.camera);
        bloomPass = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.9, 0.62, 0.72);
        vignettePass = new ShaderPass(VIGNETTE_SHADER);
        outputPass = new OutputPass();
        composer = new EffectComposer(renderer);
        composer.addPass(renderPass);
        composer.addPass(bloomPass);
        composer.addPass(vignettePass);
        composer.addPass(outputPass);

        setLabels(composition.labels);
        const resize = () => {
          const width = Math.max(1, wrapper.clientWidth);
          const height = Math.max(1, wrapper.clientHeight);
          composition.camera.aspect = width / height;
          composition.camera.fov = width / height < 0.76 ? 58 : width / height < 1.1 ? 48 : 42;
          composition.camera.updateProjectionMatrix();
          renderer.setSize(width, height, false);
          composer.setSize(width, height);
        };
        resizeObserver = new ResizeObserver(resize);
        resizeObserver.observe(wrapper);
        resize();

        const stop = () => {
          if (frameId) window.cancelAnimationFrame(frameId);
          frameId = 0;
          previousFrame = 0;
        };
        const updateLabels = () => {
          composition.labels.forEach((label) => {
            const element = labelRefs.current.get(label.id);
            if (!element) return;
            const inChapter = label.visibleChapters.includes(composition.activeChapter);
            const position = labelPosition(
              label,
              composition.camera,
              wrapper.clientWidth,
              wrapper.clientHeight,
            );
            element.style.display = inChapter && position.visible ? 'block' : 'none';
            if (inChapter && position.visible) {
              element.style.left = position.left;
              element.style.top = position.top;
            }
          });
        };
        const recordFrame = (time, frameTime) => {
          frameSamples.push({ time, frameTime });
          while (frameSamples.length > 1 && frameSamples[0].time < time - 2000) frameSamples.shift();
          const average = frameSamples.reduce((total, sample) => total + sample.frameTime, 0)
            / frameSamples.length;
          if (average > 22) {
            if (overBudgetSince === null) overBudgetSince = time;
            if (!lowQuality && time - overBudgetSince >= 2000) {
              lowQuality = true;
              bloomPass.enabled = false;
              composition.setLowQuality();
              renderer.setPixelRatio(1);
              composer.setPixelRatio(1);
              resize();
            }
          } else {
            overBudgetSince = null;
          }
        };
        const animate = (time) => {
          frameId = 0;
          if (!visible || document.hidden) return;
          const frameTime = previousFrame ? time - previousFrame : 0;
          const delta = Math.min(frameTime / 1000, 0.05);
          recordFrame(time, frameTime);
          previousFrame = time;
          composition.animate(time, delta);
          updateLabels();
          composer.render(delta);
          frameId = window.requestAnimationFrame(animate);
        };
        const start = () => {
          if (visible && !document.hidden && !frameId) frameId = window.requestAnimationFrame(animate);
        };
        visibilityObserver = new IntersectionObserver(([entry]) => {
          visible = entry.isIntersecting;
          if (visible) start();
          else stop();
        }, { threshold: 0.01 });
        visibilityObserver.observe(wrapper);
        const onVisibilityChange = () => (document.hidden ? stop() : start());
        document.addEventListener('visibilitychange', onVisibilityChange);
        const onContextLost = (event) => {
          event.preventDefault();
          visible = false;
          stop();
          cleanup();
          setFailed(true);
          console.warn('Overview WebGL context was lost; showing the static scene.');
        };
        canvas.addEventListener('webglcontextlost', onContextLost, false);
        composition.setChapter(activeChapterRef.current);
        updateLabels();

        cleanup = () => {
          stop();
          resizeObserver?.disconnect();
          visibilityObserver?.disconnect();
          document.removeEventListener('visibilitychange', onVisibilityChange);
          canvas.removeEventListener('webglcontextlost', onContextLost, false);
          composer?.dispose();
          bloomPass?.dispose();
          vignettePass?.dispose();
          outputPass?.dispose();
          disposeScene(composition.scene);
          renderer?.dispose();
          renderer?.forceContextLoss();
          compositionRef.current = null;
          labelRefs.current.clear();
        };
        if (cancelled) cleanup();
      } catch (error) {
        resizeObserver?.disconnect();
        visibilityObserver?.disconnect();
        composer?.dispose();
        bloomPass?.dispose();
        vignettePass?.dispose();
        outputPass?.dispose();
        if (composition) disposeScene(composition.scene);
        renderer?.dispose();
        renderer?.forceContextLoss();
        setFailed(true);
        console.warn('Overview WebGL scene unavailable; showing the static scene.', error);
      }
    }).catch((error) => {
      if (cancelled) return;
      setFailed(true);
      console.warn('Overview land mask unavailable; showing the static scene.', error);
    });

    return () => {
      cancelled = true;
      cleanup();
    };
  }, []);

  return (
    <div ref={wrapperRef} className="overview-three-scene">
      {failed ? (
        <StaticScene activeChapter={activeChapter} />
      ) : (
        <canvas ref={canvasRef} aria-hidden="true" className="overview-three-canvas" />
      )}
      {!failed && (
        <div className="overview-scene-labels" aria-label="Overview scene source and overlay labels">
          {labels.map((label) => (
            <span
              key={label.id}
              ref={(element) => {
                if (element) labelRefs.current.set(label.id, element);
                else labelRefs.current.delete(label.id);
              }}
              className={`overview-3d-label ${label.className}`}
              style={{ display: 'none' }}
            >
              {label.text}
            </span>
          ))}
          <span className="overview-provenance-note">Repository data sources · not live feeds</span>
        </div>
      )}
    </div>
  );
}
