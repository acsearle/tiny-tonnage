// Top right: pause, time-lapse, hour of the day, photo, watching, menu.  Watching hides everything and lets the camera wander.
import { clamp, pick, wrap } from '../util.js';
import { h, icon, svg, button, setPressed, download } from './dom.js';

const SPEEDS = [1, 2, 4, 8], REACH = 15;
const calm = matchMedia('(prefers-reduced-motion: reduce)');

export class Clock {
  constructor(ui) {
    this.ui = ui;
    const game = this.game = ui.game;
    this.pause = button('pause', 'Pause', () => this.toggle(), { key: 'Space' });
    this.speeds = SPEEDS.map((s) => h('button', { type: 'button', 'aria-label': `Time-lapse ${s} times`, 'data-tip': s === 1 ? 'Real time' : `${s} times as fast`, 'data-key': s === 1 ? ',' : s === 8 ? '.' : null, onclick: () => this.speed(s) }, `${s}×`));
    this.held = null;                 // the hour under the hand that turns the dial: time stands still meanwhile
    this.dial = this.#dial();
    this.time = h('output.time', {}, '');
    this.cycle = button('cycle', 'Day and night go round', () => this.toggleCycle(), { key: 'N' });
    this.mute = button('sound', 'Sound off', () => this.toggleSound(), { key: 'J' });
    this.element = h('div.clock.panel', { role: 'toolbar', 'aria-label': 'Time and view' },
      this.pause, h('div.segments.speeds', {}, this.speeds), h('div.gap'), this.dial, this.time, this.cycle, h('div.gap'),
      this.mute, button('photo', 'Take a photo', () => this.photo(), { key: 'P' }), button('watch', 'Lean back and watch', () => this.watch(true), { key: 'Tab' }), button('menu', 'Dioramas, settings and help', () => ui.menu.toggle(), { key: 'M' }));
    this.flash = h('div.flash');
    this.back = h('div.back', {}, 'Click to come back');
    game.on('setting', (name, value) => { if (name === 'volume' && value && game.settings.muted) game.set('muted', false); this.show(); });
    game.on('frame', (dt) => this.#wander(dt));
    this.show();
  }

  show() {
    const { settings } = this.game;
    this.speeds.forEach((b, i) => setPressed(b, SPEEDS[i] === settings.speed));
    setPressed(this.cycle, settings.dayLength > 0);
    if (this.muted === settings.muted) return;
    this.muted = settings.muted;
    const label = `Sound ${this.muted ? 'on' : 'off'}`;
    this.mute.replaceChildren(icon(this.muted ? 'silent' : 'sound'));
    this.mute.setAttribute('aria-label', label);
    this.mute.dataset.tip = label;
  }
  speed(s) { this.game.set('speed', s); this.game.clock.paused = false; }
  step(direction) { this.speed(SPEEDS[clamp(SPEEDS.indexOf(this.game.settings.speed) + direction, 0, 3)]); }
  toggle() { this.game.clock.paused = !this.game.clock.paused; }
  toggleSound() { this.game.set('muted', !this.game.settings.muted); }
  toggleCycle() {
    const { settings } = this.game;
    if (settings.dayLength) this.dayLength = settings.dayLength;
    this.game.set('dayLength', settings.dayLength ? 0 : this.dayLength ?? 240);
  }

  // -------------------------------------------------------------- the dial: the sun goes round, up at noon, the moon opposite
  #dial() {
    const dial = h('div.dial', { role: 'slider', tabindex: 0, 'aria-label': 'Hour of the day', 'aria-valuemin': 0, 'aria-valuemax': 24, 'data-tip': 'Drag to turn the day', 'data-key': '' });
    dial.append(svg(`<defs><clipPath id="sky"><circle cx="24" cy="24" r="21"/></clipPath></defs>
      <circle class="sky" cx="24" cy="24" r="21"/>
      <g class="stars" fill="#fff"><circle cx="15" cy="13" r=".8"/><circle cx="31" cy="10" r="1"/><circle cx="35" cy="19" r=".7"/><circle cx="22" cy="8" r=".6"/><circle cx="11" cy="21" r=".7"/></g>
      <g clip-path="url(#sky)"><g class="turning"><g class="sun"><circle cx="24" cy="${24 - REACH}" r="5.2"/></g><path class="moon" d="M26.5 ${24 + REACH - 4.6}a4.8 4.8 0 1 0 2.3 7.6 4 4 0 0 1-2.3-7.6Z"/></g>
      <path class="hill" d="M0 30c8-4 14-3 22-1s16 1 26-3v24H0Z"/></g><circle class="ring" cx="24" cy="24" r="21"/>`, '0 0 48 48', 'face'));
    const set = (hour) => { this.game.clock.hour = (hour % 24 + 24) % 24; };
    const grip = (e) => { const r = dial.getBoundingClientRect(), x = e.clientX - r.left - r.width / 2, y = e.clientY - r.top - r.height / 2; return { angle: Math.atan2(x, -y), out: Math.hypot(x, y) }; };
    let last;
    dial.onpointerdown = (e) => { if (e.button) return; dial.setPointerCapture(e.pointerId); last = grip(e); this.held = this.game.clock.hour; };
    dial.onpointermove = (e) => {                                 // it turns with the hand from where it is; near the hub less, or it would spin wildly
      if (this.held === null) return;
      const now = grip(e);
      set(this.held += wrap(now.angle - last.angle) / Math.PI * 12 * Math.min(1, now.out / 8, last.out / 8));
      last = now;
    };
    dial.onlostpointercapture = () => { this.held = null; };
    dial.onkeydown = (e) => {
      const step = { ArrowLeft: -0.5, ArrowDown: -0.5, ArrowRight: 0.5, ArrowUp: 0.5, PageUp: 3, PageDown: -3 }[e.key];
      if (step) { e.preventDefault(); set(this.game.clock.hour + step); }
    };
    return dial;
  }
  update() {
    if (this.held !== null) this.game.clock.hour = (this.held % 24 + 24) % 24;
    const { clock } = this.game, minutes = Math.floor(clock.hour * 60), night = Math.round(this.game.sky.night * 50) / 50;
    if (this.paused !== clock.paused) {
      this.paused = clock.paused;
      const label = clock.paused ? 'Carry on' : 'Pause';
      this.pause.replaceChildren(icon(clock.paused ? 'play' : 'pause'));
      this.pause.setAttribute('aria-label', label);
      this.pause.dataset.tip = label;
      this.element.classList.toggle('paused', clock.paused);
    }
    if (this.minutes === minutes && this.night === night) return;
    Object.assign(this, { minutes, night });
    const face = this.dial.firstChild, dusk = Math.max(0, 1 - Math.abs(night - 0.5) * 2);
    face.querySelector('.turning').setAttribute('transform', `rotate(${(clock.hour - 12) * 15} 24 24)`);
    face.style.setProperty('--sky', `color-mix(in oklab, color-mix(in oklab, #8fd0f3, #1f3560 ${night * 100}%), #f7a86b ${dusk * 55}%)`);
    face.style.setProperty('--night', night);
    const text = `${String(minutes / 60 | 0).padStart(2, '0')}:${String(minutes % 60 - minutes % 10).padStart(2, '0')}`;
    if (this.time.textContent !== text) { this.time.textContent = text; this.dial.setAttribute('aria-valuenow', clock.hour.toFixed(1)); this.dial.setAttribute('aria-valuetext', text); }
  }

  // -------------------------------------------------------------- photo
  async photo() {
    const { game } = this, marked = game.selected;
    game.tools.leave();                                           // no half-placed thing in the picture
    marked?.model.mark(false);
    const shot = game.screenshot(2);
    marked?.model.mark(true);
    this.flash.getAnimations().forEach((a) => a.cancel());
    this.flash.animate([{ opacity: 0.85 }, { opacity: 0 }], { duration: calm.matches ? 150 : 480, easing: 'ease-out' });
    const now = new Date(), stamp = `${now.toLocaleDateString('sv')} ${now.toTimeString().slice(0, 8).replaceAll(':', '.')}`;
    download(await shot, `Tiny Tonnage ${stamp}.png`);
    game.emit('message', 'Photo saved');
  }

  // -------------------------------------------------------------- watching
  watch(on) {
    const { game, ui } = this;
    if (ui.watching === on) return;
    ui.watching = on;
    if (on) {
      ui.bar.close();
      ui.menu.close();
      game.tools.use(null);
      game.tools.leave();
      this.shot = null;
      this.idle = 0;
      ui.stir();
    } else ui.card.follow(null);
    ui.root.classList.toggle('watching', on);
    document.body.classList.toggle('watching', on);
    ui.canvas.focus();
    game.emit('watch', on);
  }
  /** Left alone, the camera drifts round and visits one busy machine after another. */
  #wander(dt) {
    if (!this.ui.watching || calm.matches) return;
    const { view, actors } = this.game, { goal } = view, { following } = this.ui.card;
    const { x, z, mpp, azimuth } = goal, last = this.last;
    if (last && Math.abs(azimuth - last.azimuth) + Math.abs(mpp / last.mpp - 1) + (following ? 0 : Math.hypot(x - last.x, z - last.z)) > 0.001) { this.idle = 0; this.shot = null; }
    this.idle += dt;
    if (this.idle > 3) {
      goal.azimuth += 0.03 * dt * Math.min(1, (this.idle - 3) / 3);
      if (!following && this.idle > 8) {
        this.shot ??= { left: 0 };
        this.shot.left -= dt;
        if (this.shot.left < 0 || this.shot.actor?.model.parts.length === 0) {
          const busy = [...actors.values()].filter((a) => a.moves && a.model.size.length() > 4);
          this.shot = { left: 26, age: 0, actor: busy.length ? pick(busy) : null, mpp: goal.mpp };
          if (this.shot.actor) this.shot.mpp = clamp(this.shot.actor.model.size.length() * (4 + 5 * Math.random()) / view.width, 0.03, 0.4);
        }
        const { actor } = this.shot;
        this.shot.age += dt;
        if (actor) {
          const k = 1 - Math.exp(-0.45 * Math.min(1, this.shot.age / 4) * dt);
          goal.x += (actor.x - goal.x) * k; goal.z += (actor.z - goal.z) * k;
          goal.mpp *= (this.shot.mpp / goal.mpp) ** (k * 0.6);
        }
      }
    }
    this.last = { x: goal.x, z: goal.z, mpp: goal.mpp, azimuth: goal.azimuth };
  }
}
