// The user interface.  install(game) builds it once; game.ui is the way in for the others.
//
//   bar.js      slots, panels of machines and tools, search        hand.js   strip for what is in the hand
//   card.js     the selected thing, following it                   clock.js  time, photo, watching
//   menu.js     dioramas, settings, help                           hints.js  messages and first steps
//   thumbs.js   pictures of catalogue items                        dioramas.js, presets.js, idb.js   saved scenes and new land
//
// Emits besides the events in game.js: 'watch' (on), 'diorama' ({ id, name }).  Anyone may emit 'message' (text) to show a line.
// Keys that belong to the camera and the tools are in input.js; those that open or press something here are below.
import './style.css';
import { h, installTips } from './dom.js';
import { Thumbs } from './thumbs.js';
import { Bar } from './bar.js';
import { Hand } from './hand.js';
import { Card, roams } from './card.js';
import { Clock } from './clock.js';
import { Menu } from './menu.js';
import { Hints } from './hints.js';
import { Dioramas } from './dioramas.js';

export function install(game) { game.ui = new UI(game); }

class UI {
  constructor(game) {
    this.game = game;
    this.root = document.getElementById('ui');
    this.canvas = document.getElementById('view');
    this.watching = false;
    this.thumbs = new Thumbs(game);
    this.dioramas = new Dioramas(this);
    this.bar = new Bar(this);
    this.hand = new Hand(this);
    this.card = new Card(this);
    this.clock = new Clock(this);
    this.menu = new Menu(this);
    this.hints = new Hints(this);
    this.root.append(this.card.element, this.clock.element, h('div.dock', {}, this.hand.element, this.bar.element), h('div.top', {}, this.hints.element, this.hints.toast), this.menu.element, this.clock.back, this.clock.flash);
    installTips(this.root);
    this.#pointers();
    addEventListener('keydown', (e) => { if (this.#key(e)) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
    addEventListener('dragover', (e) => e.preventDefault());
    addEventListener('drop', (e) => { e.preventDefault(); if (e.dataTransfer.files[0]) this.menu.importFile(e.dataTransfer.files[0]); });
    addEventListener('resize', () => this.bar.close());
    const loop = () => { requestAnimationFrame(loop); this.hand.update(); this.card.update(); this.clock.update(); this.canvas.dataset.grip = game.tools.grip ?? ''; };
    requestAnimationFrame(loop);
  }

  /** Called by main.js instead of loading an empty world.  A page opened with ?empty starts with one all the same (tests). */
  async start() {
    if (new URLSearchParams(location.search).has('empty')) return false;
    await this.dioramas.start();
    setTimeout(() => { if (this.game.settings.showHelp) this.hints.start(); }, 1800);
    return true;
  }

  undo() { const label = this.game.world.undo(); if (label) this.game.emit('undo', label); }
  redo() { const label = this.game.world.redo(); if (label) this.game.emit('redo', label); }

  #pointers() {
    const { root, canvas, bar, clock } = this;
    // the mouse does not move the keyboard focus out of the scene
    root.addEventListener('mousedown', (e) => { if (!e.target.closest('input, dialog')) e.preventDefault(); });
    root.addEventListener('contextmenu', (e) => { if (!e.target.closest('input')) e.preventDefault(); });
    canvas.addEventListener('pointerdown', () => { if (bar.panel) bar.close(); }, true);
    // while watching, dragging moves the view and a click brings everything back
    let press = null;
    canvas.addEventListener('pointerdown', (e) => { press = [e.clientX, e.clientY]; }, true);
    addEventListener('pointerup', (e) => {
      if (this.watching && press && Math.hypot(e.clientX - press[0], e.clientY - press[1]) < 5) { clock.watch(false); this.game.select(null); }
      press = null;
    });
    addEventListener('pointermove', () => this.stir());
  }

  /** The pointer moved: show it, and the way back from watching, for a while. */
  stir() {
    document.body.classList.remove('resting');
    clearTimeout(this.idle);
    this.idle = setTimeout(() => document.body.classList.add('resting'), 2400);
  }

  /** True if the key was for the interface. */
  #key(e) {
    const { game, bar, hand, card, clock, menu } = this, { tools } = game, typing = e.target.matches?.('input[type=text]'), command = e.metaKey || e.ctrlKey;
    if (e.key === 'Escape') {
      if (menu.shown) return menu.close(), true;
      if (bar.close()) return true;
      if (this.watching) return clock.watch(false), true;
      return false;
    }
    if (command && e.code === 'KeyS') { this.dioramas.save(true).then((ok) => { if (ok) game.emit('message', this.dioramas.current?.kept ? 'Saved' : 'Nothing to save yet'); }); return true; }
    if (command && e.code === 'KeyO') return menu.open('Dioramas'), true;
    if (typing || command || e.altKey) return false;
    if (menu.shown) { if (e.code === 'KeyM') return menu.close(), true; return false; }
    const inside = this.root.contains(e.target);                  // Tab, Enter and Space do there what they do everywhere
    if (e.code === 'KeyU' || (e.key === 'Tab' && !inside)) return clock.watch(!this.watching), true;
    if (this.watching) return false;
    const digit = /^Digit(\d)$/.exec(e.code);
    if (digit) return bar.number((+digit[1] + 9) % 10 + (e.shiftKey ? 10 : 0)), true;
    switch (e.key === '/' || e.key === '?' ? e.key : e.code) {
      case '/': bar.search(); return true;
      case '?': menu.toggle('Help'); return true;
      case 'KeyM': menu.toggle(); return true;
      case 'KeyP': if (!e.repeat) clock.photo(); return true;
      case 'KeyJ': clock.toggleSound(); return true;
      case 'KeyN': clock.toggleCycle(); return true;
      case 'KeyV': hand.nextColor(); return true;
      case 'KeyB': tools.look(); return true;
      case 'KeyK': tools.park(); return true;
      case 'KeyG': bar.choose(bar.face('land')); return true;
      case 'KeyI': bar.choose(bar.face('ground')); return true;
      case 'KeyL': bar.choose(bar.face('lines')); return true;
      case 'KeyF': if (card.following) card.follow(null); else if (game.selected && roams(game.selected.entry)) card.follow(game.selected); return true;
      case 'KeyX': if (game.selected || tools.hand) return false; tools.use(tools.tool?.kind === 'erase' ? null : { kind: 'erase' }); return true;
      case 'BracketLeft': hand.resize(-1); return true;
      case 'BracketRight': hand.resize(1); return true;
      case 'Comma': clock.step(-1); return true;
      case 'Period': clock.step(1); return true;
      default: return false;
    }
  }
}
