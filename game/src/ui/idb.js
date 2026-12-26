// A thin promise layer over IndexedDB: stores 'dioramas' (saved scenes) and 'pictures' (thumbnails).
let opening;
const open = () => opening ??= new Promise((resolve, reject) => {
  const request = indexedDB.open('tiny-tonnage', 1);
  request.onupgradeneeded = () => { request.result.createObjectStore('dioramas', { keyPath: 'id' }); request.result.createObjectStore('pictures'); };
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});

async function ask(name, mode, fn) {
  const db = await open();
  return new Promise((resolve, reject) => {
    const transaction = db.transaction(name, mode), request = fn(transaction.objectStore(name));
    transaction.oncomplete = () => resolve(request.result);
    transaction.onerror = transaction.onabort = () => reject(transaction.error);
  });
}
export const get = (name, key) => ask(name, 'readonly', (s) => s.get(key));
export const all = (name) => ask(name, 'readonly', (s) => s.getAll());
export const keys = (name) => ask(name, 'readonly', (s) => s.getAllKeys());
export const put = (name, value, key) => ask(name, 'readwrite', (s) => s.put(value, key));
export const remove = (name, key) => ask(name, 'readwrite', (s) => s.delete(key));
export const clear = (name) => ask(name, 'readwrite', (s) => s.clear());
