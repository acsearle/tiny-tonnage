// Behaviours.  A brain has step(dt) with dt in world seconds (return false: nothing to redraw this time), moves its actor (x, y, z, h, joints), and nothing else has to
// know how.  Optional: `still` true while there is nothing to redraw, moved() after the player put the machine somewhere,
// `roams` true for things without a mover that are saved where they are, dispose(), and `sound`: { engine: 0..1 load, beep: reversing } read by the audio.
import { Road } from './road.js';
import { Haul } from './haul.js';
import { Loader } from './loader.js';
import { Dozer } from './dozer.js';
import { Grader, Roller } from './grader.js';
import { Lift } from './lift.js';
import { Straddle } from './straddle.js';
import { Boat } from './boat.js';
import { Ship } from './ship.js';
import { Gantry } from './gantry.js';
import { Stack } from './stack.js';
import { TrainCar } from './train.js';
import { Walker } from './walker.js';
import { Digger } from './digger.js';
import { Crane } from './crane.js';
import { Boom } from './boom.js';
import { Drill } from './drill.js';
import { Spin } from './spin.js';
import { Gate, Vane, Wave } from './small.js';

const BRAINS = { road: Road, haul: Haul, loader: Loader, dozer: Dozer, grader: Grader, roller: Roller, paver: Roller, lift: Lift, straddle: Straddle, boat: Boat, ship: Ship, gantry: Gantry, stack: Stack, train: TrainCar, walker: Walker, digger: Digger, crane: Crane, boom: Boom, drill: Drill, spin: Spin, gate: Gate, vane: Vane, wave: Wave };

export function makeBrain(actor) {
  const Type = BRAINS[actor.entry.brain ?? (Stack.fits(actor) ? 'stack' : 'static')];
  return Type ? new Type(actor) : null;
}
