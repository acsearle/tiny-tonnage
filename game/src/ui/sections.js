// How the bar names the groups of the catalogue, and how it divides long groups: the first pattern that fits an entry's id
// or name wins.  An entry may name its own section with the field `section`.
export const GROUPS = {
  road: 'Lorries', service: 'Service', earth: 'Earth', mining: 'Mining', crane: 'Cranes', port: 'Port', bulk: 'Bulk', rail: 'Rail', ship: 'Ships',
  works: 'Works', plant: 'Plant', mine: 'Pit', dock: 'Docks', cargo: 'Cargo', yard: 'Yard', nature: 'Nature',
};
export const TITLES = {
  road: 'Lorries', service: 'Vans, buses and special vehicles', earth: 'Earthmoving', mining: 'Mining machines', crane: 'Cranes', port: 'Container terminal', bulk: 'Bulk handling',
  rail: 'Trains', ship: 'Ships and boats', works: 'Factories and offices', plant: 'Energy and process plant', mine: 'Mine and quarry buildings', dock: 'Harbour structures',
  cargo: 'Cargo and stockpiles', yard: 'People and yard things', nature: 'Trees, plants and rocks',
};

const RULES = {
  road: [['Tippers and mixers', /tip|dump|mixer|concrete|hopper/], ['Tankers', /tank|silo|powder/], ['Heavy haulage', /heavy|low.?load|wide|blade|abnormal|dolly/], ['Articulated', /semi|artic|trailer|tractor/], ['Rigid', /./]],
  service: [['Emergency', /fire|ambulance|police|rescue|recovery/], ['Cars and vans', /\bcar\b|van|pick.?up|4x4|taxi/], ['Buses', /bus|coach/], ['Working vehicles', /./]],
  rail: [['Locomotives', /loco|shunt|engine|railcar|multiple/], ['Wagons', /wagon|hopper|flat|tank|coach|car\b|van/], ['Whole trains', /train/], ['By the line', /./]],
  ship: [['Small craft', /boat|tug|yacht|dinghy|launch|pilot|barge|rib|sail/], ['Ships', /./]],
  works: [['Offices and gates', /office|headquarters|laborator|canteen|gate|control|cabin|crib|terminal|tower-tall|fire/], ['Chimneys and towers', /chimney|stack|water-tower/],
    ['Homes', /^house|^terraced/], ['Bridges', /viaduct/], ['Vehicle buildings', /fuel|truck|engine-shed|garage/], ['Factories and halls', /./]],
  plant: [['Tanks and silos', /tank|silo|sphere|bullet|vessel|drum/], ['Wind, sun and grid', /wind|solar|substation|transformer|pylon|biogas|battery/], ['Process plant', /./]],
  mine: [['Belts and galleries', /belt|galler|transfer|stacker/], ['Concrete and asphalt', /concrete|batch|cement|asphalt|aggregate|push-walls|washout|kiln/],
    ['Crushing and loading', /crush|screen|wash-plant|trommel|hopper|loadout|sample|stockpile/], ['Water', /pump|pipe|pond|thickener/], ['Buildings and pit', /./]],
  dock: [['Quays and piers', /quay|wharf|jetty|pier|pontoon|marina|dolphin|breakwater|crane-rail|slipway|drydock|linkspan/], ['Lights and buoys', /light|buoy/],
    ['Fittings', /bollard|bitts|ring|gear|rack|arms/], ['Buildings and cranes', /./]],
  cargo: [['Containers', /container|stack-\d|block-\d|block-high/], ['Heaps', /pile/], ['Heavy pieces', /transformer|vessel|column|bridge|module|blade|segment|culvert/], ['Loads', /./]],
  yard: [['People', /worker|surveyor|flagger|dog|people|person/], ['Signs and barriers', /sign|cone|barrier|bollard|billboard|flag|windsock/], ['Lights and masts', /light|mast|cctv|dish/],
    ['Rest and comfort', /shelter|coffee|vending|picnic|bench|bin|bike|bicycle|planter|toilet/], ['Site things', /./]],
  nature: [['Rocks', /boulder|rock|stone/], ['Trees', /tree-(?!stump)/], ['Plants', /./]],
};

/** [[title or null, [entry, ...]], ...] in the order of the rules. */
export function sectionsOf(group, entries) {
  const rules = RULES[group] ?? [], found = new Map(rules.map(([title]) => [title, []]));
  for (const e of entries) {
    const title = e.section ?? rules.find(([, re]) => re.test(e.id) || re.test(e.name.toLowerCase()))?.[0] ?? null;
    if (!found.has(title)) found.set(title, []);
    found.get(title).push(e);
  }
  const list = [...found].filter(([, l]) => l.length);
  return entries.length < 14 || list.length < 2 ? [[null, entries]] : list;
}

// Other words people type into the search
const WORDS = [['lorry', 'truck'], ['digger', 'excavator shovel backhoe'], ['bulldozer', 'dozer'], ['fork lift forklift', 'fork telehandler'], ['boat vessel', 'ship boat tug barge'], ['train engine locomotive', 'loco wagon railcar'],
  ['windmill turbine', 'wind'], ['person man woman people human', 'worker supervisor inspector surveyor'], ['house building', 'office hall'], ['car automobile', 'car van pick-up'], ['bush plant', 'tree bush hedge'],
  ['heap pile', 'stockpile pile'], ['box', 'container crate'], ['street highway motorway', 'road'], ['lamp', 'light'], ['stone', 'rock boulder'], ['truck', 'lorry haul tipper dumper'], ['smokestack', 'chimney stack']];
export const searchText = (name, group = '') => {
  const text = `${name} ${group}`.toLowerCase();
  return `${text} ${WORDS.filter(([, has]) => has.split(' ').some((w) => text.includes(w))).map(([add]) => add).join(' ')}`;
};
