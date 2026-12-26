// One tiling noise texture for land, water, grass and clouds: smooth at every distance, thanks to its mip levels, and
// cheaper than noise made in the shader.  Sample it as texture2D(tNoise, metres / size of a tile).
//   r  soft patches (5 octaves, 4 waves across the tile and up)      g  fine grain
//   b  pebbles: a random tone per stone, dark in the gaps             a  short strokes, for grass
import * as THREE from 'three';
import { seeded } from '../util.js';

const SIZE = 512, STONES = 40;

export const noiseUniform = { value: noiseTexture() };

function noiseTexture() {
  const random = seeded(12), n = SIZE * SIZE;
  /** Smooth noise with `waves` random values across the tile. */
  const octave = (waves) => {
    const grid = Float32Array.from({ length: waves * waves }, random), ease = (t) => t * t * (3 - 2 * t);
    return (x, y) => {
      const u = x / SIZE * waves, v = y / SIZE * waves, i = Math.floor(u), j = Math.floor(v), a = ease(u - i), b = ease(v - j);
      const at = (p, q) => grid[(q % waves) * waves + p % waves];
      return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
    };
  };
  const channel = (list) => {
    const octaves = list.map(([waves, weight]) => [octave(waves), weight]), out = new Float32Array(n);
    for (let y = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++) for (const [f, w] of octaves) out[y * SIZE + x] += w * f(x, y);
    return out;
  };
  const soft = channel([[4, 1], [8, 0.6], [16, 0.35], [32, 0.2], [64, 0.1]]), grain = channel([[64, 1], [128, 0.8], [256, 0.7]]);

  const stones = new Float32Array(n), centre = Array.from({ length: STONES * STONES }, () => [random(), random(), random()]), cell = SIZE / STONES;
  for (let y = 0; y < SIZE; y++) for (let x = 0; x < SIZE; x++) {
    const i = Math.floor(x / cell), j = Math.floor(y / cell);
    let near = 9, next = 9, tone = 0;
    for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) {
      const c = centre[((j + b + STONES) % STONES) * STONES + (i + a + STONES) % STONES], d = Math.hypot(i + a + c[0] - x / cell, j + b + c[1] - y / cell);
      if (d < near) { next = near; near = d; tone = c[2]; } else if (d < next) next = d;
    }
    stones[y * SIZE + x] = Math.min(1, (next - near) * 3.2) * (0.45 + 0.55 * tone);
  }

  const strokes = new Float32Array(n);
  for (let k = 0; k < 26000; k++) {
    const x = random() * SIZE, y = random() * SIZE, a = random() * 6.283, length = 5 + 7 * random(), tone = random() - 0.45;
    for (let t = 0; t < length; t += 0.7) {
      const i = Math.floor(x + Math.cos(a) * t) & (SIZE - 1), j = Math.floor(y + Math.sin(a) * t) & (SIZE - 1);
      strokes[j * SIZE + i] = strokes[j * SIZE + i] * 0.45 + tone * (0.4 + 0.6 * t / length);
    }
  }

  const data = new Uint8Array(n * 4);
  [soft, grain, stones, strokes].forEach((values, c) => {              // stretch to the full range, 0.5 on average
    let sum = 0, square = 0;
    for (const v of values) { sum += v; square += v * v; }
    const mean = sum / n, spread = Math.sqrt(square / n - mean * mean);
    for (let k = 0; k < n; k++) data[4 * k + c] = Math.min(255, Math.max(0, 127.5 + 50 * (values[k] - mean) / spread));
  });
  const texture = new THREE.DataTexture(data, SIZE, SIZE, THREE.RGBAFormat);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.anisotropy = 4;
  texture.needsUpdate = true;
  return texture;
}
