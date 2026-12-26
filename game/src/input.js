// Mouse, touch and keyboard -> tools and camera.  Keys that open or press something of the interface: ui/index.js.
import { ISO_PITCH } from './render/view.js';
import { wrap } from './util.js';
import { hasHorn } from './ui/card.js';

const elsewhere = (e) => e.target.closest?.('#ui');           // the keyboard is busy in a panel

export function bindInput(game, canvas) {
  const { tools, view } = game, held = new Set(), touches = new Map();
  const mods = (e) => ({ shift: e.shiftKey, alt: e.altKey, ctrl: e.ctrlKey || e.metaKey, space: held.has('Space'), touch: e.pointerType === 'touch' });
  let pinch = null, dragged = false;                              // dragged: Space moved the view, so it does not pause

  canvas.addEventListener('contextmenu', (e) => e.preventDefault());
  canvas.addEventListener('pointerdown', (e) => {
    canvas.focus();
    canvas.setPointerCapture(e.pointerId);
    if (e.pointerType === 'touch') {
      touches.set(e.pointerId, [e.clientX, e.clientY]);
      if (touches.size === 2) {                                   // it was not meant for the tool after all
        if (tools.hand && !tools.hand.fresh) tools.cancel();
        if (tools.pointer.down?.moved < 9 && tools.stroke) { tools.stroke.pop(); if (!tools.stroke.length) tools.stroke = null; }
        tools.pointer.down = null;
        tools.leave();
        pinch = spread();
        return;
      }
      if (touches.size > 2) return;
      tools.move(e.clientX, e.clientY);                           // a finger does not hover: bring the hand here first
    }
    dragged ||= held.has('Space');
    tools.down(e.clientX, e.clientY, e.button, mods(e));
  });
  canvas.addEventListener('pointermove', (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, [e.clientX, e.clientY]);
    if (pinch && touches.size === 2) {
      const now = spread();
      view.pan(now.x - pinch.x, now.y - pinch.y);
      view.zoom(pinch.d / now.d, game.groundAt(now.x, now.y));
      view.goal.azimuth -= wrap(now.a - pinch.a);
      pinch = now;
      return;
    }
    tools.move(e.clientX, e.clientY, mods(e));
  });
  const up = (e) => {
    touches.delete(e.pointerId);
    if (pinch) { if (!touches.size) pinch = null; return; }
    const d = tools.pointer.down;
    if (d?.button === 2 && d.moved < 5) tools.cancel();
    tools.up();
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerleave', () => tools.leave());
  const spread = () => {
    const [[ax, ay], [bx, by]] = [...touches.values()];
    return { x: (ax + bx) / 2, y: (ay + by) / 2, d: Math.hypot(bx - ax, by - ay) || 1, a: Math.atan2(by - ay, bx - ax) };
  };

  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    const k = e.deltaMode ? 20 : 1;
    if (e.shiftKey) return void tools.rotate(Math.sign(e.deltaY || e.deltaX) * Math.PI / 12);
    // pinch arrives as ctrl + wheel; a plain wheel zooms too
    view.zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY * k)) * (e.ctrlKey ? 0.012 : 0.0022)), game.groundAt(e.clientX, e.clientY));
  }, { passive: false });

  addEventListener('keydown', (e) => {
    const command = e.metaKey || e.ctrlKey;
    if (elsewhere(e) && (!command || e.target.matches('input'))) return;
    if (command && e.code === 'KeyZ') { e.preventDefault(); if (tools.stroke && !e.shiftKey) return tools.unpoint(); const label = e.shiftKey ? game.world.redo() : game.world.undo(); if (label) game.emit(e.shiftKey ? 'redo' : 'undo', label); return; }
    if (command && e.code === 'KeyY') { e.preventDefault(); const label = game.world.redo(); if (label) game.emit('redo', label); return; }
    if (command || e.altKey) return;
    if (e.code === 'Space' && !e.repeat) dragged = false;
    held.add(e.code);
    const step = e.shiftKey ? Math.PI / 12 : Math.PI / 4;
    switch (e.code) {
      case 'KeyQ': view.goal.azimuth += Math.PI / 4; break;
      case 'KeyE': view.goal.azimuth -= Math.PI / 4; break;
      case 'KeyR': tools.rotate(step); break;
      case 'KeyT': tools.rotate(-step); break;
      case 'KeyC': tools.copy(); break;
      case 'PageUp': case 'PageDown': e.preventDefault(); tools.raise(e.code === 'PageUp' ? 2 : -2); break;
      case 'KeyH': if (game.selected && hasHorn(game.selected.entry)) game.emit('horn', game.selected); break;
      case 'Delete': case 'Backspace': case 'KeyX': tools.remove(); break;
      case 'Escape': tools.cancel(); break;
      case 'Enter': if (tools.stroke) tools.finishLine(); break;
      case 'Home': view.goal.pitch = ISO_PITCH; view.goal.azimuth = Math.round(view.goal.azimuth / (Math.PI / 2) - 0.5) * Math.PI / 2 + Math.PI / 4; break;
      case 'Space': e.preventDefault(); break;
      default: return;
    }
  });
  addEventListener('keyup', (e) => {
    if (e.code === 'Space' && held.has('Space') && !tools.pointer.down && !dragged && !elsewhere(e)) game.clock.paused = !game.clock.paused;
    held.delete(e.code);
  });
  addEventListener('blur', () => held.clear());
  game.on('frame', (dt) => {
    const v = 900 * dt * (held.has('ShiftLeft') || held.has('ShiftRight') ? 2.5 : 1);
    const x = (held.has('KeyA') || held.has('ArrowLeft')) - (held.has('KeyD') || held.has('ArrowRight'));
    const y = (held.has('KeyW') || held.has('ArrowUp')) - (held.has('KeyS') || held.has('ArrowDown'));
    if (x || y) view.pan(x * v, y * v);
    if (held.has('Equal') || held.has('NumpadAdd')) view.zoom(Math.exp(-1.6 * dt));
    if (held.has('Minus') || held.has('NumpadSubtract')) view.zoom(Math.exp(1.6 * dt));
  });
}
