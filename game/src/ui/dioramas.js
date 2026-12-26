// Saved scenes.  A diorama is kept from its first change on and saves itself: every minute if it was changed; when another one is
// opened and on leaving also for the sake of the view and the hour.  Untouched land and examples leave nothing behind.
//
//   record: { id, name, at (ms), picture (Blob), data (world JSON) } in IndexedDB
import * as idb from './idb.js';
import { store, stored } from '../util.js';
import { PRESETS, makeLand } from './presets.js';

const index = import.meta.glob('../../scenes/index.json', { eager: true, import: 'default' });
const scenes = import.meta.glob(['../../scenes/*.json', '!../../scenes/index.json'], { import: 'default' });
const pictures = import.meta.glob('../../scenes/*.webp', { eager: true, query: '?url', import: 'default' });
/** [{ file, name, about, picture: URL }] whose files exist. */
export const EXAMPLES = (Object.values(index)[0] ?? []).filter((e) => scenes[`../../scenes/${e.file}`]).map((e) => ({ ...e, picture: pictures[`../../scenes/${e.file.replace('.json', '.webp')}`] }));

const MINUTE = 60000;
const newId = () => Date.now().toString(36);

export class Dioramas {
  constructor(ui) {
    this.ui = ui;
    this.game = ui.game;
    this.current = null;              // { id, name, kept: has a record, changed: since it was saved, at: of the record as this page knows it, saving }
    this.saved = Promise.resolve();   // the last save, for the next one to wait for
    const { world } = this.game;
    world.on('edit', () => { if (this.current) this.current.changed = true; });
    setInterval(() => this.save(), MINUTE);
    document.addEventListener('visibilitychange', () => { if (document.hidden) this.save(true); });
    // the database may not finish while the page goes away; this always does
    addEventListener('pagehide', () => {
      const { current } = this;
      if (current?.changed || current?.saving || current?.kept) { store('leaving', { ...this.#record(), since: current.at, changed: current.changed }); store('last', { id: current.id }); }
    });
  }

  /** The scene of last time, or the first example, or a coast. */
  async start() {
    const leaving = stored('leaving'), last = stored('last') ?? {};
    if (leaving?.data) try {
      const { since, changed, ...record } = leaving, newer = await this.#newer(record.id, since);
      if (newer && changed) last.id = Object.assign(record, { id: newId(), name: await this.#unused(record.name) }).id;       // by another tab
      if (!newer || changed) await this.#keep(record);
      store('leaving', null);
    } catch (error) { console.warn(error); }
    try {
      if (last.id && await this.open(last.id)) return;
      const example = EXAMPLES.find((e) => e.file === last.example) ?? EXAMPLES[0];
      if (example) return await this.example(example);
    } catch (error) {
      console.warn(error);
      this.game.emit('message', `The last diorama did not open: ${error.message}`);
    }
    await this.fresh('coast');
  }

  #record() {
    const { id, name } = this.current;
    return { id, name, at: Date.now(), data: this.game.save() };
  }
  #became(current, last) { this.current = { kept: false, changed: false, ...current }; store('last', last ?? { id: current.id }); this.game.emit('diorama', this.current); }

  /** Keep it if it was changed; `anyway`: also if only the view, the hour or the machines moved on.  Never throws; false: it did not work. */
  save(anyway = false) { return this.saved = this.saved.then(() => this.#save(anyway)); }
  async #save(anyway) {
    const { current } = this;
    if (!current?.changed && !(anyway && current?.kept)) return true;
    const { changed, at } = current;
    Object.assign(current, { changed: false, saving: true });
    try {
      if (await this.#newer(current.id, at)) {
        if (!changed) return true;
        Object.assign(current, { id: newId(), name: await this.#unused(current.name) });
        this.game.emit('message', `Changed in another tab too: this one is now ${current.name}`);
      }
      const record = this.#record();
      current.at = record.at;
      await this.#keep(record);
      current.kept = true;
      this.failed = null;
      if (this.current === current) store('last', { id: current.id });
      if (document.hidden) return true;                                        // nothing is drawn now: the picture stays the old one
      const picture = await this.picture();
      if (picture && this.current === current) await idb.put('dioramas', { ...record, name: current.name, picture });
    } catch (error) {
      console.warn(error);
      Object.assign(current, { changed: current.changed || changed, at });
      if (anyway || !this.failed) this.game.emit('message', 'This browser does not let the game save here. Use “Save as a file” in the menu');
      this.failed = current;
      return false;
    } finally { current.saving = false; }
    return true;
  }
  /** Did another tab save it after `at`? */
  async #newer(id, at = 0) { return ((await idb.get('dioramas', id))?.at ?? 0) > at; }
  /** Before another scene takes its place.  What cannot be kept is given up only at the second try. */
  async #leave() {
    const { current } = this;
    if (await this.save(true) || !current.changed || this.warned === current) return;
    this.warned = current;
    throw new Error('This diorama cannot be kept here: save it as a file first, or choose again to leave it behind');
  }
  async #keep(record) {
    const { picture } = await idb.get('dioramas', record.id) ?? {};
    await idb.put('dioramas', { ...record, picture });
  }
  /** Load a scene; if it is broken, come back to this one. */
  #load(data) {
    const { current, game } = this, before = game.save();
    this.current = null;
    try { game.load(data); } catch (error) {
      game.load(before);
      this.current = current;
      throw error;
    }
  }
  /** The frame on the screen, small. */
  picture() {
    return new Promise((resolve) => {
      requestAnimationFrame(() => {                                            // after the game has drawn, before the canvas is cleared
        const { canvas } = this.ui, w = 320, h = 200, s = Math.min(canvas.width / w, canvas.height / h), small = new OffscreenCanvas(w, h), c = small.getContext('2d');
        c.imageSmoothingQuality = 'high';
        c.drawImage(canvas, (canvas.width - w * s) / 2, (canvas.height - h * s) / 2, w * s, h * s, 0, 0, w, h);
        resolve(small.convertToBlob({ type: 'image/webp', quality: 0.85 }));
      });
      setTimeout(resolve, 1000);                                               // a page in the background draws nothing
    });
  }

  /** All that is kept, the latest first; empty if the browser does not say. */
  async list() { return (await idb.all('dioramas').catch(() => [])).sort((a, b) => b.at - a.at); }
  async open(id) {
    await this.#leave();
    const record = await idb.get('dioramas', id);
    if (!record) return false;
    this.#load(record.data);
    this.#became({ id, name: record.name, kept: true, at: record.at });
    return true;
  }
  async example(example) {
    await this.#leave();
    this.#load(structuredClone(await scenes[`../../scenes/${example.file}`]()));
    this.#became({ id: newId(), name: example.name }, { example: example.file });
  }
  async fresh(preset) {
    await this.#leave();
    this.current = null;
    makeLand(this.game, preset);
    this.#became({ id: newId(), name: await this.#unused(PRESETS[preset].name) }, {});
  }
  async #unused(name) {
    const names = new Set((await this.list()).map((r) => r.name));
    let n = 1;
    while (names.has(n > 1 ? `${name} ${n}` : name)) n++;
    return n > 1 ? `${name} ${n}` : name;
  }

  async rename(id, name) {
    if (this.current?.id === id) this.current.name = name;
    const record = await idb.get('dioramas', id);
    if (record) await idb.put('dioramas', { ...record, name });
  }
  /** Leave a copy behind and carry on with this one. */
  async copy() {
    if (!await this.save(true)) return false;
    const record = await idb.get('dioramas', this.current.id);
    await idb.put('dioramas', { ...record, id: newId(), name: await this.#unused(record.name), at: Date.now() - 1 });
    return true;
  }
  async remove(id) {
    await idb.remove('dioramas', id);
    if (this.current?.id === id) this.current = { ...this.current, id: newId(), kept: false, changed: false };
  }

  async exported(id = this.current.id) {
    const { name, data } = id === this.current.id ? this.#record() : await idb.get('dioramas', id);
    return { name, blob: new Blob([JSON.stringify({ ...data, name })], { type: 'application/json' }) };
  }
  async imported(file) {
    let data = null;
    try { data = JSON.parse(await file.text()); } catch { /* not even JSON: same answer */ }
    if (data?.game !== 'tiny-tonnage' || !data.heights) throw new Error('This is not a Tiny Tonnage diorama');
    await this.#leave();
    this.#load(data);
    this.#became({ id: newId(), name: await this.#unused(data.name ?? file.name.replace(/\.json$/, '')) });
    this.current.changed = true;
  }
}
