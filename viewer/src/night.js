// Draws the scene with many small lights.
//
//  1. The scene is drawn once with its stock materials, lit by moon and ambient as usual.  The same pass also writes
//     albedo, roughness, normal and metalness: a g-buffer (see withGBuffer).
//  2. Each lamp in view is drawn as a light volume that adds its light to the pixels it covers, reading the g-buffer.
//     The cost is the area lit on screen, not lamps x geometry, and materials know nothing about lamps.
//  3. Both are added, tone mapped and put on the canvas.
import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { volumeGeometry, VOLUME_GLSL } from './lamps.js';

/** Make a stock material write the g-buffer too.  The extra outputs go nowhere when drawing to the canvas. */
export function withGBuffer(material) {
  const lit = !!material.isMeshStandardMaterial;
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = `
      layout(location = 1) out highp vec4 gAlbedo;
      layout(location = 2) out highp vec4 gNormal;
      ${shader.fragmentShader}`.replace(/\}\s*$/, lit ? `
        gAlbedo = vec4(sqrt(diffuseColor.rgb), roughnessFactor);
        // 128/255 is zero, so that level ground stays exactly level: headlights graze it
        gNormal = vec4((128.0 + 127.0 * inverseTransformDirection(normal, viewMatrix)) / 255.0, metalnessFactor);
      }` : `
        gAlbedo = gNormal = vec4(0.0);      // lamps do not light it
      }`);
  };
  material.customProgramCacheKey = () => 'gbuffer' + lit;
  return material;
}

const lampVertex = /* glsl */`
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

const lampFragment = /* glsl */`
  uniform highp sampler2D tAlbedo, tNormal, tDepth;
  uniform mat4 toWorld;
  uniform vec3 toEye;        // orthographic: the same everywhere
  flat in vec4 vPosition;
  flat in vec3 vDirection, vColor;
  flat in vec2 vCone;

  void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    float depth = texelFetch(tDepth, pixel, 0).r;
    vec3 ndc = vec3(gl_FragCoord.xy / vec2(textureSize(tDepth, 0)), depth) * 2.0 - 1.0;
    vec3 toLamp = vPosition.xyz - (toWorld * vec4(ndc, 1.0)).xyz;
    float d2 = dot(toLamp, toLamp), range2 = vPosition.w * vPosition.w;
    if (d2 >= range2) discard;
    vec3 l = toLamp * inversesqrt(d2);
    float cone = smoothstep(vCone.x, vCone.y, -dot(l, vDirection));
    if (cone <= 0.0) discard;
    vec4 g2 = texelFetch(tNormal, pixel, 0);
    if (dot(g2.xyz, g2.xyz) == 0.0) discard;
    vec3 n = normalize(g2.xyz * 255.0 - 128.0);
    float nl = dot(n, l);
    if (nl <= 0.0) discard;

    // inverse square, faded to nothing at the range, as in three.js
    float fade = max(1.0 - (d2 * d2) / (range2 * range2), 0.0);
    vec3 light = vColor * (cone * nl * fade * fade / max(d2, 0.01));

    // the same surface as MeshStandardMaterial: Lambert + GGX
    vec4 g1 = texelFetch(tAlbedo, pixel, 0);
    vec3 albedo = g1.rgb * g1.rgb;
    vec3 f0 = mix(vec3(0.04), albedo, g2.a);
    float roughness = max(g1.a, 0.0525), alpha = roughness * roughness, a2 = alpha * alpha;
    vec3 h = normalize(l + toEye);
    float nv = max(dot(n, toEye), 0.0), nh = max(dot(n, h), 0.0), vh = max(dot(toEye, h), 0.0);
    float q = nh * nh * (a2 - 1.0) + 1.0;
    float distribution = a2 / (PI * q * q);
    float visibility = 0.5 / max(nl * sqrt(a2 + (1.0 - a2) * nv * nv) + nv * sqrt(a2 + (1.0 - a2) * nl * nl), 1e-6);
    vec3 fresnel = f0 + (1.0 - f0) * exp2((-5.55473 * vh - 6.98316) * vh);
    pc_fragColor = vec4(light * (albedo * (1.0 - g2.a) / PI + fresnel * (distribution * visibility)), 1.0);
  }`;

const FIELDS = { lampPosition: 4, lampDirection: 4, lampColor: 4, lampCone: 2 };

export class NightRenderer {
  constructor(renderer, lamps, samples = 4) {
    Object.assign(this, { renderer, lamps, drawn: 0 });
    this.gbuffer = new THREE.WebGLRenderTarget(1, 1, {
      count: 3, samples, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
      type: THREE.UnsignedByteType, depthTexture: new THREE.DepthTexture(1, 1, THREE.FloatType),
    });
    const [color, albedo, normal] = this.gbuffer.textures;
    color.type = THREE.HalfFloatType;
    this.light = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false,
      minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });

    const { position, index } = volumeGeometry();
    const geometry = this.geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
    geometry.setIndex(index);
    for (const [name, size] of Object.entries(FIELDS)) {
      const attribute = new THREE.InstancedBufferAttribute(new Float32Array(size * Math.max(1, lamps.length)), size);
      geometry.setAttribute(name, attribute.setUsage(THREE.DynamicDrawUsage));
    }
    this.volumes = new THREE.Mesh(geometry, new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: lampVertex,
      fragmentShader: `layout(location = 0) out highp vec4 pc_fragColor;\n#define PI 3.14159265359\n${lampFragment}`,
      uniforms: { tAlbedo: { value: albedo }, tNormal: { value: normal }, tDepth: { value: this.gbuffer.depthTexture },
        toWorld: { value: new THREE.Matrix4() }, toEye: { value: new THREE.Vector3() } },
      depthTest: false, depthWrite: false, transparent: true, toneMapped: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    }));
    this.volumes.frustumCulled = false;
    this.lampScene = new THREE.Scene().add(this.volumes);

    this.output = new FullScreenQuad(new THREE.ShaderMaterial({
      uniforms: { tColor: { value: color }, tLight: { value: this.light.texture }, strength: { value: 1 } },
      vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: /* glsl */`
        uniform highp sampler2D tColor, tLight;
        uniform float strength;
        void main() {
          ivec2 pixel = ivec2(gl_FragCoord.xy);
          gl_FragColor = vec4(texelFetch(tColor, pixel, 0).rgb + strength * texelFetch(tLight, pixel, 0).rgb, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
      depthTest: false, depthWrite: false,
    }));
  }

  /** Scene radiance per unit of glTF light (candela): the exposure of the lamps against the moonlight. */
  set strength(value) { this.output.material.uniforms.strength.value = value; }

  /** Copy the lamps that can reach the picture to the instance buffers. */
  collect(camera) {
    const { position, elements } = { position: camera.position, elements: camera.matrixWorld.elements };
    const { lampPosition, lampDirection, lampColor, lampCone } = this.geometry.attributes;
    const along = (p, i) => (p.x - position.x) * elements[i] + (p.y - position.y) * elements[i + 1] + (p.z - position.z) * elements[i + 2];
    let n = 0;
    for (const lamp of this.lamps) {
      const { center, radius } = lamp.bounds;
      if (Math.abs(along(center, 0)) > camera.right + radius || Math.abs(along(center, 4)) > camera.top + radius) continue;
      const p = lamp.position, d = lamp.direction, c = lamp.color;
      lampPosition.setXYZW(n, p.x, p.y, p.z, lamp.range);
      lampDirection.setXYZW(n, d.x, d.y, d.z, lamp.angle);
      lampColor.setXYZW(n, c.r, c.g, c.b, 1);
      lampCone.setXY(n, lamp.cosOuter, lamp.cosInner);
      n++;
    }
    for (const name of Object.keys(FIELDS)) {
      const attribute = this.geometry.attributes[name];
      attribute.clearUpdateRanges();
      attribute.addUpdateRange(0, n * attribute.itemSize);
      attribute.needsUpdate = n > 0;
    }
    this.geometry.instanceCount = this.drawn = n;
  }

  render(scene, camera) {
    const { renderer, gbuffer, light } = this;
    const size = renderer.getDrawingBufferSize(new THREE.Vector2());
    gbuffer.setSize(size.x, size.y);                  // no-ops unless the size changed
    light.setSize(size.x, size.y);

    renderer.setRenderTarget(gbuffer);
    renderer.render(scene, camera);

    this.collect(camera);
    const { toWorld, toEye } = this.volumes.material.uniforms;
    toWorld.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);
    toEye.value.setFromMatrixColumn(camera.matrixWorld, 2);
    renderer.setRenderTarget(light);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
    renderer.render(this.lampScene, camera);

    renderer.setRenderTarget(null);
    this.output.render(renderer);
  }
}
