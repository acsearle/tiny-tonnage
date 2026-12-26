// How a frame is made.
//
//  1. g-buffer: the scene with its stock materials, lit by sun and sky, plus albedo / roughness / normal / metalness.
//  2. ambient occlusion from depth and normals, at half size.
//  3. `lit` = colour x occlusion x shadows of drifting clouds x a fine outline at steps in depth, then every lamp in view adds its light as a volume reading the g-buffer (night only).
//  4. overlay: transparent things (smoke, sparks, glows), drawn into `lit`.  They fade against depth themselves: OVERLAY_GLSL.
//  5. bloom, tone mapping, grading, and tilt shift if it is on.
//
// Every opaque material must write the g-buffer: call withGBuffer(material) on it, or gbufferOutputs(shader) from its own
// onBeforeCompile.  Transparent things go into `pipeline.overlay`, not the scene.
import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { volumeGeometry, VOLUME_GLSL } from './volume.js';
import { noiseUniform } from './noise.js';
import { shared } from '../kit.js';

/** Append the g-buffer outputs to the shader of a stock material. */
export function gbufferOutputs(shader, lit = true) {
  shader.fragmentShader = `
    layout(location = 1) out highp vec4 gAlbedo;
    layout(location = 2) out highp vec4 gNormal;
    ${shader.fragmentShader}`.replace(/\}\s*$/, lit ? `
      gAlbedo = vec4(sqrt(diffuseColor.rgb), roughnessFactor);
      // 128/255 is zero, so that level ground stays exactly level: headlights graze it
      gNormal = vec4((128.0 + 127.0 * inverseTransformDirection(normal, viewMatrix)) / 255.0, metalnessFactor);
    }` : `
      gAlbedo = gNormal = vec4(0.0);          // lamps and occlusion leave it alone
    }`);
}

export function withGBuffer(material) {
  const own = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    own.call(material, shader, renderer);
    gbufferOutputs(shader, !!material.isMeshStandardMaterial);
  };
  const key = material.customProgramCacheKey();
  material.customProgramCacheKey = () => key + 'gbuffer';
  return material;
}

const TRIANGLE = 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }';
const nearest = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter };
const pass = (fragmentShader, uniforms, extra = {}) => new FullScreenQuad(new THREE.ShaderMaterial({
  vertexShader: TRIANGLE, fragmentShader, uniforms: Object.fromEntries(Object.entries(uniforms).map(([k, v]) => [k, v?.value !== undefined ? v : { value: v }])),
  depthTest: false, depthWrite: false, toneMapped: false, ...extra }));

/** Uniforms for overlay materials: `uniforms: { ...overlayUniforms, ... }`. */
export const overlayUniforms = {
  tDepth: { value: null }, toWorld: { value: new THREE.Matrix4() }, viewSize: { value: new THREE.Vector2() },
  sunColor: { value: new THREE.Color(1, 1, 1) }, sunDirection: { value: new THREE.Vector3(0, 1, 0) }, skyColor: { value: new THREE.Color(0.5, 0.6, 0.7) },
};
export const OVERLAY_GLSL = /* glsl */`
  uniform highp sampler2D tDepth;
  uniform mat4 toWorld;
  uniform vec2 viewSize;
  uniform vec3 sunColor, sunDirection, skyColor;
  /** World position of the opaque surface behind this pixel. */
  vec3 behind() {
    vec4 p = toWorld * vec4(vec3(gl_FragCoord.xy / viewSize, texelFetch(tDepth, ivec2(gl_FragCoord.xy), 0).r) * 2.0 - 1.0, 1.0);
    return p.xyz / p.w;
  }
  /** 0 where this fragment (at p) is hidden, rising to 1 when it is \`soft\` metres in front of what is behind it. */
  float visibility(vec3 p, float soft) {
    return clamp((distance(behind(), cameraPosition) - distance(p, cameraPosition)) / soft, 0.0, 1.0);
  }`;

const POSITION = /* glsl */`
  uniform highp sampler2D tDepth, tNormal;
  uniform mat4 toWorld;
  vec3 worldAt(ivec2 pixel) {
    vec3 ndc = vec3((vec2(pixel) + 0.5) / vec2(textureSize(tDepth, 0)), texelFetch(tDepth, pixel, 0).r) * 2.0 - 1.0;
    vec4 p = toWorld * vec4(ndc, 1.0);
    return p.xyz / p.w;
  }`;

const AO = /* glsl */`
  ${POSITION}
  uniform float radius, metresPerPixel;       // metres; full-size pixels
  void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy) * 2, size = textureSize(tDepth, 0);
    vec4 g = texelFetch(tNormal, pixel, 0);
    if (dot(g.xyz, g.xyz) == 0.0 || texelFetch(tDepth, pixel, 0).r >= 1.0) { gl_FragColor = vec4(1.0); return; }
    vec3 p = worldAt(pixel), n = normalize(g.xyz * 255.0 - 128.0);
    ivec2 tile = ivec2(gl_FragCoord.xy) % 5;                        // the blur is as large as this pattern: nothing of it is left on a flat wall
    float turn = 6.2832 / 25.0 * float((tile.x * 7 + tile.y * 35) % 25);
    float reach = clamp(radius / metresPerPixel, 4.0, 90.0), sum = 0.0;
    const int N = 14;
    for (int i = 0; i < N; i++) {
      float t = (float(i) + 0.5) / float(N), a = turn + t * 6.2832 * 5.0;
      ivec2 q = pixel + ivec2(vec2(cos(a), sin(a)) * reach * t);
      if (any(lessThan(q, ivec2(0))) || any(greaterThanEqual(q, size))) continue;
      vec3 v = worldAt(q) - p;
      float d2 = dot(v, v), r2 = radius * radius * 1.6;
      sum += max(0.0, dot(v, n) - 0.012 * radius) / (d2 + 0.02 * radius * radius) * max(0.0, 1.0 - d2 / r2);
    }
    gl_FragColor = vec4(clamp(1.0 - sum * radius * 1.5 / float(N), 0.0, 1.0));
  }`;

const AO_BLUR = /* glsl */`
  ${POSITION}
  uniform highp sampler2D tAO;
  uniform float radius;
  void main() {
    ivec2 at = ivec2(gl_FragCoord.xy), size = textureSize(tAO, 0);
    vec3 p = worldAt(at * 2), n = texelFetch(tNormal, at * 2, 0).xyz;
    float sum = 0.0, weight = 0.0;
    for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
      ivec2 q = clamp(at + ivec2(x, y), ivec2(0), size - 1);
      vec3 v = worldAt(q * 2) - p;
      float w = exp(-dot(v, v) / (radius * radius)) * step(0.9, dot(normalize(n * 255.0 - 128.0), normalize(texelFetch(tNormal, q * 2, 0).xyz * 255.0 - 128.0))) + 1e-4;
      sum += w * texelFetch(tAO, q, 0).r; weight += w;
    }
    gl_FragColor = vec4(sum / weight);
  }`;

const COMPOSE = /* glsl */`
  uniform highp sampler2D tColor, tAO;
  uniform sampler2D tNoise;
  ${POSITION}
  uniform float strength, clouds, time, outline, metresPerPixel;
  uniform int lineWidth;
  uniform vec3 sunDirection;
  uniform vec2 nearFar;
  uniform bool perspective;
  /** 0 to 1: how clearly something stands in front of the surface at this pixel, right beside it.  Depth is linear in the
   *  window on any plane, so second differences see only steps.  The line lies outside the thing: thin bars keep their colour. */
  float edge(ivec2 pixel) {
    ivec2 last = textureSize(tDepth, 0) - 1;
    float d = texelFetch(tDepth, pixel, 0).r, sum = 0.0, n = nearFar.x, f = nearFar.y;
    float z = n * f / (f - d * (f - n)), metres = perspective ? z * z * (f - n) / (n * f) : f - n;
    for (int i = 0; i < 4; i++) {
      ivec2 o = lineWidth * ivec2(i == 1 ? 0 : 1, i == 0 ? 0 : i == 3 ? -1 : 1);
      float a = texelFetch(tDepth, clamp(pixel + o, ivec2(0), last), 0).r, b = texelFetch(tDepth, clamp(pixel - o, ivec2(0), last), 0).r;
      float s = (2.0 * d - a - b) * metres;
      sum += (i < 2 ? 1.0 : 0.6) * smoothstep(0.35 + 3.0 * metresPerPixel, 1.2 + 9.0 * metresPerPixel, s);
    }
    return min(1.0, sum / 1.6);
  }
  void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    vec4 c = texelFetch(tColor, pixel, 0);
    float ao = texture2D(tAO, (vec2(pixel) + 0.5) / vec2(textureSize(tColor, 0))).r;
    vec4 g = texelFetch(tNormal, pixel, 0);
    if (dot(g.xyz, g.xyz) == 0.0) ao = 1.0;
    vec3 shade = mix(vec3(0.10, 0.13, 0.20), vec3(1.0), ao);                 // cool, not black
    c.rgb *= mix(vec3(1.0), shade, strength);
    if (clouds > 0.0 && dot(g.xyz, g.xyz) > 0.0) {
      vec3 p = worldAt(pixel);
      vec2 q = p.xz - sunDirection.xz * p.y / sunDirection.y + time * vec2(1.3, 0.5);
      float n = 0.75 * texture2D(tNoise, q / 620.0).r + 0.25 * texture2D(tNoise, q / 250.0 + 0.0006 * time).r;
      c.rgb *= mix(vec3(1.0), vec3(0.60, 0.68, 0.80), clouds * smoothstep(0.52, 0.72, n));
    }
    if (outline > 0.0) c.rgb *= mix(vec3(1.0), vec3(0.16, 0.19, 0.28), outline * edge(pixel));       // ink, not black
    gl_FragColor = vec4(c.rgb, 1.0);
  }`;

const LAMP_VERTEX = /* glsl */`
  in vec4 lampPosition;      // xyz, range
  in vec4 lampDirection;     // xyz, half-angle of the cone
  in vec4 lampColor;         // candela, -
  in vec2 lampCone;          // cosines: outer, inner
  flat out vec4 vPosition;
  flat out vec3 vDirection, vColor;
  flat out vec2 vCone;
  ${VOLUME_GLSL}
  void main() {
    vPosition = lampPosition; vDirection = lampDirection.xyz; vColor = lampColor.rgb; vCone = lampCone;
    vec3 z = lampDirection.xyz, x = normalize(abs(z.y) < 0.9 ? cross(vec3(0, 1, 0), z) : cross(vec3(1, 0, 0), z));
    vec3 p = volumePoint(position, lampDirection.w, lampPosition.w);
    gl_Position = projectionMatrix * viewMatrix * vec4(lampPosition.xyz + mat3(x, cross(z, x), z) * p, 1.0);
    gl_Position.z = 0.0;     // no depth test: never clip
  }`;

const LAMP_FRAGMENT = /* glsl */`
  layout(location = 0) out highp vec4 pc_fragColor;
  #define PI 3.14159265359
  uniform highp sampler2D tAlbedo;
  ${POSITION}
  uniform float strength;
  flat in vec4 vPosition;
  flat in vec3 vDirection, vColor;
  flat in vec2 vCone;

  void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    vec3 at = worldAt(pixel), toLamp = vPosition.xyz - at;
    float d2 = dot(toLamp, toLamp), range2 = vPosition.w * vPosition.w;
    if (d2 >= range2) discard;
    vec3 l = toLamp * inversesqrt(d2);
    float cone = smoothstep(vCone.x, vCone.y, -dot(l, vDirection));
    cone *= cone;                              // or the pool of a headlight has a rim
    if (cone <= 0.0) discard;
    vec4 g2 = texelFetch(tNormal, pixel, 0);
    if (dot(g2.xyz, g2.xyz) == 0.0) discard;
    vec3 n = normalize(g2.xyz * 255.0 - 128.0), toEye = normalize(cameraPosition - at);
    float nl = dot(n, l);
    if (nl <= 0.0) discard;

    // inverse square, faded to nothing at the range, as in three.js; the near field is softened, there are no lenses to burn in
    float fade = max(1.0 - (d2 * d2) / (range2 * range2), 0.0);
    vec3 light = vColor * (strength * cone * nl * fade * fade / (d2 + 2.0 + 0.012 * range2));
    light /= 1.0 + 0.3 * max(light.r, max(light.g, light.b));              // bright, but no white sheet right before the bumper

    // the same surface as MeshStandardMaterial: Lambert + GGX
    vec4 g1 = texelFetch(tAlbedo, pixel, 0);
    vec3 albedo = g1.rgb * g1.rgb;
    vec3 f0 = mix(vec3(0.04), albedo, g2.a);
    float roughness = max(g1.a, 0.2), alpha = roughness * roughness, a2 = alpha * alpha;
    vec3 h = normalize(l + toEye);
    float nv = max(dot(n, toEye), 0.0), nh = max(dot(n, h), 0.0), vh = max(dot(toEye, h), 0.0);
    float q = nh * nh * (a2 - 1.0) + 1.0;
    float distribution = a2 / (PI * q * q);
    float visibility = 0.5 / max(nl * sqrt(a2 + (1.0 - a2) * nv * nv) + nv * sqrt(a2 + (1.0 - a2) * nl * nl), 1e-6);
    vec3 fresnel = f0 + (1.0 - f0) * exp2((-5.55473 * vh - 6.98316) * vh);
    pc_fragColor = vec4(light * (albedo * (1.0 - g2.a) / PI + fresnel * (distribution * visibility)), 1.0);
  }`;

const DOWN = /* glsl */`
  uniform sampler2D tMap; uniform float threshold;
  void main() {
    vec2 px = 1.0 / vec2(textureSize(tMap, 0)), uv = gl_FragCoord.xy * 2.0 * px;
    vec3 c = 0.25 * (texture2D(tMap, uv + px * vec2(-1, -1)).rgb + texture2D(tMap, uv + px * vec2(1, -1)).rgb + texture2D(tMap, uv + px * vec2(-1, 1)).rgb + texture2D(tMap, uv + px).rgb);
    float k = max(c.r, max(c.g, c.b));
    gl_FragColor = vec4(min(c, vec3(12.0)) * (threshold > 0.0 ? max(0.0, k - threshold) / max(k, 1e-3) : 1.0), 1.0);
  }`;
const UP = /* glsl */`
  uniform sampler2D tMap; uniform vec2 target; uniform float gain;
  void main() {
    vec2 px = 1.0 / vec2(textureSize(tMap, 0)), uv = gl_FragCoord.xy / target;
    vec3 c = vec3(0.0);
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) c += texture2D(tMap, uv + px * vec2(x, y)).rgb * float((2 - abs(x)) * (2 - abs(y)));
    gl_FragColor = vec4(gain * c / 16.0, 1.0);
  }`;

const FINAL = /* glsl */`
  uniform sampler2D tLit, tBloom;
  uniform vec2 target;
  uniform float bloom, saturation, vignette, exposure;
  vec3 neutral(vec3 c) {                      // Khronos PBR Neutral: leaves paint colours alone, rolls off highlights
    float x = min(c.r, min(c.g, c.b)), d = 0.24;
    c -= x < 0.08 ? x - 6.25 * x * x : 0.04;
    float peak = max(c.r, max(c.g, c.b));
    if (peak < 0.76) return c;
    float p = 1.0 - d * d / (peak + d - 0.76);
    return mix(c * p / peak, vec3(p), 1.0 - 1.0 / (0.15 * (peak - p) + 1.0));
  }
  void main() {
    vec2 uv = gl_FragCoord.xy / target;
    gl_FragColor = vec4(exposure * (texture2D(tLit, uv).rgb + bloom * texture2D(tBloom, uv).rgb), 1.0);
    vec2 d = uv - 0.5;
    gl_FragColor.rgb *= 1.0 - vignette * smoothstep(0.25, 0.95, dot(d, d) * 2.0);
    gl_FragColor.rgb = neutral(gl_FragColor.rgb);
    float grey = dot(gl_FragColor.rgb, vec3(0.2126, 0.7152, 0.0722));
    gl_FragColor.rgb = max(vec3(0.0), mix(vec3(grey), gl_FragColor.rgb, saturation));
    gl_FragColor = sRGBTransferOETF(gl_FragColor);
    gl_FragColor.rgb += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
  }`;

const TILT = /* glsl */`
  uniform sampler2D tMap; uniform vec2 target, axis; uniform float amount, focus;
  void main() {
    vec2 uv = gl_FragCoord.xy / target;
    float blur = amount * smoothstep(0.10, 0.5, abs(uv.y - focus)) * target.y * 0.014;
    vec3 c = vec3(0.0); float w = 0.0;
    for (int i = -8; i <= 8; i++) {
      float t = float(i) / 8.0, k = exp(-3.0 * t * t);
      c += k * texture2D(tMap, uv + axis * t * blur / target).rgb; w += k;
    }
    gl_FragColor = vec4(c / w, 1.0);
  }`;

const FIELDS = { lampPosition: 4, lampDirection: 4, lampColor: 4, lampCone: 2 };
const MAX_LAMPS = 4096, BLOOMS = 5;

export class Pipeline {
  constructor(renderer) {
    this.renderer = renderer;
    this.lamps = new Set();             // Lamp (model.js)
    this.overlay = new THREE.Scene();
    this.settings = { ao: 1, aoRadius: 2.6, bloom: 0.10, bloomThreshold: 1.1, tilt: 0, tiltFocus: 0.5, saturation: 1.12, vignette: 0.10,
      exposure: 1, lamps: 0, samples: 4, clouds: 0, outline: 0.5 };          // lamps: brightness of all lamps, 0 = day; clouds: how dark their shadows are; outline: how dark
    this.drawn = 0;

    const gb = this.gbuffer = new THREE.WebGLRenderTarget(1, 1, { count: 3, samples: 4, ...nearest,
      type: THREE.UnsignedByteType, depthTexture: new THREE.DepthTexture(1, 1, THREE.FloatType) });
    gb.textures[0].type = THREE.HalfFloatType;
    const [color, albedo, normal] = gb.textures, depth = gb.depthTexture;
    const half = { type: THREE.HalfFloatType, depthBuffer: false };
    this.lit = new THREE.WebGLRenderTarget(1, 1, half);
    this.ao = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { format: THREE.RedFormat, depthBuffer: false }));
    this.blooms = Array.from({ length: BLOOMS }, () => new THREE.WebGLRenderTarget(1, 1, half));
    this.ldr = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false }));

    this.toWorld = overlayUniforms.toWorld;
    overlayUniforms.tDepth.value = depth;
    const at = { tDepth: depth, tNormal: normal, toWorld: this.toWorld };
    this.aoPass = pass(AO, { ...at, radius: 1, metresPerPixel: 1 });
    this.aoBlur = pass(AO_BLUR, { ...at, tAO: this.ao[0].texture, radius: 1 });
    this.compose = pass(COMPOSE, { tColor: color, tAO: this.ao[1].texture, tNormal: normal, toWorld: this.toWorld, tDepth: depth, tNoise: noiseUniform, strength: 1,
      clouds: 0, outline: 0, lineWidth: 1, metresPerPixel: 1, nearFar: new THREE.Vector2(), perspective: true, time: shared.time, sunDirection: overlayUniforms.sunDirection });
    this.down = pass(DOWN, { tMap: null, threshold: 1 });
    this.up = pass(UP, { tMap: null, target: new THREE.Vector2(), gain: 1 },
      { transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor });
    this.final = pass(FINAL, { tLit: this.lit.texture, tBloom: this.blooms[0].texture, target: new THREE.Vector2(), bloom: 0, saturation: 1, vignette: 0, exposure: 1 });
    this.tilt = pass(TILT, { tMap: null, target: new THREE.Vector2(), axis: new THREE.Vector2(), amount: 0, focus: 0.5 });

    const { position, index } = volumeGeometry();
    const g = this.geometry = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(position, 3));
    g.setIndex(index);
    for (const [name, size] of Object.entries(FIELDS)) {
      g.setAttribute(name, new THREE.InstancedBufferAttribute(new Float32Array(size * MAX_LAMPS), size).setUsage(THREE.DynamicDrawUsage));
    }
    const volumes = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: LAMP_VERTEX, fragmentShader: LAMP_FRAGMENT,
      uniforms: { tAlbedo: { value: albedo }, ...Object.fromEntries(Object.entries(at).map(([k, v]) => [k, v?.value !== undefined ? v : { value: v }])), strength: { value: 1 } },
      side: THREE.BackSide,             // one layer, and right also when the camera is inside
      depthTest: false, depthWrite: false, transparent: true, toneMapped: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    volumes.frustumCulled = false;
    this.volumes = volumes;
    this.lampScene = new THREE.Scene().add(volumes);
  }

  /** Copy the lamps that can reach the picture to the instance buffers. */
  #collect(camera) {
    const { lampPosition, lampDirection, lampColor, lampCone } = this.geometry.attributes;
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    let n = 0;
    for (const lamp of this.lamps) {
      if (n === MAX_LAMPS) break;
      sphere.center.copy(lamp.center);
      sphere.radius = lamp.radius;
      if (!(lamp.on > 0) || !frustum.intersectsSphere(sphere)) continue;
      const p = lamp.position, d = lamp.direction, c = lamp.color, k = lamp.on;
      lampPosition.setXYZW(n, p.x, p.y, p.z, lamp.range);
      lampDirection.setXYZW(n, d.x, d.y, d.z, lamp.angle);
      lampColor.setXYZW(n, c[0] * k, c[1] * k, c[2] * k, 1);
      lampCone.setXY(n, lamp.cosOuter, lamp.cosInner);
      n++;
    }
    for (const name of Object.keys(FIELDS)) {
      const a = this.geometry.attributes[name];
      a.clearUpdateRanges();
      a.addUpdateRange(0, n * a.itemSize);
      a.needsUpdate = n > 0;
    }
    this.geometry.instanceCount = this.drawn = n;
  }

  #resize(w, h) {
    if (this.gbuffer.samples !== this.settings.samples) { this.gbuffer.samples = this.settings.samples; this.gbuffer.dispose(); }
    this.gbuffer.setSize(w, h);         // no-ops unless the size changed
    this.lit.setSize(w, h);
    for (const t of this.ao) t.setSize(w >> 1, h >> 1);
    this.blooms.forEach((t, i) => t.setSize(Math.max(1, w >> (i + 1)), Math.max(1, h >> (i + 1))));
    if (this.settings.tilt) for (const t of this.ldr) t.setSize(w, h);
    overlayUniforms.viewSize.value.set(w, h);
  }

  /** `mpp`: metres per CSS pixel at the target.  `out`: render target for screenshots, default the canvas. */
  render(scene, camera, mpp, out = null) {
    const { renderer: r, settings: s, gbuffer, lit } = this;
    const { width: w, height: h } = out ?? r.getDrawingBufferSize(size);
    this.#resize(w, h);
    const clear = r.autoClear;
    r.autoClear = true;
    r.setRenderTarget(gbuffer);
    r.render(scene, camera);
    this.toWorld.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);
    r.shadowMap.needsUpdate = false;

    const pixel = mpp * (r.domElement.clientHeight || h) / h;
    if (s.ao) {
      const u = this.aoPass.material.uniforms, radius = Math.max(s.aoRadius, 16 * pixel);
      u.radius.value = this.aoBlur.material.uniforms.radius.value = radius;
      u.metresPerPixel.value = pixel;
      r.setRenderTarget(this.ao[0]); this.aoPass.render(r);
      r.setRenderTarget(this.ao[1]); this.aoBlur.render(r);
    }
    const m = this.compose.material.uniforms;
    m.strength.value = s.ao; m.clouds.value = s.clouds; m.outline.value = s.outline;
    m.metresPerPixel.value = pixel; m.lineWidth.value = Math.max(1, Math.round(mpp / pixel));         // one CSS pixel wide
    m.nearFar.value.set(camera.near, camera.far); m.perspective.value = !!camera.isPerspectiveCamera;
    r.setRenderTarget(lit);
    this.compose.render(r);
    r.autoClear = false;
    this.drawn = 0;
    if (s.lamps > 0) {
      this.#collect(camera);
      this.volumes.material.uniforms.strength.value = s.lamps;
      if (this.drawn) r.render(this.lampScene, camera);
    }
    if (this.overlay.children.length) r.render(this.overlay, camera);

    if (s.bloom) {
      let from = lit;
      this.blooms.forEach((to, i) => {
        this.down.material.uniforms.tMap.value = from.texture;
        this.down.material.uniforms.threshold.value = i ? 0 : s.bloomThreshold;
        r.setRenderTarget(to); this.down.render(r);
        from = to;
      });
      for (let i = BLOOMS - 1; i > 0; i--) {
        const u = this.up.material.uniforms;
        u.tMap.value = this.blooms[i].texture;
        u.target.value.set(this.blooms[i - 1].width, this.blooms[i - 1].height);
        r.setRenderTarget(this.blooms[i - 1]); this.up.render(r);
      }
    }
    const u = this.final.material.uniforms;
    u.target.value.set(w, h);
    for (const k of ['bloom', 'saturation', 'vignette', 'exposure']) u[k].value = s[k];
    if (s.tilt) {
      const t = this.tilt.material.uniforms;
      r.setRenderTarget(this.ldr[0]); this.final.render(r);
      t.target.value.set(w, h); t.amount.value = s.tilt; t.focus.value = s.tiltFocus;
      t.tMap.value = this.ldr[0].texture; t.axis.value.set(1, 0.35);
      r.setRenderTarget(this.ldr[1]); this.tilt.render(r);
      t.tMap.value = this.ldr[1].texture; t.axis.value.set(-0.35, 1);
      r.setRenderTarget(out); this.tilt.render(r);
    } else {
      r.setRenderTarget(out); this.final.render(r);
    }
    r.setRenderTarget(null);
    r.autoClear = clear;
  }
}
const size = new THREE.Vector2(), frustum = new THREE.Frustum(), matrix = new THREE.Matrix4(), sphere = new THREE.Sphere();
