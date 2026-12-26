// The kit's lights (KHR_lights_punctual in the .glb), packed for instanced drawing.  No rendering here.
import * as THREE from 'three';

/** What the light shaders need of one THREE.SpotLight / PointLight, as GLTFLoader makes them. */
export class Lamp {
  constructor(light) {
    this.matrix = light.matrixWorld;                  // shared: follows the node
    this.range = light.distance;
    this.angle = light.isSpotLight ? light.angle : Math.PI;
    this.cosOuter = light.isSpotLight ? Math.cos(light.angle) : -2;               // -2, -1: always inside the cone
    this.cosInner = light.isSpotLight ? Math.cos(light.angle * (1 - light.penumbra)) : -1;
    this.color = light.color.clone().multiplyScalar(light.intensity);             // candela
    this.position = new THREE.Vector3();
    this.direction = new THREE.Vector3();
    this.bounds = new THREE.Sphere();
    this.update();
  }

  /** Call after the node has moved. */
  update() {
    const { range, angle, position, direction, bounds } = this;
    position.setFromMatrixPosition(this.matrix);
    direction.setFromMatrixColumn(this.matrix, 2).normalize().negate();           // glTF lights shine along -Z
    // smallest sphere round the lit cone
    const c = Math.cos(angle);
    const [offset, radius] = angle >= Math.PI / 2 ? [0, range]
      : c > Math.SQRT1_2 ? [range / (2 * c), range / (2 * c)] : [range * c, range * Math.sin(angle)];
    bounds.center.copy(position).addScaledVector(direction, offset);
    bounds.radius = radius;
  }
}

// ---------------------------------------------------------------- light volumes
// One mesh serves every light: a cone from the lamp closed by a piece of sphere at its range, which opens up
// into a whole sphere for point lights.  The shape is made from the light's angle in the vertex shader (VOLUME_GLSL);
// `position` holds (cos a, sin a, ring), ring 0 being the lamp itself, 1 the rim of the cap, RINGS + 1 its centre.
const RINGS = 5, SIDES = 12;

export function volumeGeometry() {
  const position = [], index = [];
  for (let ring = 0; ring <= RINGS + 1; ring++) {
    for (let i = 0; i < SIDES; i++) {
      const a = 2 * Math.PI * i / SIDES;
      position.push(Math.cos(a), Math.sin(a), ring);
      if (ring > RINGS) continue;
      const p = ring * SIDES + i, q = ring * SIDES + (i + 1) % SIDES;
      if (ring > 0) index.push(p, q, p + SIDES);
      if (ring < RINGS + 1) index.push(q, q + SIDES, p + SIDES);
    }
  }
  return { position: new Float32Array(position), index };
}

/** Vertex of the volume in lamp space, z along the beam.  The same as volumePoint() in VOLUME_GLSL. */
export function volumePoint(x, y, ring, angle, range) {
  if (ring === 0) return [0, 0, 0];
  const flat = Math.cos(Math.PI / SIDES);             // the facets lie inside the round shape: push them out
  const rim = angle < Math.PI / 2 ? Math.atan(Math.tan(angle) / flat) : angle;
  const step = rim / RINGS, polar = rim - (ring - 1) * step;
  const r = range / (flat * Math.cos(step / 2));
  return [r * Math.sin(polar) * x, r * Math.sin(polar) * y, r * Math.cos(polar)];
}

export const VOLUME_GLSL = /* glsl */`
  vec3 volumePoint(vec3 v, float angle, float range) {
    if (v.z == 0.0) return vec3(0.0);
    const float flatness = ${Math.cos(Math.PI / SIDES).toFixed(8)};
    float rim = angle < 1.5707 ? atan(tan(angle) / flatness) : angle;
    float ringStep = rim / ${RINGS}.0, polar = rim - (v.z - 1.0) * ringStep;
    float r = range / (flatness * cos(0.5 * ringStep));
    return r * vec3(sin(polar) * v.xy, cos(polar));
  }`;
