import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';

// Place your licensed, rigged anime character at /public/models/orca.vrm.
// The scene remains usable without the model while the asset is being prepared.
export default function AvatarStage({ mood = 'neutral', speaking = false, listening = false }) {
  const host = useRef(null);
  const [modelState, setModelState] = useState('loading');
  const moodRef = useRef(mood);
  const speakRef = useRef(speaking);
  const listenRef = useRef(listening);
  useEffect(() => { moodRef.current = mood; }, [mood]);
  useEffect(() => { speakRef.current = speaking; }, [speaking]);
  useEffect(() => { listenRef.current = listening; }, [listening]);

  useEffect(() => {
    const root = host.current;
    if (!root) return;
    let disposed = false;
    let frame = 0;
    let vrm = null;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#080b14');
    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
    camera.position.set(0, 1.35, 3.8);
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    root.appendChild(renderer.domElement);

    scene.add(new THREE.HemisphereLight(0xb8c9ff, 0x171322, 1.8));
    const key = new THREE.DirectionalLight(0xffe8f2, 2.5);
    key.position.set(1.5, 3, 4); scene.add(key);
    const rim = new THREE.PointLight(0x8b79ff, 16, 8);
    rim.position.set(-2, 1.4, -1); scene.add(rim);

    // Ambient orb is an intentional graceful fallback, not a substitute for the final character.
    const orb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.55, 4), new THREE.MeshStandardMaterial({ color: 0x8b83ff, emissive: 0x312b8a, emissiveIntensity: 1.6, roughness: 0.28, metalness: 0.2, wireframe: false }));
    orb.position.set(0, 1.25, 0); scene.add(orb);
    const halo = new THREE.Mesh(new THREE.TorusGeometry(0.85, 0.012, 8, 120), new THREE.MeshBasicMaterial({ color: 0x8d9aff, transparent: true, opacity: 0.5 }));
    halo.position.copy(orb.position); halo.rotation.x = Math.PI / 2.7; scene.add(halo);

    const resize = () => {
      const w = Math.max(1, root.clientWidth), h = Math.max(1, root.clientHeight);
      renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize); observer.observe(root); resize();

    const loader = new GLTFLoader();
    loader.register(parser => new VRMLoaderPlugin(parser));
    loader.load('/models/orca.vrm', gltf => {
      if (disposed) return;
      vrm = gltf.userData.vrm;
      if (!vrm) { setModelState('missing'); return; }
      VRMUtils.removeUnnecessaryVertices(gltf.scene);
      VRMUtils.combineSkeletons(gltf.scene);
      vrm.scene.rotation.y = Math.PI;
      vrm.scene.position.y = -1.05;
      scene.add(vrm.scene); scene.remove(orb); scene.remove(halo);
      setModelState('ready');
    }, undefined, () => { if (!disposed) setModelState('missing'); });

    const clock = new THREE.Clock();
    const animate = () => {
      frame = requestAnimationFrame(animate);
      const dt = Math.min(clock.getDelta(), 0.05);
      const t = clock.elapsedTime;
      if (vrm) {
        vrm.update(dt);
        const em = vrm.expressionManager;
        if (em) {
          ['happy','sad','angry','surprised','relaxed'].forEach(name => em.setValue(name, 0));
          const expression = ({ happy: 'happy', playful: 'happy', sad: 'sad', excited: 'happy', curious: 'relaxed', thoughtful: 'relaxed', empathetic: 'relaxed', surprised: 'surprised', calm: 'relaxed' })[moodRef.current];
          if (expression) em.setValue(expression, 0.65);
          if (speakRef.current) em.setValue('aa', 0.22 + Math.abs(Math.sin(t * 11)) * 0.35);
          else em.setValue('aa', 0);
        }
        vrm.scene.position.y = -1.05 + Math.sin(t * 1.4) * 0.018;
        vrm.scene.rotation.y = Math.PI + Math.sin(t * 0.45) * 0.045;
      } else {
        orb.rotation.y += dt * 0.35; orb.rotation.x = Math.sin(t * 0.35) * 0.12;
        const pulse = listenRef.current ? 1.12 : speakRef.current ? 1.08 : 1 + Math.sin(t * 1.6) * 0.025;
        orb.scale.setScalar(pulse);
        halo.rotation.z += dt * (listenRef.current ? 0.8 : 0.18);
      }
      renderer.render(scene, camera);
    };
    animate();
    return () => {
      disposed = true; cancelAnimationFrame(frame); observer.disconnect();
      if (vrm) VRMUtils.deepDispose(vrm.scene);
      renderer.dispose(); root.removeChild(renderer.domElement);
    };
  }, []);

  return <div className="avatar-stage" ref={host}>
    <div className="stage-vignette" />
    {modelState !== 'ready' && <div className="model-hint"><span className="hint-dot" />{modelState === 'loading' ? 'Preparing ORCA’s 3D space…' : '3D character asset needed · add public/models/orca.vrm'}</div>}
    <div className="stage-caption"><span className="live-dot" /> ORCA <span className="caption-divider">/</span> {listening ? 'LISTENING' : speaking ? 'SPEAKING' : mood.toUpperCase()}</div>
  </div>;
}