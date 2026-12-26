// Finding things by what people call them.  A word may be a word of the name, a part of one ("house" finds the warehouses), another
// name for the thing, or the name of its group, best first.  A word that nothing has is taken for a slip of the fingers, or left out.

// what people type, for things with this in their names (from the start of a word)
const ALSO = [
  ['lorry truck', /lorry|truck|haul|tipper|dumper|tanker|flatbed|mixer|road train/], ['semi articulated trailer', /container lorry|road train|low loader|trailer/], ['digger', /excavator|shovel|backhoe/], ['bulldozer', /dozer/],
  ['steamroller', /roller|compactor/], ['fork lift forklift', /forklift|telehandler/], ['garbage rubbish trash bin', /refuse/], ['tow breakdown', /recovery/], ['spmt', /transporter/], ['car automobile', /car$|small car|estate car|pickup|van\b/], ['suv', /pickup|service ute/],
  ['boat vessel', /container ship|coaster|(?:bulk|ore) carrier|tug|push|barge|yacht|launch|ferry|feeder/], ['tanker', /tank/], ['train engine', /locomotive|shunter/], ['railway railroad', /locomotive|shunt|wagon|rail/], ['carriage freight', /wagon/],
  ['windmill turbine', /wind turbine/], ['nuclear atomic', /reactor/], ['refinery', /distillation|process/], ['electricity', /electrical|grid|pylon|power|solar/], ['smokestack stack', /chimney/], ['gasometer', /gas sphere|gas tank/],
  ['person man woman people human guy', /worker|supervisor|inspector|surveyor|traffic controller/], ['animal pet puppy', /dog/],
  ['home cottage flat apartment villa', /(?<=^)house$|terraced/], ['home flat apartment', /brick warehouse|boathouse|(?<=^)house$|terraced/],
  ['building', /warehouse|boathouse|office|shed|hall|house$/], ['skyscraper', /office block, tall|head office|control tower, tall/], ['storehouse depot', /warehouse|store|shed/],
  ['garage', /depot|workshop|fire station|engine shed/], ['petrol gas', /fuel/], ['cafe restaurant food', /canteen|coffee|tea hut|fish market|picnic|vending/], ['loo wc lavatory bathroom', /toilet|bathhouse/], ['barn', /vaulted|shed/],
  ['farm', /farm|grain|biogas|hedge/], ['marina harbor', /pontoon|sailing|pier|harbour/], ['dock', /quay|wharf|jetty|pier/], ['tent', /market/],
  ['plant', /tree|bush|hedge|flower|reeds|oak|birch|poplar|cypress|pine|spruce|palm|grass/], ['tree', /oak|birch|poplar|cypress|pine|spruce|palm/], ['christmas', /spruce/], ['cherry sakura', /blossom/],
  ['heap mound', /pile/], ['box crate', /container|crate/], ['street highway motorway', /road/], ['railroad track', /railway/], ['lamp', /light/], ['stone', /rock|boulder/], ['tyre tire', /tyre/], ['grey gray', /concrete/],
  ['dig pit hole', /quarry terraces|lower/], ['hill mountain', /raise/], ['lake sea river pond', /water$/], ['lawn', /grass/], ['earth soil mud', /dirt/],
].map(([typed, has]) => [typed.split(' '), new RegExp(`\\b(?:${has.source})`)]);
const SMALL = new Set(['a', 'an', 'the', 'of', 'for', 'and', 'with', 'in', 'on', 'to']);

const split = (text) => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’']/g, '').split(/[^a-z0-9]+/).filter(Boolean);
/** What to search a thing by; group: names of its group. */
export const searchable = (name, group = '') => {
  const text = name.toLowerCase();
  return { name: split(name), also: ALSO.filter(([, has]) => has.test(text)).flatMap(([typed]) => typed), group: split(group) };
};

const singular = (w) => (w.length < 5 || w.endsWith('ss') ? w : w.replace(/(ch|sh|x|ss)es$/, '$1').replace(/([^aeiou])ies$/, '$1y').replace(/s$/, ''));
/** How well one typed word fits: 0 not at all. */
function fit(w, { name, also, group }) {
  let best = 0;
  name.forEach((n, i) => {
    const first = i ? 0 : 1;
    if (n === w || singular(n) === w) best = Math.max(best, 10 + first); else if (n.startsWith(w)) best = Math.max(best, 8 + first); else if (w.length > 2 && (n.endsWith(w) || singular(n).endsWith(w))) best = Math.max(best, 6 + first / 2); else if (w.length > 2 && n.includes(w)) best = Math.max(best, 3);
  });
  const times = also.filter((a) => a === w).length;
  if (times) return Math.max(best, 4.5 + times / 2);
  return best || (w.length > 2 && also.some((a) => a.startsWith(w)) ? 4 : group.some((g) => g.startsWith(w)) ? 2 : 0);
}
/** Letters wrong, missing, too many or swapped between a and the start of b, which may go on: somebody is still typing. */
function slips(a, b) {
  let older, old = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const row = [i];
    for (let j = 1; j <= b.length; j++) {
      row[j] = Math.min(old[j] + 1, row[j - 1] + 1, old[j - 1] + (a[i - 1] !== b[j - 1]));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], older[j - 2] + 1);
    }
    older = old; old = row;
  }
  return Math.min(...old);
}
const alike = (a, b) => { let i = 0; while (i < a.length && a[i] === b[i]) i++; return i; };
/** The known word that somebody meant, or null. */
function meant(w, choices) {
  const most = w.length < 4 ? 0 : w.length < 8 ? 1 : 2, tally = new Map();
  if (most) for (const { search: { name, also } } of choices) for (const n of [...name, ...also]) if (n[0] === w[0] && n.length >= 3) tally.set(n, (tally.get(n) ?? 0) + 1);
  const near = [...tally].map(([n, times]) => [slips(w, n) - 0.1 * alike(w, n), Math.abs(n.length - w.length), -times, n]).filter(([,,, n]) => slips(w, n) <= most).sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
  return near.length ? singular(near[0][3]) : null;
}

/** The choices ({ search: searchable(), entry? }) that have all the words that mean anything, best first. */
export function find(query, choices) {
  const words = split(query).map(singular), told = words.filter((w) => !SMALL.has(w));
  const known = (told.length ? told : words).map((w) => (choices.some((c) => fit(w, c.search)) ? w : meant(w, choices))).filter(Boolean);
  if (!known.length) return [];
  // machines before the buildings named after them, short names before long ones
  return choices.map((c) => {
    const fits = known.map((w) => fit(w, c.search));
    return [fits.includes(0) ? 0 : fits.reduce((a, b) => a + b) + (c.entry?.speed ? 1.5 : 0) - 0.1 * c.search.name.length, c];
  }).filter(([k]) => k > 0).sort((a, b) => b[0] - a[0]).map(([, c]) => c);
}
