// Short words at the top of the screen: messages that go by, and the first steps for a new player, one line at a time.
import { h, button } from './dom.js';

export class Hints {
  constructor(ui) {
    this.ui = ui;
    const game = this.game = ui.game;
    this.toast = h('div.toast', { role: 'status' });
    this.line = h('span'); this.count = h('small');
    this.element = h('div.hint.panel', { role: 'status', hidden: true }, this.count, this.line, button('close', 'No more hints', () => this.stop()));
    const touch = matchMedia('(pointer: coarse)').matches, words = (mouse, finger) => (touch ? finger : mouse);
    this.steps = [
      [words('Drag the land to look around, scroll to zoom, right-drag to turn.', 'Drag the land to look around, pinch to zoom, twist two fingers to turn.'), () => this.moved],
      [`Pick a machine from the bar below and ${words('click', 'tap')} on the land to put it down. ${words('Rest on', 'Tap')} a group to see all of it.`, () => this.did.place],
      [words('R turns it, V changes its colour, Esc puts it away.', 'Turn it and change its colour in the strip above the bar, or put it away.'), () => !game.tools.tool && this.did.tool],
      [words('Drag a machine to put it somewhere else. Click it to select it, F follows it.', 'Drag a machine to put it somewhere else. Tap it to select it, then follow it or sound its horn.'), () => this.did.select || this.age > 60],
      ['Choose a road under Lines and click from corner to corner, or draw it in one go. Lorries will find it.', () => this.did.land || this.age > 25],
      [`${words('Tab', 'The eye at the top')} hides all this: lean back and watch. Drag the sun for the evening light.`, () => ui.watching || this.age > 25],
    ];
    for (const name of ['place', 'tool', 'land']) game.on(name, () => { if (this.did) this.did[name] = true; });
    game.on('select', (actor) => { if (this.did && actor) this.did.select = true; });
    game.on('message', (text) => this.say(text));
    game.on('loaded', () => { this.from = { ...game.view.goal }; });                 // another diorama: nobody has moved the view
    game.on('undo', (label) => this.say(`Undone: ${label.toLowerCase()}`));
    game.on('redo', (label) => this.say(`Done again: ${label.toLowerCase()}`));
    game.on('frame', (dt) => { if (this.did) this.#watch(dt); });
  }

  say(text) {
    const { menu } = this.ui;
    (menu.shown ? menu.element : this.element.parentElement).append(this.toast);         // an open sheet covers everything else
    this.toast.textContent = text;
    this.toast.classList.add('on');
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.toast.classList.remove('on'), 1500 + text.length * 45);
  }

  start() { this.at = -1; this.#next(); }
  stop() { this.did = null; this.element.hidden = true; this.game.set('showHelp', false); }
  #next() {
    if (++this.at >= this.steps.length) return this.stop();
    this.did = {};
    this.age = 0;
    this.from = { ...this.game.view.goal };
    this.line.textContent = this.steps[this.at][0];
    this.count.textContent = `${this.at + 1}/${this.steps.length}`;
    this.element.hidden = false;
    this.element.getAnimations({ subtree: false }).forEach((a) => { a.cancel(); a.play(); });
  }
  #watch(dt) {
    this.age += dt;
    if (this.done) { if ((this.done -= dt) <= 0) { this.done = 0; this.#next(); } return; }
    if (this.age > 1.5 && this.steps[this.at][1]()) this.done = 0.9;
  }
  get moved() { const { goal } = this.game.view, { from } = this; return Math.hypot(goal.x - from.x, goal.z - from.z) / goal.mpp > 60 || Math.abs(goal.mpp / from.mpp - 1) > 0.1 || goal.azimuth !== from.azimuth; }
}
