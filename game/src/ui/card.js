// The card next to the selected thing, and the camera that follows it.
import * as THREE from 'three';
import { h, button, setPressed } from './dom.js';
import { dots } from './hand.js';
import { canPark } from '../tools.js';

const ENGINES = new Set(['train', 'boat', 'ship']);
/** Moves about, so that the camera can follow it. */
export const roams = ({ brain, speed }) => ENGINES.has(brain) || !!speed;
export const hasHorn = (entry) => roams(entry) && entry.brain !== 'walker';

export class Card {
  constructor(ui) {
    this.ui = ui;
    this.game = ui.game;
    this.following = null;            // actor
    this.at = null;                   // where the camera was put last
    this.element = h('div.card.panel', { role: 'toolbar', hidden: true });
    const { game } = this;
    game.on('select', () => { if (this.following && game.selected !== this.following && !ui.watching) this.follow(null); this.show(); });
    game.on('paint', () => this.show());
    game.on('delete', (actor) => { if (actor === this.following) this.follow(null); });
    game.on('pick', () => this.follow(null));
    game.on('frame', () => this.#track());
  }

  show() {
    const { game, element } = this, { tools } = game, actor = game.selected;
    element.hidden = !actor;
    if (!actor) return;
    const { entry } = actor;
    this.top = this.rise = heightNow(actor);
    this.age = 0;
    element.setAttribute('aria-label', entry.name);
    this.followButton = button('follow', 'Follow with the camera', () => this.follow(this.following ? null : actor), { key: 'F' });
    setPressed(this.followButton, this.following === actor);
    element.replaceChildren(h('header', {}, h('b', {}, entry.name), button('close', 'Close', () => game.select(null), { key: 'Esc' })),
      dots(entry, actor.model.scheme, (p) => tools.recolor(p)) ?? '',
      h('div.row', {},
        hasHorn(entry) && button('horn', 'Sound the horn', () => game.emit('horn', actor), { key: 'H' }),
        roams(entry) && this.followButton,
        canPark(entry) && parkButton(actor, () => tools.park()),
        entry.variants?.length > 0 && button('look', 'Another look', () => tools.look(), { key: 'B' }),
        button('left', 'Turn', () => tools.rotate(Math.PI / 4), { key: 'R' }),
        button('copy', 'Another one of these', () => tools.copy(), { key: 'C' }),
        button('bin', 'Remove', () => tools.remove(), { key: 'X' })));
    this.width = element.offsetWidth; this.height = element.offsetHeight;
  }

  /** Keep the card above the thing, inside the window and clear of the bars. */
  update() {
    const actor = this.game.selected;
    if (!actor || this.element.hidden) return;
    const { view } = this.game;
    if (++this.age % 15 === 0) this.rise = Math.max(this.rise, heightNow(actor));      // a boom that comes down does not take the card along
    this.top += (this.rise - this.top) * 0.06;
    p.set(actor.x, actor.y + actor.hover + this.top, actor.z).project(view.camera);
    const x = (p.x + 1) / 2 * view.width - this.width / 2, y = (1 - p.y) / 2 * view.height - this.height - 14, floor = this.ui.bar.element.getBoundingClientRect().top;
    const left = Math.max(12, Math.min(view.width - this.width - 12, x)), hint = this.ui.hints.element.getBoundingClientRect();                       // empty while hidden
    const least = left < hint.right && left + this.width > hint.left ? hint.bottom + 8 : left + this.width > view.width - 480 ? 76 : 12;
    const top = Math.max(least, Math.min(floor - this.height - 12, y));
    this.element.style.transform = `translate(${left.toFixed(1)}px, ${top.toFixed(1)}px)`;
    this.element.style.visibility = this.game.tools.hand ? 'hidden' : '';
  }

  follow(actor) {
    this.following = actor;
    this.at = null;
    if (this.followButton) setPressed(this.followButton, !!actor && actor === this.game.selected);
  }
  /** Moving the view by hand lets go; zooming and turning do not. */
  #track() {
    const { following: a, at, game: { view } } = this, { goal, limit } = view;
    if (!a) return;
    if (at && at.mpp === goal.mpp && Math.hypot(goal.x - at.x, goal.z - at.z) > 0.5) return this.follow(null);
    goal.x = Math.max(-limit, Math.min(limit, a.x)); goal.z = Math.max(-limit, Math.min(limit, a.z));
    view.sliding = false;
    this.at = { x: goal.x, z: goal.z, mpp: goal.mpp };
  }
}
const p = new THREE.Vector3();

function parkButton(actor, onclick) {
  const e = button('park', actor.parked ? 'Let it drive off' : 'Park it here', onclick, { key: 'K' });
  setPressed(e, actor.parked);
  return e;
}

/** Of the highest corner of its parts above the ground it stands on.  What goes round for ever, like the blades of a windmill, counts
 *  as the whole circle that it sweeps, or the card would bob with every blade. */
function heightNow({ model: { parts, kit, joints }, y }) {
  const wheels = new Set(Object.values(joints).filter((j) => j.turns && j.type !== 'yaw' && j.min === -Infinity).map((j) => j.node));
  let top = 0;
  for (const { node, geometry } of parts) {
    const { matrixWorld: { elements: m } } = node, { min, max } = kit.geometry(geometry).boundingBox;
    let hub = node;
    while (hub && !wheels.has(hub)) hub = hub.parent;
    const reach = hub ? Math.max(-min.x, max.x, -min.y, max.y, -min.z, max.z) + p.setFromMatrixPosition(node.matrixWorld).distanceTo(q.setFromMatrixPosition(hub.matrixWorld)) : 0;
    top = Math.max(top, hub ? q.y + reach - y
      : m[13] + Math.max(m[1] * min.x, m[1] * max.x) + Math.max(m[5] * min.y, m[5] * max.y) + Math.max(m[9] * min.z, m[9] * max.z) - y);
  }
  return top;
}
const q = new THREE.Vector3();
