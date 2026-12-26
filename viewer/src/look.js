// Everything about appearance that is worth tweaking; saving this file reloads the page.

// Overrides on top of the materials in the .glb, by material name.  Colours come from mvk/core.py MATS
// unless `color` is given here (e.g. color: 0xd9a51f).
export const MATERIALS = {
  'MVK.Body':     { roughness: 0.55, metalness: 0.0 },
  'MVK.Dark':     { roughness: 0.90, metalness: 0.0 },
  'MVK.Metal':    { roughness: 0.45, metalness: 0.6 },
  'MVK.Worn':     { roughness: 0.78, metalness: 0.35 },
  'MVK.Glass':    { roughness: 0.10, metalness: 0.0 },
  'MVK.Accent':   { roughness: 0.55, metalness: 0.0 },
  'MVK.Cargo':    { roughness: 1.00, metalness: 0.0 },
  'MVK.Concrete': { roughness: 0.90, metalness: 0.0 },
  'MVK.Terrain':  { roughness: 1.00, metalness: 0.0 },
  'MVK.Water':    { roughness: 0.15, metalness: 0.0 },
};

export const GROUND = { color: 0x8d9296, roughness: 1.0, metalness: 0.0 };
export const BACKGROUND = 0x8d9296;

export const SUN = {
  color: 0xfff1dc,
  intensity: 2.2,
  direction: [0.35, 1.0, 0.55],   // towards the sun; glTF axes: x = vehicle front, y = up, z = vehicle right
  shadowMap: 4096,
};
export const AMBIENT = 0.45;      // strength of the image-based environment light
export const EXPOSURE = 1.0;

// Night (key N).  Lamps are as authored in mvk/core.py LIGHTS, in candela; LAMPS is their exposure.
export const NIGHT = {
  background: 0x0a0d12,
  moon: { color: 0x9fb8e6, intensity: 0.35 },
  ambient: 0.04,
  lamps: 0.025,
};

export const METRES_PER_PIXEL = 0.1;
export const PAN_SPEED = 900;     // ground speed in pixels' worth of metres per second
export const START_ITEM = 'V.Truck.Mixer';   // what the default view is centred on
