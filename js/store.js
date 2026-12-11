'use strict';
/* 保存（IndexedDB）。起動時に全部読み、以後は Store.regs（登録用紙）・Store.sites（作業所）・Store.recs（日報）を見る。 */
const Store = {
  regs: [], sites: [], recs: [], db: null,
  async open() {
    this.db = await new Promise((ok, ng) => {
      const q = indexedDB.open('nippo', 1);
      q.onupgradeneeded = () => {
        q.result.createObjectStore('regs', { keyPath: 'key' });
        q.result.createObjectStore('sites', { keyPath: 'i' });
        q.result.createObjectStore('recs', { keyPath: 'id' });
      };
      q.onsuccess = () => ok(q.result);
      q.onerror = () => ng(q.error);
    });
    const all = s => new Promise((ok, ng) => {
      const q = this.db.transaction(s).objectStore(s).getAll();
      q.onsuccess = () => ok(q.result);
      q.onerror = () => ng(q.error);
    });
    this.regs = await all('regs');
    this.sites = await all('sites');
    this.recs = await all('recs');
  },
  tx(store, fn) {
    return new Promise((ok, ng) => {
      const t = this.db.transaction(store, 'readwrite');
      fn(t.objectStore(store));
      t.oncomplete = ok;
      t.onerror = t.onabort = () => ng(t.error || new Error('保存できませんでした'));
    });
  },
  async put(store, v, key) {
    const copy = JSON.parse(JSON.stringify(v));
    await this.tx(store, s => s.put(copy));
    const i = this[store].findIndex(x => x[key] === copy[key]);
    if (i < 0) this[store].push(copy); else this[store][i] = copy;
  },
  saveReg(r) { return this.put('regs', r, 'key'); },
  saveSite(r) { return this.put('sites', r, 'i'); },
  saveRec(r) { return this.put('recs', r, 'id'); },
  async delRec(id) {
    await this.tx('recs', s => s.delete(id));
    this.recs = this.recs.filter(r => r.id !== id);
  },
  // 入力途中の日報など
  get: k => JSON.parse(localStorage.getItem('nippo-' + k) || 'null'),
  set(k, v) {
    if (v === null) localStorage.removeItem('nippo-' + k);
    else localStorage.setItem('nippo-' + k, JSON.stringify(v));
  }
};
