// Small helpers for building the interface: h() makes elements, icon() the drawn icons, tips the tooltips.
import { ICONS } from './icons.js';

/** h('button.round', { onclick, 'aria-label': ... }, child, ...).  Functions become listeners; null and false are left out. */
export function h(name, attributes = {}, ...children) {
  const [tag, ...classes] = name.split('.'), e = document.createElement(tag || 'div');
  if (classes.length) e.className = classes.join(' ');
  for (const [k, v] of Object.entries(attributes)) {
    if (v === null || v === undefined || v === false) continue;
    if (typeof v === 'function') e[k] = v;
    else if (k === 'style') e.style.cssText = v;
    else e.setAttribute(k, v === true ? (k.startsWith('aria') ? 'true' : '') : v);
  }
  e.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return e;
}

export const svg = (markup, box = '0 0 24 24', name = 'icon') => {
  const holder = document.createElement('template');
  holder.innerHTML = `<svg class="${name}" viewBox="${box}" aria-hidden="true">${markup}</svg>`;
  return holder.content.firstChild;
};
export const icon = (name) => svg(ICONS[name]);

/** A button with an icon, a tooltip and, if it has one, its key. */
export const button = (name, label, onclick, { key, ...rest } = {}) =>
  h('button.tool', { type: 'button', 'aria-label': label, 'data-tip': label, 'data-key': key, onclick, ...rest }, icon(name));

export const setPressed = (e, on) => { e.setAttribute('aria-pressed', on); };

/** One tooltip for everything with data-tip. */
export function installTips(root) {
  const tip = h('div.tip', { role: 'tooltip' });
  root.append(tip);
  let over = null, timer = 0;
  const hide = () => { clearTimeout(timer); tip.classList.remove('on'); };
  root.addEventListener('pointerover', (e) => {
    const target = e.pointerType === 'touch' ? null : e.target.closest('[data-tip]');
    if (target === over) return;
    over = target;
    hide();
    if (!target) return;
    timer = setTimeout(() => {
      if (!target.isConnected) return;
      tip.replaceChildren(target.dataset.tip, ...(target.dataset.key ? [h('kbd', {}, target.dataset.key)] : []));
      const r = target.getBoundingClientRect(), w = tip.offsetWidth, below = r.top < 90 || !!target.closest('.card');
      tip.style.left = `${Math.max(8, Math.min(innerWidth - w - 8, r.left + r.width / 2 - w / 2))}px`;
      tip.style.top = `${below ? r.bottom + 9 : r.top - tip.offsetHeight - 9}px`;
      tip.classList.add('on');
    }, 380);
  });
  root.addEventListener('pointerleave', () => { over = null; hide(); });
  root.addEventListener('pointerdown', hide);
}

export const download = (blob, name) => {
  const a = h('a', { href: URL.createObjectURL(blob), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
};
