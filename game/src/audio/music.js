// Music, for those who want it (the setting starts at 0): a slow tune that nobody wrote, on the wooden bar and a few soft
// held notes, in the same five-note scale as the sounds of the hand.  It never comes to a point, and leaves gaps.
import { pick } from '../util.js';

const BAR = 5.2, STEPS = 8;           // seconds, and notes that would fit
const ROOTS = [[0, 2, 3], [-2, 0, 2], [-1, 1, 3], [-3, 0, 1]];     // steps of the scale held under each bar

export class Music {
  constructor(desk, step) { Object.assign(this, { desk, step, left: 0.5, bar: 0, at: 5, rest: 0 }); }

  /** dt: real seconds. */
  update(dt) {
    if ((this.left -= dt) > 0) return;
    this.left += BAR;
    const { desk, step } = this, chord = ROOTS[this.bar % 4], out = 'tune';
    if (this.bar % 2 === 0) chord.forEach((n, i) => desk.shot('pad', { out, gain: 0.2, rate: step(n - 5), pan: (i - 1) * 0.5, delay: i * 0.35 }));
    if (this.bar % 8 === 0) this.rest = Math.random() < 0.5 ? 2 : 0;
    this.bar++;
    if (this.rest-- > 0) return;
    for (let k = 0; k < STEPS; k++) {
      if (Math.random() > (k % 4 === 0 ? 0.75 : k % 2 ? 0.2 : 0.45)) continue;
      this.at += pick([-2, -1, -1, 1, 1, 2]);
      if (this.at > 8 || this.at < 0) this.at = 4;
      desk.shot('note', { out, gain: 0.28 + 0.2 * Math.random(), rate: step(this.at - 2), pan: Math.random() * 0.8 - 0.4, delay: (k + Math.random() * 0.06) * BAR / STEPS });
    }
  }
}
