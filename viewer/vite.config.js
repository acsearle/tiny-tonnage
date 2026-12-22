import { defineConfig } from 'vite';
import { resolve } from 'node:path';

const models = resolve(import.meta.dirname, '../out/gltf');

export default defineConfig({
  base: './',
  publicDir: models,                  // out/gltf/mvk.glb is served as /mvk.glb
  build: { target: 'esnext' },
  plugins: [{
    name: 'reload-on-export',         // re-running export_gltf.py refreshes the page
    configureServer(server) {
      let timer;
      const reload = (file) => {
        if (!file.endsWith('.glb')) return;
        clearTimeout(timer);
        timer = setTimeout(() => server.ws.send({ type: 'full-reload' }), 500);
      };
      server.watcher.add(models).on('change', reload).on('add', reload);
    },
  }],
});
