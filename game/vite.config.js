import { defineConfig } from 'vite';
import { resolve } from 'node:path';
import { copyFileSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const kit = resolve(import.meta.dirname, '../out/game');

export default defineConfig({
  base: './',
  publicDir: kit,                     // out/game/kit.json and kit.bin
  build: { target: 'esnext', chunkSizeWarningLimit: 1500 },
  server: { hmr: process.env.NO_HMR ? false : undefined },
  plugins: [{
    // GitHub Pages does not compress .bin files, so the build ships the kit packed; kit.js unpacks it.
    name: 'pack-kit',
    apply: 'build',
    writeBundle({ dir }) {
      writeFileSync(`${dir}/kit.pack`, gzipSync(readFileSync(`${dir}/kit.bin`), { level: 9 }));
      rmSync(`${dir}/kit.bin`);
      copyFileSync(resolve(import.meta.dirname, 'share/card.jpg'), `${dir}/card.jpg`);
      copyFileSync(resolve(import.meta.dirname, 'node_modules/three/LICENSE'), `${dir}/three-LICENSE.txt`);
      writeFileSync(`${dir}/.nojekyll`, '');
    },
  }, {
    name: 'reload-on-export',
    configureServer(server) {
      server.watcher.add(kit).on('change', (file) => {
        if (file.endsWith('kit.json') && !process.env.NO_HMR) server.ws.send({ type: 'full-reload' });
      });
    },
  }],
});
