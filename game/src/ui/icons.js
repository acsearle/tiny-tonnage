// Every icon, drawn on a 24 x 24 grid with one round pen (see .icon in style.css).  class="fill" is solid.
import { LINES } from '../network.js';

const LAND = 'M3 19h18';
export const ICONS = {
  hand: '<path d="M8 12.5V6.2a1.6 1.6 0 0 1 3.2 0V11m0-6a1.6 1.6 0 0 1 3.2 0v6m0-4.4a1.6 1.6 0 0 1 3.2 0v7.6c0 3.9-2.3 6.3-5.8 6.3-2.7 0-4.2-1.2-5.5-3.4l-2.6-4.4c-.9-1.6 1.2-2.9 2.4-1.5L8 13.4"/>',
  raise: `<path d="${LAND}M5 19c3 0 3.6-6 7-6s4 6 7 6M12 9.5V3.5M9.2 6 12 3.2 14.8 6"/>`,
  lower: '<path d="M3 13h2.5c3 0 3.2 7 6.5 7s3.5-7 6.5-7H21M12 3v7M9.2 7.5 12 10.3l2.8-2.8"/>',
  smooth: '<path d="M3 17c3.5 0 4.5-5 9-5s5.5 5 9 5"/><path d="M4 9.5 7 7l2.5 2L12 5l2.5 4L17 7l3 2.5" stroke-dasharray=".1 3"/>',
  flatten: '<path d="M3 17h18M5 12.5h14M8 4.5v5M16 4.5v5M6 7.5l2 2 2-2M14 7.5l2 2 2-2"/>',
  terrace: '<path d="M3 19.5h4.5v-4.7H12v-4.7h4.5V5.5H21"/>',
  water: '<path d="M12 3.5c3.2 3.7 5.3 6.4 5.3 9.3a5.3 5.3 0 0 1-10.6 0c0-2.9 2.1-5.6 5.3-9.3Z"/><path d="M9.6 13.2a2.5 2.5 0 0 0 2 2.3"/>',
  paint: '<rect x="4" y="4" width="13" height="5.5" rx="1.6"/><path d="M17 6.7h3v5h-8v3"/><rect x="10.4" y="14.7" width="3.2" height="6" rx="1"/>',
  lines: '<path d="M5 20.5C5 13 9 11 9.5 3.5M19 20.5C19 13 15 11 14.5 3.5M12 6v2M12 11.5v2.5M12 17.5v3"/>',
  erase: '<path d="m14.2 4.6 5.2 5.2a1.7 1.7 0 0 1 0 2.4l-7.3 7.3H8.4l-3.8-3.8a1.7 1.7 0 0 1 0-2.4l7.2-8.7a1.7 1.7 0 0 1 2.4 0ZM9 9.2l6.6 6.7M8.5 19.5H20"/>',
  undo: '<path d="M8.5 5 4 9.5 8.5 14M4.5 9.5H14a5.2 5.2 0 0 1 0 10.4h-3"/>',
  redo: '<path d="M15.5 5 20 9.5 15.5 14M19.5 9.5H10a5.2 5.2 0 0 0 0 10.4h3"/>',
  search: '<circle cx="10.8" cy="10.8" r="6.3"/><path d="m15.6 15.6 4.9 4.9"/>',
  pause: '<path d="M8.5 5.5v13M15.5 5.5v13" stroke-width="3.4"/>',
  play: '<path class="fill" d="M8 5.3v13.4L18.5 12Z"/>',
  cycle: '<path d="M4.5 13.5a7.7 7.7 0 0 0 14 2.8M19.5 10.5a7.7 7.7 0 0 0-14-2.8M19.3 20v-3.8h-3.8M4.7 4v3.8h3.8"/><circle class="fill" cx="12" cy="12" r="1.7"/>',
  photo: '<path d="M4 8.2h3.6L9.2 5.5h5.6l1.6 2.7H20v11H4Z"/><circle cx="12" cy="13.3" r="3.3"/>',
  watch: '<path d="M2.8 12S6.2 6 12 6s9.2 6 9.2 6-3.4 6-9.2 6-9.2-6-9.2-6Z"/><circle cx="12" cy="12" r="2.7"/>',
  menu: '<path d="M4.5 7h15M4.5 12h15M4.5 17h15"/>',
  horn: '<path d="M4 10v4h3.5l7 4V6l-7 4ZM17.5 9.5a4 4 0 0 1 0 5M20 7a7.5 7.5 0 0 1 0 10"/>',
  follow: '<circle cx="12" cy="12" r="6.5"/><path d="M12 2.8v4M12 17.2v4M2.8 12h4M17.2 12h4"/><circle class="fill" cx="12" cy="12" r="1.5"/>',
  park: '<rect x="4" y="4" width="16" height="16" rx="3.5"/><path d="M9.8 17V7.4h3.1a2.8 2.8 0 0 1 0 5.6H9.8"/>',
  copy: '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.2"/><path d="M15.5 5.5V5.8A1.8 1.8 0 0 0 13.7 4H5.8A1.8 1.8 0 0 0 4 5.8v7.9a1.8 1.8 0 0 0 1.8 1.8"/>',
  left: '<path d="M5 4.5v5h5M5.3 9.5a7.6 7.6 0 1 1-.7 5.5"/>',
  right: '<path d="M19 4.5v5h-5M18.7 9.5a7.6 7.6 0 1 0 .7 5.5"/>',
  bin: '<path d="M4.5 7h15M9.5 7V4.2h5V7M6.3 7l.9 13h9.6l.9-13M10.2 10.8v5.5M13.8 10.8v5.5"/>',
  look: '<path d="M12 3.2 19.8 7.6v8.8L12 20.8 4.2 16.4V7.6ZM4.5 7.8 12 12l7.5-4.2M12 12v8.5"/>',
  sound: '<path d="M4 9.5v5h3.5l5 4v-13l-5 4Z"/><path d="M15.8 9a4.2 4.2 0 0 1 0 6M18.4 6.5a7.8 7.8 0 0 1 0 11"/>',
  silent: '<path d="M4 9.5v5h3.5l5 4v-13l-5 4ZM16 9.5l5 5M21 9.5l-5 5"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  save: '<path d="M12 4v10.5M7.5 10.5 12 15l4.5-4.5M4.5 19.5h15"/>',
  load: '<path d="M12 15V4.5M7.5 8.8 12 4.3l4.5 4.5M4.5 19.5h15"/>',
  rename: '<path d="M4.5 19.5 5.6 15 15.8 4.8l3.4 3.4L9 18.4ZM13.5 7l3.4 3.4"/>',
  round: '<circle cx="12" cy="12" r="7.5"/>',
  box: '<rect x="5" y="5" width="14" height="14" rx="1.5"/>',
  up: '<path d="m7 14.5 5-5 5 5"/>',
  done: '<path d="m5 12.5 4.7 4.7L19 7.5"/>',
};

// ---------------------------------------------------------------- pictures of ground and lines, on a 64 x 44 tile seen from above at a slant
const TILE = 'M32 6 60 22 32 38 4 22Z';
const GROUND = { grass: ['#8dbb5f', '#7aa94f'], meadow: ['#c3c878', '#adb565'], dirt: ['#dbb380', '#c89c67'], gravel: ['#cbc7bb', '#a9a59a'], sand: ['#f4e3b4', '#e2cd97'],
  concrete: ['#d9d9d2', '#bdbdb5'], asphalt: ['#737980', '#5c6268'], paving: ['#e9d7bd', '#cfb997'], coal: ['#50545b', '#363a40'], rock: ['#c2bdb3', '#a19c92'] };
const GRAIN = {
  concrete: '<path d="M18 14 46 30M46 14 18 30"/>', paving: '<path d="M11 18 39 34M18 14 46 30M25 10 53 26M53 18 25 34M46 14 18 30M39 10 11 26"/>',
  asphalt: '<path d="M22 22h.1M32 14h.1M42 22h.1M32 30h.1"/>',
};
export const groundPicture = (name) => {
  const [top, dark] = GROUND[name] ?? GROUND.rock;
  return `<path d="M4 22v5L32 43 60 27v-5L32 38Z" fill="${dark}"/><path d="${TILE}" fill="${top}"/><g fill="none" stroke="${dark}" stroke-width="${GRAIN[name]?.includes('M11') ? 1 : 1.5}" stroke-linecap="round">${
    GRAIN[name] ?? '<path d="M20 19l1.5 1M31 13l1.5 1M42 20l1.5 1M29 23l1.5 1M36 30l1.5 1M17 24l1.5 1M44 26l1.5 1M34 18l1.5 1"/>'}</g>`;
};

const strip = (color, width) => `<path d="M8 36 56 8" stroke="${color}" stroke-width="${width}" stroke-linecap="butt"/>`;
const along = (n, draw) => Array.from({ length: n }, (_, i) => { const t = (i + 0.5) / n; return draw(8 + 48 * t, 36 - 28 * t); }).join('');
/** Pictures by what a line is called, so that new kinds of line look right without a change here. */
export const linePicture = (type) => {
  const { name, width = 4 } = LINES[type], is = (re) => re.test(`${type} ${name}`.toLowerCase());
  const posts = (color, height, n = 5) => along(n, (x, y) => `<path d="M${x} ${y}v${-height}" stroke="${color}" stroke-width="2.2"/>`);
  const wire = (color, height, w = 1.5) => `<path d="M8 ${36 - height} 56 ${8 - height}" stroke="${color}" stroke-width="${w}"/>`;
  let art;
  if (is(/rail(way)?\b|tram|track/) && !is(/guard|hand/)) art = along(8, (x, y) => `<path d="m${x - 7} ${y - 4} 14 8" stroke="#a97c50" stroke-width="2.6"/>`) + '<path d="M4.5 33 51 6M13 38 60 11" stroke="#6d7982" stroke-width="2"/>';
  else if (is(/haul|track|dirt/)) art = strip('#c89c67', 21) + strip('#dbb380', 18);
  else if (is(/conveyor|belt/)) art = posts('#7b8790', -5) + strip('#f0a323', 8) + strip('#3d4248', 4.5);
  else if (is(/pipe/)) art = posts('#7b8790', -5) + strip('#93a3ad', 7) + '<path d="M8 34.5 56 6.5" stroke="#dfe7eb" stroke-width="2"/>';
  else if (is(/power|cable|wire|pylon/)) art = posts('#7b8790', 13, 3) + wire('#46525c', 12) + wire('#46525c', 9);
  else if (is(/fence|barrier|guard|railing/)) art = posts('#7b8790', 9, 6) + wire('#9aa7b0', 8.5) + wire('#9aa7b0', 4.5);
  else if (is(/wall|quay|dyke|dam|berm|kerb/)) art = '<path d="M8 40V29L56 1v11Z" fill="#b9b8b0"/><path d="M4 27 52-1l5 2.5-48 28Z" fill="#dddcd4"/>';
  else if (is(/hedge|\btree/)) art = along(6, (x, y) => `<circle cx="${x}" cy="${y - 4}" r="6" fill="#5aa03c"/><circle cx="${x - 1.5}" cy="${y - 6}" r="3" fill="#8fc548"/>`);
  else if (is(/river|canal|stream|ditch/)) art = strip('#3fa9c4', 14) + '<path d="M16 29 28 22M34 21 46 14" stroke="#bfe6ee" stroke-width="2"/>';
  else if (is(/jetty|pier/)) art = strip('#a97c50', 13) + along(9, (x, y) => `<path d="m${x - 5} ${y - 3} 10 6" stroke="#d9a566" stroke-width="3.4"/>`);
  else if (is(/path|foot|walk/)) art = strip('#e2c79c', 7);
  else { const w = Math.min(22, 6 + width * 0.9); art = strip('#8b9299', w + 2.5) + strip('#5f666d', w) + '<path d="M8 36 56 8" stroke="#f6f5f0" stroke-width="1.6" stroke-dasharray="6 5"/>'; }
  return `<g fill="none" stroke-linecap="round">${art}</g>`;
};

/** The name of the game, drawn with the same round pen as the icons. */
const LETTERS = { T: ['M0 0h14M7 0v20', 14], I: ['M0 0v20', 0], N: ['M0 20V0l13 20V0', 13], Y: ['M0 0l7 10 7-10M7 10v10', 14], O: ['M9 0a9 10 0 1 0 .01 0Z', 18], A: ['M0 20 7.5 0 15 20M3 13h9', 15],
  G: ['M16.5 4A9 10 0 1 0 17.5 11H11', 18], E: ['M11 0H0v20h11M0 10h9', 11], ' ': ['', 5] };
export const wordmark = (() => {
  let x = 4, paths = '';
  for (const c of 'TINY TONNAGE') { const [d, w] = LETTERS[c]; paths += `<path transform="translate(${x} 4)" d="${d}"/>`; x += w + 7.5; }
  return { paths, box: `0 0 ${x - 3.5} 28` };
})();
