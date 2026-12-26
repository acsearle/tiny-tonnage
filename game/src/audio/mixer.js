// The mixing desk: where sounds go on their way to the loudspeakers.
//
//   machines --> far (thin, hollow: short echoes comb it) --+--> master --> limiter --> ceiling --> out
//                                       \--> open air ------+
//   weather  --> (a little open air) -----------------------+
//   hand     --> (a little open air) -----------------------+     tools and buttons: close and dry
//   tune     --> (more of it) ------------------------------+
//
//   desk.loop(name, output)   a Loop: set(gain, rate) as often as you like; it starts and stops itself
//   desk.shot(name, options)  play something once: { gain, rate, pan, cutoff, out: 'machines' | 'weather' | 'hand' | 'tune', delay, way }
//   desk.retune(pitch), hush()  what the machines are in the middle of follows the time-lapse, or runs down when it stops
import { clamp } from '../util.js';
import { RATE } from './dsp.js';

const MOST_SHOTS = 26;                // of machines and weather at once; the hand is always heard

/** Move a parameter smoothly, and only when it matters. */
export function glide(param, value, now, time = 0.12) {
  const was = param.goal ?? NaN;
  if (Math.abs(value - was) <= Math.abs(was) * 0.004) return;
  param.goal = value;
  param.setTargetAtTime(value, now, time);
}

// ---------------------------------------------------------------- recordings: name -> buffers, there when the worker has made them
const bank = new Map(), waiting = new Map();
/** Have everything made.  Until a recording is there, its sound is left out. */
export function prepare() {
  new Worker(new URL('./worker.js', import.meta.url), { type: 'module' }).onmessage = ({ data: { name, ways } }) => {
    bank.set(name, ways.map((x) => { const b = new AudioBuffer({ length: x.length, sampleRate: RATE, numberOfChannels: 1 }); b.copyToChannel(x, 0); return b; }));
    waiting.get(name)?.();
  };
}
/** Call fn once the recording exists. */
const when = (name, fn) => { if (bank.has(name)) fn(); else waiting.set(name, fn); };

export class Mixer {
  constructor(ctx) {
    this.ctx = ctx;
    this.sources = 0;                 // sounding now, loops and shots
    this.shots = 0;
    this.playing = new Set();         // shots of machines: { source, place, rate }
    this.pitch = null;
    const gain = (value, ...to) => { const g = ctx.createGain(); g.gain.value = value; for (const node of to) g.connect(node); return g; };
    const filter = (type, frequency, q, to) => { const f = ctx.createBiquadFilter(); f.type = type; f.frequency.value = frequency; f.Q.value = q; f.connect(to); return f; };

    // limiter: gentle from -14 dB, and a curved ceiling that nothing passes.  The gain after it takes back what the browser adds.
    const ceiling = ctx.createWaveShaper(), curve = new Float32Array(2049);
    for (let i = 0; i < curve.length; i++) { const v = i / 1024 - 1, a = Math.abs(v); curve[i] = Math.sign(v) * (a < 0.6 ? a : 0.6 + 0.32 * Math.tanh((a - 0.6) / 0.32)); }
    ceiling.curve = curve;
    ceiling.connect(ctx.destination);
    this.out = ceiling;
    const limiter = ctx.createDynamicsCompressor();
    Object.assign(limiter.threshold, { value: -14 }); limiter.knee.value = 8; limiter.ratio.value = 12; limiter.attack.value = 0.004; limiter.release.value = 0.3;
    limiter.connect(gain(0.45, ceiling));
    this.limiter = limiter;
    this.master = gain(0, limiter);

    const air = ctx.createConvolver();
    air.normalize = false;
    when('air', () => { air.buffer = this.#stereo(bank.get('air').map((b) => b.getChannelData(0))); });
    air.connect(this.master);
    this.wet = gain(0.5, air);

    // far away: no bass and no treble left, and copies a few milliseconds late on each side hollow out the rest
    this.dry = gain(0.75, this.master);
    const split = ctx.createChannelMerger(2), late = [0.0083, 0.0119].map((time, side) => {
      const d = ctx.createDelay(0.05), back = gain(0.22);
      d.delayTime.value = time;
      d.connect(back).connect(d);
      d.connect(split, 0, side);
      return d;
    });
    const hollow = gain(1, this.dry, this.wet), echo = gain(0.52, hollow);
    split.connect(echo);
    this.far = filter('lowpass', 4000, 0.5, hollow);
    const mono = ctx.createGain();
    mono.channelCount = 1; mono.channelCountMode = 'explicit';
    this.far.connect(mono);
    for (const d of late) mono.connect(d);
    this.body = filter('peaking', 620, 0.8, this.far);
    const low = filter('highpass', 85, 0.6, this.body);
    this.bass = [low, filter('highpass', 85, 0.6, low)];
    this.machines = gain(1, this.bass[1]);
    this.engines = gain(0, this.machines);

    this.weather = gain(0, this.master, gain(0.25, air));
    this.tune = gain(0, this.master, gain(0.5, air));
    this.hand = gain(0.9, this.master, gain(0.22, air));
  }

  #stereo(channels) {
    const { sampleRate } = this.ctx, k = RATE / sampleRate, length = Math.floor((channels[0].length - 1) / k);
    const buffer = this.ctx.createBuffer(2, length, sampleRate), x = new Float32Array(length);
    channels.forEach((c, side) => {
      for (let i = 0; i < length; i++) { const p = i * k, j = Math.floor(p); x[i] = (c[j] + (c[j + 1] - c[j]) * (p - j)) * Math.sqrt(k); }
      buffer.copyToChannel(x, side);
    });
    return buffer;
  }

  loop(name, out, options) { return new Loop(this, name, out, options); }

  /** A place in the scene: { input, set(gain, pan, cutoff), end(seconds) }. */
  place(out) { return new Place(this, out); }

  shot(name, { gain = 1, rate = 1, pan = 0, cutoff = 9000, out = 'machines', delay = 0, way } = {}) {
    const { ctx } = this;
    if (ctx.state !== 'running' || (this.shots >= MOST_SHOTS && out !== 'hand' && out !== 'tune') || !bank.has(name)) return;
    const ways = bank.get(name), source = ctx.createBufferSource(), place = new Place(this, this[out]);
    source.buffer = ways[way ?? Math.floor(Math.random() * ways.length)];
    source.playbackRate.value = rate;
    source.connect(place.input);
    place.jump(gain, pan, cutoff);
    source.start(ctx.currentTime + delay);
    this.sources++; this.shots++;
    const shot = { source, place, rate };
    if (out === 'machines') this.playing.add(shot);
    source.onended = () => { this.sources--; this.shots--; this.playing.delete(shot); source.disconnect(); place.disconnect(); };
  }

  /** Seconds that a shot lasts at rate 1. */
  length(name) { return bank.get(name)?.[0].duration ?? 0; }

  retune(pitch) {
    if (pitch === this.pitch) return;
    if (this.pitch) for (const s of this.playing) glide(s.source.playbackRate, s.rate *= pitch / this.pitch, this.ctx.currentTime, 0.2);
    this.pitch = pitch;
  }
  /** Slow engines drone deeper than small loudspeakers go, and than something far away would: take that off, and give them more middle. */
  thin(pitch) {
    const slow = clamp((2.3 - pitch) / 0.8, 0, 1), now = this.ctx.currentTime;
    for (const filter of this.bass) glide(filter.frequency, 60 + 90 * slow, now, 0.4);
    glide(this.body.gain, 6 * slow, now, 0.4);
  }
  hush() {
    const now = this.ctx.currentTime;
    for (const { source, place, rate } of this.playing) { glide(source.playbackRate, rate * 0.35, now, 0.35); glide(place.level.gain, 0, now, 0.3); source.stop(now + 2); }
    this.playing.clear();
  }
}

/** Filter, loudness and direction of one sound source. */
class Place {
  constructor(desk, out) {
    const { ctx } = desk;
    this.desk = desk;
    this.input = ctx.createBiquadFilter();
    this.input.type = 'lowpass'; this.input.Q.value = 0.4;
    this.level = ctx.createGain();
    this.level.gain.value = 0;
    this.panner = ctx.createStereoPanner();
    this.input.connect(this.level).connect(this.panner).connect(out);
  }
  set(gain, pan, cutoff, time = 0.15) {
    const now = this.desk.ctx.currentTime;
    glide(this.level.gain, gain, now, time);
    glide(this.panner.pan, pan, now, time);
    glide(this.input.frequency, cutoff, now, time);
  }
  jump(gain, pan, cutoff) { this.level.gain.value = gain; this.panner.pan.value = pan; this.input.frequency.value = cutoff; }
  disconnect() { this.input.disconnect(); this.level.disconnect(); this.panner.disconnect(); }
}

/** A recording that goes round.  `linger`: seconds of silence before it lets go;  `cue`: begin at the beginning, not anywhere. */
class Loop {
  constructor(desk, name, out, { linger = 3, cue = false, time = 0.15 } = {}) {
    Object.assign(this, { desk, name, linger: Math.max(linger, time * 7), cue, time });     // silent before it stops, or it clicks
    this.level = desk.ctx.createGain();
    this.level.gain.value = 0;
    this.level.connect(out);
    this.source = null;
    this.quiet = 0;
  }
  set(gain, rate = 1) {
    const { ctx } = this.desk, now = ctx.currentTime;
    if (gain < 1e-4) {
      if (!this.source) return;
      if (this.quiet < 0) { this.quiet = now; glide(this.level.gain, 0, now, this.time); } else if (now - this.quiet > this.linger) this.end();
      return;
    }
    this.quiet = -1;
    if (!this.source) {
      if (!bank.has(this.name)) return;
      const source = this.source = ctx.createBufferSource(), [buffer] = bank.get(this.name);
      source.buffer = buffer;
      source.loop = true;
      source.playbackRate.value = source.playbackRate.goal = rate;
      source.connect(this.level);
      source.start(now, this.cue ? 0 : Math.random() * buffer.duration);
      this.desk.sources++;
      source.onended = () => { this.desk.sources--; source.disconnect(); };
    }
    glide(this.level.gain, gain, now, this.time);
    glide(this.source.playbackRate, rate, now, 0.2);
  }
  /** Stop for good `after` seconds; whoever calls has faded it. */
  end(after = 0) { this.source?.stop(this.desk.ctx.currentTime + after); this.source = null; }
}
