// The strip above the bar: what is in the hand, and how it can be different (colour, look, heading, brush size and shape).
import { SCHEMES, paintsOf } from '../palette.js';
import { LINES } from '../network.js';
import { store } from '../util.js';
import { inRows } from '../align.js';
import { h, button } from './dom.js';

export const MIN = 3, MAX = 70;       // brush radius, metres

/** Round colour buttons for the schemes an entry comes in. */
export function dots(entry, current, choose) {
  const paints = paintsOf(entry);
  if (!entry.paints || paints.length < 2) return null;
  const name = (p) => p.split('-').at(-1);
  return h('div.dots', { role: 'group', 'aria-label': 'Colour' }, paints.map((p) => {
    const [paint, body, , trim] = SCHEMES[p], second = body === paint ? trim : body;
    return h('button.dot', { type: 'button', 'aria-label': name(p), 'data-tip': name(p)[0].toUpperCase() + name(p).slice(1), 'aria-pressed': p === current, style: `--a: ${paint}; --b: ${second}`, onclick: () => choose(p) });
  }));
}

export class Hand {
  constructor(ui) {
    this.ui = ui;
    this.game = ui.game;
    this.element = h('div.strip.panel', { role: 'toolbar', 'aria-label': 'In the hand' });
    this.finish = null;
    this.game.on('tool', () => this.show());
    this.show();
  }

  show() {
    const { game: { tools }, element } = this, { tool } = tools;
    this.finish = null;
    element.hidden = !tool;
    if (!tool) return;
    const parts = { place: () => this.#thing(tool.entry), land: () => this.#brush(tool), paint: () => this.#brush(tool), line: () => this.#line(tool), erase: () => [h('span.note', {}, 'Click or sweep over things to remove them')] }[tool.kind]();
    element.replaceChildren(...parts.filter(Boolean), button('close', 'Put away', () => tools.use(null), { key: 'Esc' }));
  }

  #thing(entry) {
    const { tools } = this.game, many = entry.scatter ? 'Drag to plant many' : inRows(entry) ? 'Drag for a row' : null, touch = matchMedia('(pointer: coarse)').matches;
    return [h('b', {}, entry.name), many && (!touch || entry.scatter) && h('span.note', {}, entry.scatter && entry.group !== 'nature' ? 'Drag for a row' : many), dots(entry, this.ui.bar.paintOf(entry), (p) => this.color(p)),
      entry.variants?.length ? button('look', 'Another look', () => tools.look(), { key: 'B' }) : null,
      button('left', 'Turn left', () => tools.rotate(Math.PI / 4), { key: 'R' }), button('right', 'Turn right', () => tools.rotate(-Math.PI / 4), { key: 'T' })];
  }
  #brush(tool) {
    const { brush } = this.ui.bar, steps = 100, out = h('output', {}, `${Math.round(brush.radius * 2)} m`);
    const size = h('input', { type: 'range', min: 0, max: steps, 'aria-label': 'Brush size', 'data-tip': 'Brush size', 'data-key': '[ ]', value: Math.log(brush.radius / MIN) / Math.log(MAX / MIN) * steps,
      oninput: () => this.#set({ radius: MIN * (MAX / MIN) ** (size.value / steps) }, false) });
    this.out = out;
    const box = tool.shape === 'box', shape = (name, label) => button(name, label, () => this.#set({ shape: name }), { 'aria-pressed': tool.shape === name });
    return [h('b', {}, this.ui.bar.face(tool.kind === 'land' ? 'land' : 'ground').name), ...(box ? [h('span.note', {}, 'Drag from corner to corner')] : [h('i.dotmark'), size, h('i.dotmark.big'), out]), h('div.segments', {}, shape('round', 'Round brush'), shape('box', 'Drag a rectangle'))];
  }
  #line(tool) {
    const { tools } = this.game;
    this.finish = button('done', 'Finish here', () => { tools.leave(); tools.finishLine(); }, { key: '↵' });
    return [h('b', {}, LINES[tool.type].name), h('span.note', {}, 'Click from corner to corner, or draw it in one go'), this.finish];
  }
  update() { if (this.finish) this.finish.hidden = !(this.game.tools.stroke?.length > 1); }

  #set(values, redraw = true) {
    const { tools } = this.game, { brush } = this.ui.bar;
    Object.assign(brush, values);
    store('brush', brush);
    if (tools.tool?.radius) Object.assign(tools.tool, brush);
    if (redraw) this.show();
    else this.out.textContent = `${Math.round(brush.radius * 2)} m`;
    if (tools.pointer.over) tools.move(tools.pointer.x, tools.pointer.y);
  }
  /** Keys [ and ]. */
  resize(direction) {
    const { radius } = this.ui.bar.brush;
    if (this.game.tools.tool?.radius) this.#set({ radius: Math.min(MAX, Math.max(MIN, radius * 1.2 ** direction)) });
  }

  color(scheme) {
    const { tools, selected } = this.game, entry = tools.tool?.entry;
    if (!entry) return selected && tools.recolor(scheme);
    tools.paintChoice[entry.id] = scheme;
    if (tools.hand) tools.recolor(scheme);
    this.ui.bar.repaint(entry);
    this.show();
  }
  /** The next colour of what is in the hand or selected. */
  nextColor() {
    const { tools, selected } = this.game, entry = tools.tool?.entry ?? (!tools.tool && selected?.entry);
    if (!entry?.paints) return;
    const paints = paintsOf(entry), now = tools.tool ? this.ui.bar.paintOf(entry) : selected.model.scheme;
    this.color(paints[(paints.indexOf(now) + 1) % paints.length]);
  }
}
