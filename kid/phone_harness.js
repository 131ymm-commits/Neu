// Стенд телефона: исполняет скрипт apps/phone/index.html в node с заглушками DOM, fetch и localStorage. Вызывает kid/test_phone_js.py.
// node kid/phone_harness.js <index.html> <brain.json | -> <task.json> <out.json>
// task: {cases: [{T, items: [[a, b, f]], y: [...], w: [...]}], days: N, saved: {...} | null}. Date.now и Math.random фиксированы — прогон повторяем.
const fs = require('fs');
const [html, brainP, taskP, outP] = process.argv.slice(2);
const m = fs.readFileSync(html, 'utf8').match(/<script>\{([\s\S]*)\}<\/script>/); if (!m) throw Error('нет скрипта');
let sr = 12345; Math.random = () => { sr = (sr * 1103515245 + 12345) % 2147483648; return sr / 2147483648 }; Date.now = () => 1765700000000;
const ctx = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => {}, set: (t, k, v) => (t[k] = v, true) });
const els = {}, el = () => ({ textContent: '', innerHTML: '', value: '0', style: {}, onclick: null, clientWidth: 300, clientHeight: 160, getContext: () => ctx });
globalThis.document = { getElementById: id => els[id] || (els[id] = el()), body: {} };
globalThis.getComputedStyle = () => ({ color: '#000' }); globalThis.devicePixelRatio = 1; globalThis.ResizeObserver = class { observe() {} };
const store = {}; globalThis.localStorage = { getItem: k => k in store ? store[k] : null, setItem: (k, v) => { store[k] = String(v) } };
globalThis.navigator = { storage: { persist: () => Promise.resolve(true) }, clipboard: { writeText: async () => {} } };
const task = JSON.parse(fs.readFileSync(taskP, 'utf8')), brain = brainP === '-' ? null : JSON.parse(fs.readFileSync(brainP, 'utf8'));
if (task.saved) for (const k in task.saved) store[k] = JSON.stringify(task.saved[k]);
globalThis.fetch = async () => brain ? { ok: true, json: async () => brain } : { ok: false };
(0, eval)('{' + m[1] + ';globalThis.__k={fwd,grads,FAM,live,getS:()=>S,seq:typeof seq=="function"?seq:null,dream:typeof dream=="function"?dream:null,KEY};}');
const K = globalThis.__k, wait = () => new Promise(r => setTimeout(r, 5));
(async () => {
  while (!/Связь есть|Сервер недоступен/.test((els.st || {}).textContent || '')) await wait();
  const S = K.getS(), out = { order: S.order ?? null, df: S.df ?? null, key: K.KEY, status: els.st.textContent, who: els.who.textContent, P: [], y: [], g: [], xs: [] };
  const seqOf = (a, b, f, T) => K.seq ? K.seq(a, b, f, T) : Array.from({ length: T }, (_, t) => [Math.floor(a / 10 ** t) % 10, 10 + Math.floor(b / 10 ** t) % 10, 20 + f]);
  for (const c of task.cases || []) {
    const batch = c.items.map(([a, b, f], i) => ({ xs: seqOf(a, b, f, c.T), y: c.y[i], w: c.w[i] }));
    out.xs.push(batch.map(e => e.xs)); out.P.push(batch.map(e => Array.from(K.fwd(e.xs).P)));
    out.y.push(c.items.map(([a, b, f]) => K.FAM[f][1](a, b)));
    const g = K.grads(batch); let n = 0; for (const k in g) for (const v of g[k]) n += v * v; n = Math.sqrt(n); const sc = n > 5 ? 5 / n : 1;  // срез нормы — как в gru.grads
    const go = {}; for (const k in g) go[k] = Array.from(g[k], v => v * sc); out.g.push(go);
  }
  out.names = K.FAM.map(x => x[0]); out.truth = (task.truth || []).map(([a, b, f]) => K.FAM[f][1](a, b));
  if (task.dream && K.dream) { const r = (() => { let s = 7; return () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648 } })();
    out.dream = task.dream.map(mm => { const e = K.dream(r, mm); return e === mm ? 'same' : { xs: e.xs, y: e.y, a: e.a, b: e.b, w: e.w } }) }
  for (let d = 0; d < (task.days || 0); d++) await K.live();
  const S2 = K.getS(); out.p = {}; for (const k in S2.p) out.p[k] = Buffer.from(S2.p[k].buffer).toString('base64');
  out.log = S2.log; out.mem = S2.mem.slice(0, 5).map(x => Object.keys(x).sort().join(',')); out.memN = S2.mem.length; out.store = store;
  fs.writeFileSync(outP, JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1) });
