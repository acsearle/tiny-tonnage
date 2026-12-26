// The bar at the bottom: tools on the left, then one slot per group of the catalogue that shows the member used last.
//
// Click a slot: take that member, and a panel with the whole group opens above it; rest on it to see the panel only.
// A choice is { id, group, name, search, picture(), tool, entry? }, the same for machines, land tools, ground and lines, so
// panels and search treat them alike.  Choices can also be dragged straight out of the bar onto the land.
import { SURFACES } from '../world.js';
import { LINES } from '../network.js';
import { store, stored } from '../util.js';
import { h, icon, svg, setPressed } from './dom.js';
import { groundPicture, linePicture } from './icons.js';
import { GROUPS, TITLES, sectionsOf, searchText } from './sections.js';

const LAND = { raise: 'Raise', lower: 'Lower', smooth: 'Smooth', flatten: 'Flatten', terrace: 'Quarry terraces', water: 'Water' };
const NAMES = { way: 'Roads and rails', line: 'Belts, pipes and fences' };
const REST = 170, LINGER = 260;       // ms on a slot before its panel opens; ms after leaving before it closes
const capital = (s) => s[0].toUpperCase() + s.slice(1);

export class Bar {
  constructor(ui) {
    this.ui = ui;
    this.game = ui.game;
    this.faces = stored('faces') ?? {};
    this.recent = stored('recent') ?? [];
    this.brush = stored('brush') ?? { radius: 12, shape: 'round' };
    this.panel = null;                // { group, slot, element, sticky }
    this.timer = 0;
    this.#collect();

    const { tools, world } = this.game;
    this.hand = this.#plain('hand', 'Hand: select, move, look around', 'Esc', () => tools.use(null));
    this.eraser = this.#plain('erase', 'Remove things and lines', 'X', () => tools.use({ kind: 'erase' }));
    this.undo = h('button.small', { type: 'button', 'aria-label': 'Undo', 'data-tip': 'Undo', 'data-key': '⌘Z', onclick: () => ui.undo() }, icon('undo'));
    this.redo = h('button.small', { type: 'button', 'aria-label': 'Redo', 'data-tip': 'Redo', 'data-key': '⇧⌘Z', onclick: () => ui.redo() }, icon('redo'));
    this.slots = new Map([...this.groups.keys()].map((g) => [g, this.#slot(g)]));
    this.order = [...this.slots.keys()].filter((g) => GROUPS[g]);          // those with number keys
    this.order.forEach((g, i) => { if (i < 16) this.slots.get(g).dataset.key = i < 10 ? (i + 1) % 10 : `⇧${i - 9}`; });
    this.searchSlot = h('button.slot.find', { type: 'button', 'aria-label': 'Search', 'data-tip': 'Search everything', 'data-key': '/', onclick: () => this.search() }, icon('search'));
    const slot = (g) => this.slots.get(g);
    this.element = h('nav.bar.panel', { 'aria-label': 'Things and tools' },
      h('div.history', {}, this.undo, this.redo), this.hand, slot('land'), slot('ground'), slot('lines'), this.eraser,
      h('div.gap'), h('div.groups', {}, this.order.map(slot)), h('div.gap'), this.searchSlot);
    this.element.style.setProperty('--groups', this.order.length);
    this.element.addEventListener('keydown', (e) => this.#walkBar(e));
    const history = () => { this.undo.disabled = !world.past.length; this.redo.disabled = !world.future.length; };
    world.on('edit', history); world.on('load', history); history();
    this.game.on('tool', () => this.#show());
    this.game.on('place', (actor) => this.#remember(actor.entry.id));
    this.game.on('paint', (actor) => this.#face(actor.entry.group));
    this.#show();
  }

  // -------------------------------------------------------------- what there is to choose
  #collect() {
    this.choices = new Map();
    this.groups = new Map();
    const add = (choice) => {
      this.choices.set(choice.id, choice);
      if (!this.groups.has(choice.group)) this.groups.set(choice.group, []);
      this.groups.get(choice.group).push(choice);
    };
    for (const [mode, name] of Object.entries(LAND)) {
      add({ id: `land:${mode}`, group: 'land', name, search: searchText(`${name} land`), picture: () => icon(mode), tool: () => ({ kind: 'land', mode, ...this.brush }) });
    }
    for (const surface of SURFACES) {
      add({ id: `ground:${surface}`, group: 'ground', name: capital(surface), search: searchText(`${surface} ground paint`), picture: () => svg(groundPicture(surface), '0 0 64 46', 'art'), tool: () => ({ kind: 'paint', surface, ...this.brush }) });
    }
    for (const [type, { name, group }] of Object.entries(LINES)) {
      add({ id: `lines:${type}`, group: 'lines', section: NAMES[group] ?? 'Other lines', name, search: searchText(`${name} line`),
        picture: () => svg(linePicture(type), '0 0 64 46', 'art'), tool: () => ({ kind: 'line', type }) });
    }
    for (const group of Object.keys(GROUPS)) for (const entry of this.game.catalog.values()) if (entry.group === group) {
      add({ id: entry.id, group, entry, name: entry.name, search: searchText(entry.name, TITLES[group]), picture: () => this.ui.thumbs.image(entry, this.paintOf(entry)), tool: () => ({ kind: 'place', entry }) });
    }
  }
  paintOf(entry) { return this.game.tools.paintChoice[entry.id] ?? entry.paints?.[0]; }
  sections(group) {
    const list = this.groups.get(group);
    if (GROUPS[group]) return sectionsOf(group, list.map((c) => c.entry)).map(([title, entries]) => [title, entries.map((e) => this.choices.get(e.id))]);
    const titles = [...new Set(list.map((c) => c.section))];
    return titles.length < 2 ? [[null, list]] : titles.map((t) => [t, list.filter((c) => c.section === t)]);
  }
  face(group) { return this.choices.get(this.faces[group]) ?? this.groups.get(group)[0]; }

  /** Take something into the hand and make it the face of its group. */
  choose(choice) {
    this.faces[choice.group] = choice.id;
    store('faces', this.faces);
    this.game.tools.use(choice.tool());
  }
  #remember(id) {
    this.recent = [id, ...this.recent.filter((r) => r !== id)].slice(0, 12);
    store('recent', this.recent);
  }

  // -------------------------------------------------------------- slots
  #plain(name, label, key, onclick) {
    return h('button.slot.plain', { type: 'button', 'aria-label': label, 'data-tip': label, 'data-key': key, onclick: () => { this.close(); onclick(); } }, icon(name));
  }
  #slot(group) {
    const title = { land: 'Land', ground: 'Ground', lines: 'Lines' }[group] ?? GROUPS[group];
    const slot = h(`button.slot${GROUPS[group] ? '.thing' : ''}`, { type: 'button', 'aria-haspopup': 'true', 'aria-expanded': 'false' }, h('span.picture'), h('span.label', {}, title), h('span.more', {}, icon('up')));
    slot.dataset.group = group;
    let touch = false;
    slot.onpointerenter = (e) => { if (e.pointerType === 'mouse' && !e.buttons) this.#hover(group, e); };
    slot.onpointermove = (e) => { if (e.pointerType === 'mouse' && this.timer && this.#rising(e)) this.#hover(group, e); };
    slot.onpointerleave = () => this.#leave();
    slot.onpointerdown = (e) => { touch = e.pointerType !== 'mouse'; this.#drag(e, this.face(group)); };
    slot.onclick = (e) => {
      const again = this.panel?.group === group && this.panel.sticky;
      this.choose(this.face(group));
      if (again) this.close();
      else if (touch || !e.detail) this.open(group, { sticky: true, focus: !e.detail });
      else if (this.panel?.group !== group) this.open(group);
    };
    this.#dress(slot, group);
    return slot;
  }
  #dress(slot, group) {
    const face = this.face(group);
    slot.firstChild.replaceChildren(face.picture());
    slot.setAttribute('aria-label', `${slot.children[1].textContent}: ${face.name}`);
  }
  repaint(entry) { this.#face(entry.group); }
  #face(group) { const slot = this.slots.get(group); if (slot) this.#dress(slot, group); }
  #show() {
    const { tool } = this.game.tools;
    const id = !tool ? null : tool.kind === 'place' ? tool.entry.id : tool.kind === 'land' ? `land:${tool.mode}` : tool.kind === 'paint' ? `ground:${tool.surface}` : tool.kind === 'line' ? `lines:${tool.type}` : null;
    const active = this.choices.get(id);
    if (active && this.faces[active.group] !== id) { this.faces[active.group] = id; store('faces', this.faces); }
    for (const [group, slot] of this.slots) setPressed(slot, active?.group === group);
    if (active) this.#face(active.group);
    setPressed(this.hand, !tool);
    setPressed(this.eraser, tool?.kind === 'erase');
  }
  #walkBar(e) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step && e.key !== 'ArrowUp') return;
    e.preventDefault();
    if (e.key === 'ArrowUp') { if (e.target.dataset.group) this.open(e.target.dataset.group, { sticky: true, focus: true }); return; }
    const all = [...this.element.querySelectorAll('button:not(:disabled)')];
    all[(all.indexOf(e.target) + step + all.length) % all.length].focus();
  }

  // -------------------------------------------------------------- opening and closing panels
  /** On the way from a slot up into its panel the pointer may cross other slots: those wait. */
  #rising(e) { return e.movementY < 0 && Math.abs(e.movementY) > Math.abs(e.movementX) * 0.5; }
  #hover(group, e) {
    clearTimeout(this.timer);
    if (this.panel?.group === group) { this.timer = 0; return; }
    if (this.panel?.sticky) return;
    this.timer = setTimeout(() => { this.timer = 0; this.open(group); }, this.panel ? (this.#rising(e) ? 300 : 60) : REST);
  }
  #leave() {
    clearTimeout(this.timer);
    this.timer = 0;
    if (this.panel && !this.panel.sticky) this.timer = setTimeout(() => { this.timer = 0; this.close(); }, LINGER);
  }

  open(group, { sticky = false, focus = false } = {}) {
    this.close();
    const slot = this.slots.get(group), sections = this.sections(group), list = sections.flatMap(([, l]) => l), face = this.face(group);
    this.ui.thumbs.want(list.filter((c) => c.entry).map((c) => [c.entry, this.paintOf(c.entry)]));
    const body = sections.map(([title, choices]) => [title && h('h3', {}, title), h('div.tiles', {}, choices.map((c) => this.#tile(c, c === face)))]);
    this.#raise(group, slot, h('h2', {}, TITLES[group] ?? { land: 'Shape the land', ground: 'Paint the ground', lines: 'Draw a line' }[group]), h('div.scroll', {}, body), list.length, sticky);
    const current = this.panel.element.querySelector('.tile[aria-current]');
    if (current && face !== this.groups.get(group)[0]) { const { parentElement: tiles } = current, scroll = tiles.parentElement, bottom = current.offsetTop + current.offsetHeight; if (bottom > scroll.clientHeight) scroll.scrollTop = bottom - scroll.clientHeight / 2 - 50; }
    if (focus) current?.focus({ preventScroll: true });
  }
  #raise(group, slot, head, body, count, sticky, kind = '') {
    const fit = Math.floor((innerWidth - 60) / 122), columns = Math.min(fit, count <= 4 ? 1 : count <= 8 ? 2 : count <= 12 ? 3 : count <= 20 ? 4 : count <= 32 ? 5 : 7);
    const element = h(`div.popup.panel${kind}`, { role: 'dialog', 'aria-label': head.textContent || 'Search', style: `--columns: ${columns}` }, head, body);
    element.onpointerenter = () => { clearTimeout(this.timer); this.timer = 0; };
    element.onpointerleave = () => this.#leave();
    element.onkeydown = (e) => this.#walk(e);
    this.panel = { group, slot, element, sticky };
    this.ui.root.append(element);
    slot.setAttribute('aria-expanded', 'true');
    const r = slot.getBoundingClientRect(), w = element.offsetWidth, middle = r.left + r.width / 2, left = Math.max(10, Math.min(innerWidth - w - 10, middle - w / 2));
    element.style.left = `${left}px`;
    element.style.bottom = `${innerHeight - this.element.getBoundingClientRect().top + 8}px`;
    element.style.setProperty('--nose', `${Math.max(22, Math.min(w - 22, middle - left))}px`);
    this.ui.root.classList.add('choosing');
  }
  close() {
    clearTimeout(this.timer);
    this.timer = 0;
    if (!this.panel) return false;
    const { element, slot } = this.panel;
    if (element.contains(document.activeElement)) this.ui.canvas.focus();
    element.remove();
    slot.setAttribute('aria-expanded', 'false');
    this.panel = null;
    this.ui.root.classList.remove('choosing');
    return true;
  }

  #tile(choice, current) {
    const pick = () => { this.choose(choice); this.close(); };
    const tile = h('button.tile', { type: 'button', 'aria-current': current, onclick: pick, onpointerdown: (e) => this.#drag(e, choice) }, h('span.picture', {}, choice.picture()), h('span.name', {}, choice.name));
    tile.pick = pick;
    return tile;
  }
  /** Arrow keys go to the nearest tile in that direction. */
  #walk(e) {
    const dir = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    const typing = e.target.matches('input');
    if (e.key === 'Enter' && typing) { e.preventDefault(); this.panel.element.querySelector('.tile')?.pick(); return; }
    if (!dir || (typing && !dir[1])) return;
    e.preventDefault();
    const tiles = [...this.panel.element.querySelectorAll('.tile')];
    if (typing) return void tiles[0]?.focus();
    const center = (t) => { const r = t.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }, [x, y] = center(e.target);
    let best = null, least = Infinity;
    for (const t of tiles) {
      const [a, b] = center(t), along = (a - x) * dir[0] + (b - y) * dir[1], across = Math.abs((a - x) * dir[1]) + Math.abs((b - y) * dir[0]);
      if (along > 4 && along + across * 3 < least) { best = t; least = along + across * 3; }
    }
    if (best) best.focus();
    else if (dir[1] < 0) this.panel.element.querySelector('input')?.focus();
  }

  /** A number key: open the group with the member used last in the hand; again: go to the next member. */
  number(i) {
    const group = this.order[i];
    if (!group) return;
    if (this.panel?.group === group) {
      const tiles = [...this.panel.element.querySelectorAll('.tile')], at = tiles.findIndex((t) => t === document.activeElement);
      return tiles[(at + 1) % tiles.length].focus();
    }
    this.choose(this.face(group));
    this.open(group, { sticky: true, focus: true });
  }

  // -------------------------------------------------------------- dragging out of the bar
  #drag(e, choice) {
    if (e.button) return;
    const { tools } = this.game, { canvas } = this.ui, id = e.pointerId, from = [e.clientX, e.clientY];
    let out = false;
    const over = (ev) => document.elementFromPoint(ev.clientX, ev.clientY) === canvas;
    const move = (ev) => {
      if (ev.pointerId !== id) return;
      if (!out && over(ev) && Math.hypot(ev.clientX - from[0], ev.clientY - from[1]) > 14) { out = true; this.choose(choice); this.close(); }
      if (out) { if (over(ev)) tools.move(ev.clientX, ev.clientY); else tools.leave(); }
    };
    const end = (ev) => {
      if (ev.pointerId !== id) return;
      for (const [type, fn] of [['pointermove', move], ['pointerup', end], ['pointercancel', end]]) removeEventListener(type, fn);
      if (!out || !choice.entry) return;
      if (ev.type === 'pointerup' && over(ev)) { tools.down(ev.clientX, ev.clientY, 0); tools.up(); }
      if (ev.pointerType === 'touch') tools.leave();
      tools.use(null);                                              // dragged: just this one
    };
    for (const [type, fn] of [['pointermove', move], ['pointerup', end], ['pointercancel', end]]) addEventListener(type, fn);
  }

  // -------------------------------------------------------------- search
  search() {
    if (this.panel?.group === 'search') return void this.close();
    this.close();
    const results = h('div.scroll'), input = h('input', { type: 'text', placeholder: 'Search machines, buildings, tools…', 'aria-label': 'Search', autocomplete: 'off', spellcheck: 'false' });
    const show = () => {
      const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
      let title = null, found;
      if (!words.length) {
        found = this.recent.map((id) => this.choices.get(id)).filter(Boolean);
        title = found.length ? 'Used lately' : 'How about';
        if (!found.length) found = this.order.map((g) => this.face(g));
      } else {
        const rank = (c) => {
          let total = 0;
          for (const w of words) {
            const at = ` ${c.name.toLowerCase()}`.indexOf(` ${w}`), any = c.search.indexOf(w);
            if (any < 0) return -1;
            total += at === 0 ? 4 : at > 0 ? 3 : (any === 0 || /\W/.test(c.search[any - 1])) ? 2 : 1;
          }
          return total + (c.entry?.speed ? 1.5 : 0);              // machines before the buildings named after them
        };
        found = [...this.choices.values()].map((c) => [rank(c), c]).filter(([r]) => r > 0).sort((a, b) => b[0] - a[0]).slice(0, 48).map(([, c]) => c);
      }
      this.ui.thumbs.want(found.filter((c) => c.entry).map((c) => [c.entry, this.paintOf(c.entry)]));
      results.replaceChildren(...(title ? [h('h3', {}, title)] : []), found.length ? h('div.tiles', {}, found.map((c) => this.#tile(c, false))) : h('p.none', {}, 'Nothing by that name. Try “crane”, “tree” or “rail”.'));
      results.scrollTop = 0;
    };
    input.oninput = show;
    this.#raise('search', this.searchSlot, h('div.query', {}, icon('search'), input), results, 16, true, '.searching');
    show();
    input.focus();
  }
}
