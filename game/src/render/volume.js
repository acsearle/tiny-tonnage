// Shape of a lamp's reach (from viewer/src/lamps.js): one mesh serves every lamp.  A cone closed by a piece of sphere at
// the lamp's range, opening up into a whole sphere for point lights; the vertex shader makes it from the lamp's angle.
// `position` holds (cos a, sin a, ring): ring 0 is the lamp itself, 1 the rim of the cap, RINGS + 1 its centre.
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
      index.push(q, q + SIDES, p + SIDES);
    }
  }
  return { position: new Float32Array(position), index };
}

export const VOLUME_GLSL = /* glsl */`
  vec3 volumePoint(vec3 v, float angle, float range) {
    if (v.z == 0.0) return vec3(0.0);
    const float flatness = ${Math.cos(Math.PI / SIDES).toFixed(8)};          // facets lie inside the round shape: push them out
    float rim = angle < 1.5707 ? atan(tan(angle) / flatness) : angle;
    float ringStep = rim / ${RINGS}.0, polar = rim - (v.z - 1.0) * ringStep;
    float r = range / (flatness * cos(0.5 * ringStep));
    return r * vec3(sin(polar) * v.xy, cos(polar));
  }`;
