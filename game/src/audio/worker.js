// Computes every recording away from the page, most wanted first, and posts them: { name, ways: [samples, ...] }.
import { loopNames, makeLoop } from './loops.js';
import { makeShot, openAir, shotNames } from './shots.js';

const send = (name, ways) => postMessage({ name, ways }, ways.map((x) => x.buffer));
const first = ['tick', 'note', 'thud', 'pop', 'swish', 'earth'];
for (const name of first) send(name, makeShot(name));
send('air', openAir());
for (const name of loopNames) send(name, [makeLoop(name)]);
for (const name of shotNames) if (!first.includes(name)) send(name, makeShot(name));
close();
