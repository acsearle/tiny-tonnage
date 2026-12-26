// The beam of a lighthouse in the haze: light scattered towards the eye along the way through the cone of a far-reaching lamp.
// Each lamp is drawn once as its volume (render/volume.js), adding light up to what stands behind.
import * as THREE from 'three';
import { smooth } from '../util.js';
import { volumeGeometry, VOLUME_GLSL } from '../render/volume.js';
import { overlayUniforms, OVERLAY_GLSL } from '../render/pipeline.js';

const FAR = 150, MOST = 32;           // metres of range from which on a lamp has a beam

export class Beams {
  constructor(game) {
    this.game = game;
    const { position, index } = volumeGeometry(), g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(position, 3));
    g.setIndex(index);
    for (const name of ['aAt', 'aWay', 'aColor']) g.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(4 * MOST), 4).setUsage(THREE.DynamicDrawUsage));
    const mesh = this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader: FRAGMENT, uniforms: overlayUniforms,
      side: THREE.BackSide, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    mesh.frustumCulled = false;
    mesh.renderOrder = 5;
    game.pipeline.overlay.add(mesh);
  }

  update() {
    const { pipeline, sky } = this.game, { aAt, aWay, aColor } = this.mesh.geometry.attributes, dusk = smooth(0.15, 0.8, sky.night);
    let n = 0;
    if (dusk > 0) for (const lamp of pipeline.lamps) {
      if (lamp.range < FAR || !(lamp.on > 0) || n === MOST) continue;
      const { position: p, direction: d, color } = lamp, k = dusk * lamp.on / Math.max(...color);
      aAt.setXYZW(n, p.x, p.y, p.z, lamp.range);
      aWay.setXYZW(n, d.x, d.y, d.z, lamp.angle);
      aColor.setXYZW(n++, color[0] * k, color[1] * k, color[2] * k, 0);
    }
    this.mesh.visible = n > 0;
    this.mesh.geometry.instanceCount = n;
    if (n) for (const a of [aAt, aWay, aColor]) a.needsUpdate = true;
  }
}

const VERTEX = /* glsl */`
  attribute vec4 aAt, aWay, aColor;    // place, range; direction, half-angle; colour
  flat varying vec4 vAt, vWay;
  flat varying vec3 vColor;
  varying vec3 vWorld;
  ${VOLUME_GLSL}
  void main() {
    vAt = aAt; vWay = aWay; vColor = aColor.rgb;
    vec3 z = aWay.xyz, x = normalize(cross(vec3(0, 1, 0), z)), p = volumePoint(position, aWay.w, aAt.w);
    vWorld = aAt.xyz + mat3(x, cross(z, x), z) * p;
    gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
    gl_Position.z = 0.0;               // no depth test: never clip
  }`;
const FRAGMENT = /* glsl */`
  ${OVERLAY_GLSL}
  flat varying vec4 vAt, vWay;
  flat varying vec3 vColor;
  varying vec3 vWorld;
  void main() {
    // the part of the ray that is inside the cone: from solving dot(q, way)^2 = cos^2 dot(q, q) for q = o + t d
    vec3 eye = cameraPosition;
    vec3 d = normalize(vWorld - eye), o = eye - vAt.xyz;
    float c2 = cos(vWay.w) * cos(vWay.w), dw = dot(d, vWay.xyz), ow = dot(o, vWay.xyz);
    float a = dw * dw - c2, b = dw * ow - c2 * dot(d, o), c = ow * ow - c2 * dot(o, o), root = b * b - a * c;
    if (root <= 0.0) discard;
    root = sqrt(root);
    float t0 = (-b - root) / a, t1 = (-b + root) / a, near = min(t0, t1), far = max(t0, t1), end = distance(vWorld, eye);
    if (a > 0.0) { if (ow + near * dw > 0.0) far = near, near = 0.0; else near = far, far = end; }      // looking along the beam: one side of the cone is open
    near = max(near, 0.0); far = min(min(far, end), distance(behind(), eye));
    if (far <= near) discard;
    float sum = 0.0;
    for (int i = 0; i < 12; i++) {
      vec3 q = o + d * mix(near, far, (float(i) + 0.5) / 12.0);
      float along = max(dot(q, vWay.xyz), 0.0), off = length(q - along * vWay.xyz) / max(along * tan(vWay.w), 1e-3), fade = max(0.0, 1.0 - along / vAt.w);
      sum += exp(-3.5 * off * off) * (1.0 - off * off) * fade / (along + 16.0);
    }
    // brighter when the lamp points at the eye, as haze does
    float phase = 0.75 + 1.6 * pow(max(0.0, -dw), 6.0);
    gl_FragColor = vec4(vColor * (6.0 * phase * sum * (far - near) / 12.0), 1.0);
  }`;
