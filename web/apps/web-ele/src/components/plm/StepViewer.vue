<script lang="ts" setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';

import { ElAlert, ElButton } from 'element-plus';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

defineOptions({ name: 'PlmStepViewer' });

const props = defineProps<{
  /** STEP/STP 文件二进制 */
  buffer: ArrayBuffer | null;
  height?: string;
}>();

const hostRef = ref<HTMLDivElement | null>(null);
const loading = ref(false);
const error = ref('');
const info = ref('');

let renderer: THREE.WebGLRenderer | null = null;
let scene: THREE.Scene | null = null;
let camera: THREE.PerspectiveCamera | null = null;
let controls: OrbitControls | null = null;
let animId = 0;
let resizeObs: ResizeObserver | null = null;

type OcctMesh = {
  attributes?: {
    position?: { array?: number[] };
    normal?: { array?: number[] };
  };
  index?: { array?: number[] };
  color?: number[];
};

type OcctResult = {
  success?: boolean;
  meshes?: OcctMesh[];
};

declare global {
  interface Window {
    occtimportjs?: (opts?: {
      locateFile?: (path: string) => string;
    }) => Promise<{
      ReadStepFile: (content: Uint8Array, params: unknown) => OcctResult;
    }>;
  }
}

let occtPromise: Promise<{
  ReadStepFile: (content: Uint8Array, params: unknown) => OcctResult;
}> | null = null;

function loadScript(src: string) {
  return new Promise<void>((resolve, reject) => {
    const existed = document.querySelector(`script[src="${src}"]`);
    if (existed) {
      resolve();
      return;
    }
    const s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error(`加载失败: ${src}`));
    document.head.appendChild(s);
  });
}

async function getOcct() {
  if (!occtPromise) {
    occtPromise = (async () => {
      await loadScript('/occt/occt-import-js.js');
      if (!window.occtimportjs) {
        throw new Error('occt-import-js 未就绪');
      }
      return window.occtimportjs({
        locateFile: (path) => `/occt/${path}`,
      });
    })();
  }
  return occtPromise;
}

function disposeSceneObjects() {
  if (!scene) return;
  const keep = new Set(['__lights__']);
  const toRemove: THREE.Object3D[] = [];
  scene.traverse((obj) => {
    if ((obj as any).__plmStepMesh) toRemove.push(obj);
  });
  for (const obj of toRemove) {
    scene.remove(obj);
    const mesh = obj as THREE.Mesh;
    mesh.geometry?.dispose();
    const mat = mesh.material;
    if (Array.isArray(mat)) mat.forEach((m) => m.dispose());
    else mat?.dispose();
  }
  void keep;
}

function initThree() {
  const host = hostRef.value;
  if (!host || renderer) return;
  const w = host.clientWidth || 640;
  const h = host.clientHeight || 420;
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xf3f5f7);
  camera = new THREE.PerspectiveCamera(45, w / h, 0.01, 1e6);
  camera.position.set(120, 90, 120);
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w, h);
  host.appendChild(renderer.domElement);

  const ambient = new THREE.AmbientLight(0xffffff, 0.75);
  const dir = new THREE.DirectionalLight(0xffffff, 0.85);
  dir.position.set(80, 120, 60);
  scene.add(ambient, dir);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  const tick = () => {
    animId = requestAnimationFrame(tick);
    controls?.update();
    if (renderer && scene && camera) renderer.render(scene, camera);
  };
  tick();

  resizeObs = new ResizeObserver(() => {
    if (!host || !renderer || !camera) return;
    const nw = host.clientWidth || w;
    const nh = host.clientHeight || h;
    camera.aspect = nw / Math.max(nh, 1);
    camera.updateProjectionMatrix();
    renderer.setSize(nw, nh);
  });
  resizeObs.observe(host);
}

function fitCameraToObject(root: THREE.Object3D) {
  if (!camera || !controls) return;
  const box = new THREE.Box3().setFromObject(root);
  if (box.isEmpty()) return;
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z) || 1;
  const dist = maxDim * 1.8;
  camera.near = Math.max(dist / 1000, 0.01);
  camera.far = dist * 100;
  camera.position.set(center.x + dist, center.y + dist * 0.7, center.z + dist);
  camera.lookAt(center);
  controls.target.copy(center);
  controls.update();
  camera.updateProjectionMatrix();
}

async function renderStep(buffer: ArrayBuffer) {
  error.value = '';
  info.value = '';
  loading.value = true;
  try {
    initThree();
    disposeSceneObjects();
    const occt = await getOcct();
    const result = occt.ReadStepFile(new Uint8Array(buffer), null);
    if (!result?.success || !result.meshes?.length) {
      throw new Error('STEP 解析失败或模型为空');
    }
    const group = new THREE.Group();
    (group as any).__plmStepMesh = true;
    let tri = 0;
    for (const m of result.meshes) {
      const pos = m.attributes?.position?.array;
      if (!pos?.length) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      const norm = m.attributes?.normal?.array;
      if (norm?.length) {
        geo.setAttribute('normal', new THREE.Float32BufferAttribute(norm, 3));
      } else {
        geo.computeVertexNormals();
      }
      const idx = m.index?.array;
      if (idx?.length) {
        geo.setIndex(idx);
        tri += idx.length / 3;
      } else {
        tri += pos.length / 9;
      }
      const color = m.color?.length === 3 ? new THREE.Color(m.color[0], m.color[1], m.color[2]) : new THREE.Color(0x4c8bf5);
      const material = new THREE.MeshStandardMaterial({
        color,
        metalness: 0.15,
        roughness: 0.55,
        side: THREE.DoubleSide,
      });
      const mesh = new THREE.Mesh(geo, material);
      (mesh as any).__plmStepMesh = true;
      group.add(mesh);
    }
    scene?.add(group);
    fitCameraToObject(group);
    info.value = `网格 ${result.meshes.length} · 约 ${Math.round(tri).toLocaleString()} 三角面`;
  } catch (e: any) {
    error.value = e?.message || String(e) || 'STEP 预览失败';
  } finally {
    loading.value = false;
  }
}

function resetView() {
  if (!scene) return;
  const group = scene.children.find((c) => (c as any).__plmStepMesh);
  if (group) fitCameraToObject(group);
}

watch(
  () => props.buffer,
  (buf) => {
    if (buf) void renderStep(buf);
  },
);

onMounted(() => {
  if (props.buffer) void renderStep(props.buffer);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(animId);
  resizeObs?.disconnect();
  controls?.dispose();
  disposeSceneObjects();
  renderer?.dispose();
  if (renderer?.domElement?.parentNode) {
    renderer.domElement.parentNode.removeChild(renderer.domElement);
  }
  renderer = null;
  scene = null;
  camera = null;
  controls = null;
});
</script>

<template>
  <div class="step-wrap">
    <div v-if="loading" class="overlay">正在解析 STEP…</div>
    <ElAlert v-if="error" type="error" :title="error" show-icon :closable="false" class="mb" />
    <div class="toolbar">
      <span class="muted">{{ info }}</span>
      <ElButton size="small" @click="resetView">复位视角</ElButton>
    </div>
    <div
      ref="hostRef"
      class="canvas-host"
      :style="{ height: height || '420px' }"
    />
  </div>
</template>

<style scoped>
.step-wrap {
  position: relative;
}
.canvas-host {
  width: 100%;
  border: 1px solid var(--el-border-color);
  border-radius: 6px;
  overflow: hidden;
  background: #f3f5f7;
}
.overlay {
  position: absolute;
  z-index: 2;
  inset: 36px 0 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.7);
  font-size: 14px;
}
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  min-height: 28px;
}
.muted {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.mb {
  margin-bottom: 8px;
}
</style>
