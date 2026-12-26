// The sheet behind the menu button: dioramas (new, examples, saved), settings, help.
import { clamp } from '../util.js';
import { h, icon, svg, button, setPressed, download } from './dom.js';
import { wordmark } from './icons.js';
import { PRESETS } from './presets.js';
import { EXAMPLES } from './dioramas.js';

const QUALITY = { Light: { scale: 0.7, samples: 2, shadows: 2048, ao: false }, Good: { scale: 1, samples: 2, shadows: 2048, ao: true }, Best: { scale: 1, samples: 4, shadows: 4096, ao: true } };

const KEYS = [
  ['Look around', [['Drag', 'move the view'], ['Wheel or pinch', 'zoom'], ['Right-drag', 'turn and tilt'], ['Q  E', 'turn by an eighth'], ['W A S D', 'move'], ['+  −', 'zoom'], ['Home', 'straighten the view'], ['Space + drag', 'move while a tool is in the hand']]],
  ['Build', [['Drag a thing', 'put it somewhere else; hold or click big ones first'], ['Rest on a group', 'see all of it'], ['1 … 0', 'open a group of the bar, ⇧1 … ⇧6 for the rest'], ['← ↑ ↓ →  ↵', 'choose in a group'], ['/', 'search'], ['R  T', 'turn (with ⇧ a little; also ⇧ + wheel)'], ['Drag a new thing', 'a row of buildings, boxes or fittings; a trail of trees'], ['Alt', 'no snapping: exactly where you point'], ['V  B', 'next colour, next look'], ['C', 'another one of these'], ['K', 'park a machine, or let it go'], ['X', 'remove'], ['Esc', 'put away']]],
  ['Land and lines', [['G', 'shape the land'], ['I', 'paint the ground'], ['L', 'draw roads, rails and more'], ['[  ]', 'smaller, larger brush'], ['Click, click …', 'a line from corner to corner, straight and square'], ['Drag', 'a line as you draw it'], ['⇧', 'only in steps of 15 degrees'], ['Page Up, Down', 'raise or lower a line'], ['↵', 'finish a line'], ['⌘Z  ⇧⌘Z', 'undo, redo']]],
  ['Watch', [['Space', 'pause'], [',  .', 'slower, faster'], ['N', 'day and night go round, or stand still'], ['Tab or U', 'lean back and watch'], ['F', 'follow the selected machine'], ['H', 'horn'], ['P', 'photo'], ['J', 'sound off, on'], ['M', 'this menu']]],
];

// little slanted islands for the kinds of land
const ART = {
  land: '<path d="M4 24v6L32 45 60 30v-6L32 39Z" fill="#b98f5f"/><path d="M32 9 60 24 32 39 4 24Z" fill="#8dbb5f"/><path d="M36 20c6-3 12 0 14 2s-8 5-14 3-4-3 0-5Z" fill="#c3c878"/>',
  coast: '<path d="M4 24v6L32 45 60 30v-6L32 39Z" fill="#2f8ba8"/><path d="M32 9 60 24 32 39 4 24Z" fill="#4bb6cf"/><path d="M32 9 60 24 46 31.5 18 16.5Z" fill="#8dbb5f"/><path d="m46 31.5 4-2.2-28-15-4 2.2Z" fill="#d9d9d2"/><path d="M46 31.5v3L18 19.5v-3Z" fill="#b3b3ab"/>',
  island: '<path d="M4 24v6L32 45 60 30v-6L32 39Z" fill="#2f8ba8"/><path d="M32 9 60 24 32 39 4 24Z" fill="#4bb6cf"/><ellipse cx="32" cy="24" rx="17" ry="9" fill="#f4e3b4"/><ellipse cx="32" cy="22.5" rx="14" ry="7" fill="#8dbb5f"/><path d="M22 22c3-9 7-11 9-11s5 4 8 11c-4 3-13 3-17 0Z" fill="#79a94e"/>',
  valley: '<path d="M4 24v6L32 45 60 30v-6L32 39Z" fill="#b98f5f"/><path d="M32 9 60 24 32 39 4 24Z" fill="#8dbb5f"/><path d="M4 24c5-3 8-13 13-13s7 3 15-2v0L18 31.5Z" fill="#79a94e"/><path d="M18 16.5c8 4 10 7 15 7s8 4 13 8" stroke="#4bb6cf" stroke-width="4.5" fill="none"/><path d="M60 24c-5-3-7-9-11-9s-6 3-10-2l-7-4Z" fill="#a0c970"/>',
};

export class Menu {
  constructor(ui) {
    this.ui = ui;
    this.game = ui.game;
    this.tab = 'Dioramas';
    this.pages = { Dioramas: () => this.#dioramas(), Settings: () => this.#settings(), Help: () => this.#help() };
    this.tabs = Object.keys(this.pages).map((t) => h('button', { type: 'button', role: 'tab', onclick: () => this.open(t) }, t));
    this.page = h('div.page', { role: 'tabpanel', tabindex: -1 });
    this.element = h('dialog.sheet.panel', { 'aria-label': 'Menu' },
      h('header', {}, svg(wordmark.paths, wordmark.box, 'wordmark'), h('div.segments.tabs', { role: 'tablist' }, this.tabs), button('close', 'Close', () => this.close(), { key: 'Esc' })), this.page);
    this.element.addEventListener('click', (e) => { if (e.target === this.element) this.close(); });          // beside the sheet
    this.element.addEventListener('close', () => { ui.hints.element.after(ui.hints.toast); ui.canvas.focus(); });
    this.file = h('input', { type: 'file', accept: '.json,application/json', hidden: true, onchange: () => { if (this.file.files[0]) this.importFile(this.file.files[0]); this.file.value = ''; } });
    ui.root.append(this.file);
    ui.dioramas.list().then((saved) => { this.keeps = saved.length > 0; });
  }

  get shown() { return this.element.open; }
  toggle(tab = this.tab) { if (this.shown && tab === this.tab) this.close(); else this.open(tab); }
  close() { this.element.close(); }
  open(tab = this.tab) {
    this.tab = tab;
    this.ui.bar.close();
    this.tabs.forEach((b) => b.setAttribute('aria-selected', b.textContent === tab));
    if (!this.shown) { this.element.showModal(); this.page.focus(); }
    this.page.scrollTop = 0;
    this.page.replaceChildren(...this.pages[tab]());
  }

  // -------------------------------------------------------------- dioramas
  /** Do something that changes the scene, then close the sheet; tell if it fails. */
  async #go(fn) {
    try { await fn(); this.close(); } catch (error) { this.game.emit('message', error.message); }
  }
  importFile(file) { return this.#go(() => this.ui.dioramas.imported(file)); }

  #dioramas() {
    const { dioramas } = this.ui;
    const card = (picture, name, about, onclick, extra) => h('div.scene', {}, h('button.open', { type: 'button', onclick, 'aria-label': name }, h('span.photo', {}, picture)), h('div.caption', {}, extra ?? h('b', {}, name), about && h('small', {}, about)));
    const fresh = Object.entries(PRESETS).map(([id, { name, about }]) => card(svg(ART[id], '0 4 64 44', 'art'), name, about, () => this.#go(() => dioramas.fresh(id))));
    const examples = EXAMPLES.map((e) => card(e.picture ? h('img', { src: e.picture, alt: '' }) : svg(ART.valley, '0 4 64 44', 'art'), e.name, e.about, () => this.#go(() => dioramas.example(e))));
    const section = (title, scenes, ...tools) => [h('div.title', {}, h('h2', {}, title), ...tools), scenes];
    const mine = h('div.scenes'), another = h('button.text', { type: 'button', hidden: true, onclick: async () => { if (await dioramas.copy()) { this.open(); this.game.emit('message', 'Copy kept'); } } }, icon('copy'), 'Keep a copy of this one');
    dioramas.save(true).then(() => dioramas.list()).then((saved) => {               // the rest of the page does not wait for these
      const { current } = dioramas;
      this.keeps = saved.length > 0;
      mine.replaceChildren(...saved.map((r) => this.#saved(r, card, r.id === current?.id)));
      if (!saved.length) mine.append(h('p.none', {}, 'What you build is kept here by itself, from the first thing you put down.'));
      another.hidden = !current?.kept;
    });
    const own = section('My dioramas', mine, another,
        h('button.text', { type: 'button', onclick: async () => { const { name, blob } = await dioramas.exported(); download(blob, `${name}.json`); } }, icon('save'), 'Save as a file'),
        h('button.text', { type: 'button', onclick: () => this.file.click() }, icon('load'), 'Open a file'));
    const others = [...section('Start something new', h('div.scenes', {}, fresh)), ...(examples.length ? section('Example dioramas', h('div.scenes', {}, examples)) : [])];
    return this.keeps || dioramas.current?.kept || dioramas.current?.changed ? [...own, ...others] : [...others, ...own];        // who has some of his own comes back for those
  }
  #saved(record, card, current) {
    const { dioramas } = this.ui;
    const name = h('input.name', { type: 'text', value: record.name, 'aria-label': 'Name', spellcheck: 'false', maxlength: 60, onchange: () => dioramas.rename(record.id, name.value.trim() || record.name), onkeydown: (e) => { if (e.key === 'Enter') name.blur(); } });
    const element = card(photo(record.picture), record.name, current ? 'Open now' : ago(record.at), () => (current ? this.close() : this.#go(() => dioramas.open(record.id))), name);
    element.classList.toggle('current', current);
    const bin = button('bin', 'Delete for good', () => {
      if (!bin.classList.contains('sure')) {                       // asks once, on the spot
        bin.classList.add('sure');
        bin.replaceChildren('Delete?');
        setTimeout(() => { bin.classList.remove('sure'); bin.replaceChildren(icon('bin')); }, 2600);
        return;
      }
      dioramas.remove(record.id).then(() => this.open());
    });
    element.append(h('div.actions', {}, button('save', 'Save as a file', async () => { const { name: n, blob } = await dioramas.exported(record.id); download(blob, `${n}.json`); }), bin));
    return element;
  }

  // -------------------------------------------------------------- settings
  #settings() {
    const { game } = this, { settings } = game;
    const row = (label, control, low, high) => h('label.row', {}, h('span', {}, label), low && h('small', {}, low), control, high && h('small', {}, high));
    const slider = (name, min, max, label, low, high) => {
      const input = h('input', { type: 'range', min, max, step: (max - min) / 100, value: settings[name], oninput: () => game.set(name, +input.value) });
      return row(label, input, low, high);
    };
    const choice = (label, options, current, choose) => {
      const buttons = options.map(([text, value]) => h('button', { type: 'button', 'aria-pressed': value === current, onclick: () => { choose(value); buttons.forEach((b, i) => setPressed(b, options[i][1] === value)); } }, text));
      return h('div.row', { role: 'group', 'aria-label': label }, h('span', {}, label), h('div.segments', {}, buttons));
    };
    const onOff = (name, label) => choice(label, [['Off', false], ['On', true]], !!settings[name], (v) => game.set(name, v));
    const quality = Object.entries(QUALITY).find(([, q]) => Object.entries(q).every(([k, v]) => settings[k] === v))?.[0];
    const toggles = [['clouds', 'Clouds'], ['grass', 'Long grass']].filter(([name]) => name in settings);
    return [h('div.columns', {},
      h('section', {}, h('h2', {}, 'View'),
        slider('fov', 1, 40, 'Perspective', 'Isometric', 'Drone'), slider('outline', 0, 1, 'Outlines', 'None', 'Strong'), slider('tilt', 0, 1, 'Miniature blur', 'None', 'Strong'), slider('glow', 0, 1, 'Halos round lights', 'None', 'Strong'),
        choice('Picture', Object.keys(QUALITY).map((q) => [q, q]), quality, (q) => { for (const [k, v] of Object.entries(QUALITY[q])) game.set(k, v); }),
        toggles.map(([name, label]) => onOff(name, label))),
      h('section', {}, h('h2', {}, 'Sound'), slider('volume', 0, 1, 'Everything'), slider('engines', 0, 1, 'Machines'), slider('ambience', 0, 1, 'Surroundings'), slider('music', 0, 1, 'Music'),
        choice('Pitch follows the time-lapse', [['Gently', false], ['Exactly', true]], settings.strictPitch, (v) => game.set('strictPitch', v)),
        h('h2', {}, 'World'), choice('Traffic drives on the', [['Left', true], ['Right', false]], settings.driveLeft, (v) => game.set('driveLeft', v)),
        choice('A day lasts', [['2 min', 120], ['4 min', 240], ['10 min', 600], ['For ever', 0]], settings.dayLength, (v) => game.set('dayLength', v))))];
  }

  // -------------------------------------------------------------- help
  #help() {
    const mac = /Mac|iPad|iPhone/.test(navigator.platform);
    return [h('p.lead', {}, 'There is nothing to win here. Put machines on the land, give them a road, a quay or a pit, and watch them get on with it. Everything can be undone.'),
      h('div.columns.keys', {}, KEYS.map(([title, keys]) => h('section', {}, h('h2', {}, title), h('dl', {}, keys.flatMap(([k, what]) => [h('dt', {}, mac ? k : k.replaceAll('⇧⌘', 'Ctrl Shift ').replaceAll('⌘', 'Ctrl ').replaceAll('⇧', 'Shift ')), h('dd', {}, what)]))))),
      h('button.text', { type: 'button', onclick: () => { this.close(); this.ui.hints.start(); } }, icon('hand'), 'Show the first hints again')];
  }
}

const photo = (blob) => {
  if (!blob) return svg(ART.valley, '0 4 64 44', 'art');
  const url = URL.createObjectURL(blob), img = h('img', { src: url, alt: '', onload: () => URL.revokeObjectURL(url) });
  return img;
};
function ago(at) {
  const minutes = (Date.now() - at) / 60000, format = new Intl.RelativeTimeFormat('en-GB', { numeric: 'auto' });
  return minutes < 1.5 ? 'Just now' : minutes < 60 ? format.format(-Math.round(minutes), 'minute') : minutes < 1440 ? format.format(-Math.round(minutes / 60), 'hour') : format.format(-clamp(Math.round(minutes / 1440), 1, 999), 'day');
}
