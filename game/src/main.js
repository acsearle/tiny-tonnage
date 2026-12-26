import { Game } from './game.js';
import { bindInput } from './input.js';

const canvas = document.getElementById('view'), loading = document.getElementById('loading');
try {
  const game = await Game.create(canvas, (k) => loading.style.setProperty('--done', k));
  window.game = game;                 // for the console and tools/play.mjs
  bindInput(game, canvas);
  // optional parts: each module in ui, audio and fx exports install(game)
  const parts = import.meta.glob(['./ui/index.js', './audio/index.js', './fx/index.js', './render/lines.js', './render/grass.js', './render/clouds.js'], { eager: true });
  for (const part of Object.values(parts)) await part.install?.(game);
  game.resize();
  if (!await game.ui?.start()) game.load(game.save());       // the scene of last time, or bare land
  addEventListener('resize', () => game.resize());
  let last = performance.now();
  const loop = (now) => {
    requestAnimationFrame(loop);
    if (!game.manual) game.frame((now - last) / 1000);     // manual: a test drives the frames
    last = now;
  };
  requestAnimationFrame(loop);
  loading.classList.add('gone');
  setTimeout(() => loading.remove(), 600);
  document.body.dataset.ready = 'yes';
} catch (error) {
  loading.querySelector('.words').textContent = error.message;
  document.body.dataset.ready = 'failed';
  throw error;
}
