/* Browser back end for the diagnostics page on GitHub Pages.
 *
 * Answers the same /api/* requests as diagnostics/server.py, computed in the browser:
 * a port of met_harvester/models.py (validation and dump), met_harvester/aat.py (lookup, tables injected
 * at build time) and the object, coverage and live-comparison checks in server.py. Records are kept in IndexedDB, shared with live.html.
 * diagnostics/build_static.py injects this file into a copy of diagnostics/index.html.
 */
const STATIC = (() => {
  const API = ((typeof location !== 'undefined' && new URLSearchParams(location.search).get('api')) || 'https://collectionapi.metmuseum.org/public/collection/v1').replace(/\/$/, '');
  const AAT = /*AAT_TABLES*/null;
  const present = v => !(v === null || v === undefined || v === '' || (Array.isArray(v) && !v.length) || (v && typeof v === 'object' && !Array.isArray(v) && !Object.keys(v).length));

  // ------------------------------------------------------------------ AAT lookup (aat.py get_aat_uri)
  function aatUri(term, category) {
    if (!term) return null;
    const t = term.toLowerCase().trim(), d = AAT[category];
    if (Object.prototype.hasOwnProperty.call(d, t)) return 'http://vocab.getty.edu/aat/' + d[t];
    for (const k in d) if (k.includes(t) || t.includes(k)) return 'http://vocab.getty.edu/aat/' + d[k];
    return null;
  }

  // ------------------------------------------------------------------ model (models.py MetObject)
  class ValidationError extends Error {}
  const OBJ_FIELDS = [['objectID', 'int!'], ['isHighlight', 'bool'], ['isPublicDomain', 'bool'], ['isTimelineWork', 'bool'], ['accessionNumber', 'str'], ['accessionYear', 'int'],
    ['primaryImage', 'str'], ['primaryImageSmall', 'str'], ['additionalImages', 'images'], ['constituents', 'constituents'],
    ['department', 'str'], ['objectName', 'str'], ['title', 'str'], ['culture', 'str'], ['period', 'str'], ['dynasty', 'str'], ['reign', 'str'], ['portfolio', 'str'],
    ['artistRole', 'str'], ['artistPrefix', 'str'], ['artistDisplayName', 'str'], ['artistDisplayBio', 'str'], ['artistSuffix', 'str'], ['artistAlphaSort', 'str'], ['artistNationality', 'str'],
    ['artistBeginDate', 'str'], ['artistEndDate', 'str'], ['artistGender', 'str'], ['artistWikidata_URL', 'str'], ['artistULAN_URL', 'str'],
    ['objectDate', 'str'], ['objectBeginDate', 'int'], ['objectEndDate', 'int'], ['medium', 'str'], ['dimensions', 'str'], ['dimensionsParsed', 'any'], ['measurements', 'measurements'], ['creditLine', 'str'],
    ['geographyType', 'str'], ['city', 'str'], ['state', 'str'], ['county', 'str'], ['country', 'str'], ['region', 'str'], ['subregion', 'str'], ['locale', 'str'], ['locus', 'str'], ['excavation', 'str'], ['river', 'str'],
    ['classification', 'str'], ['rightsAndReproduction', 'str'], ['linkResource', 'str'], ['metadataDate', 'str'], ['repository', 'str'], ['objectURL', 'str'], ['tags', 'tags'], ['objectWikidata_URL', 'str'], ['GalleryNumber', 'str']];
  const MODEL_FIELDS = OBJ_FIELDS.map(f => f[0]);
  const blank = v => (typeof v === 'string' && !v.trim()) ? null : v;
  function asInt(v, k) {
    if (v === null || v === undefined) return null;
    if (typeof v === 'boolean') return v ? 1 : 0;
    if (typeof v === 'number') { if (Number.isInteger(v)) return v; throw new ValidationError(`${k}: Input should be a valid integer`) }
    if (typeof v === 'string' && /^\s*[-+]?\d+(_\d+)*\s*$/.test(v)) return parseInt(v.replace(/_/g, ''), 10);
    throw new ValidationError(`${k}: Input should be a valid integer`);
  }
  function asStr(v, k) { if (v === null || v === undefined) return null; if (typeof v === 'string') return v; throw new ValidationError(`${k}: Input should be a valid string`) }
  function asBool(v, k, has) {
    if (!has) return false;
    if (typeof v === 'boolean') return v;
    if (v === 0 || v === 1) return v === 1;
    if (typeof v === 'string') { const s = v.trim().toLowerCase(); if (['true', 't', 'yes', 'y', 'on', '1'].includes(s)) return true; if (['false', 'f', 'no', 'n', 'off', '0'].includes(s)) return false }
    throw new ValidationError(`${k}: Input should be a valid boolean`);
  }
  const obj = v => v && typeof v === 'object' && !Array.isArray(v);
  function sub(v, k, spec, blanks) {
    if (!obj(v)) throw new ValidationError(`${k}: Input should be a valid dictionary`);
    const o = {};
    for (const [f, t] of spec) { let x = v[f]; if (blanks) x = blank(x); o[f] = t === 'int' ? asInt(x, f) : t === 'dict' ? (x === null || x === undefined ? null : obj(x) ? x : (() => { throw new ValidationError(`${f}: Input should be a valid dictionary`) })()) : asStr(x, f) }
    return o;
  }
  const C_SPEC = [['constituentID', 'int'], ['role', 'str'], ['name', 'str'], ['constituentULAN_URL', 'str'], ['constituentWikidata_URL', 'str'], ['gender', 'str']];
  const T_SPEC = [['term', 'str'], ['AAT_URL', 'str'], ['Wikidata_URL', 'str']];
  const M_SPEC = [['elementName', 'str'], ['elementDescription', 'str'], ['elementMeasurements', 'dict']];
  function validate(raw) { // MetObject.model_validate(raw) -> model_dump()
    if (!obj(raw)) throw new ValidationError('Input should be a valid dictionary');
    const m = {};
    for (const [k, t] of OBJ_FIELDS) {
      const has = Object.prototype.hasOwnProperty.call(raw, k);
      let v = has ? raw[k] : undefined;
      if (t === 'images') { v = has ? v : []; v = blank(v); if (v === null) throw new ValidationError(`${k}: Input should be a valid list`); m[k] = (Array.isArray(v) ? v : []).filter(u => typeof u === 'string' && u.trim()); if (!Array.isArray(v) && v) throw new ValidationError(`${k}: Input should be a valid list`); continue }
      v = blank(v);
      if (t === 'int!') { if (v === null || v === undefined) throw new ValidationError(`${k}: Field required`); m[k] = asInt(v, k); continue }
      if (t === 'bool') { m[k] = asBool(v, k, has && v !== undefined); continue }
      if (t === 'int') { m[k] = asInt(v, k); continue }
      if (t === 'str') { m[k] = asStr(v, k); continue }
      if (t === 'any') { m[k] = v === undefined ? null : v; continue }
      if (v === null || v === undefined) { m[k] = null; continue }
      if (!Array.isArray(v)) throw new ValidationError(`${k}: Input should be a valid list`);
      const items = v.filter(x => x);
      m[k] = items.map(x => t === 'constituents' ? sub(x, k, C_SPEC, true) : t === 'tags' ? sub(x, k, T_SPEC, true) : sub(x, k, M_SPEC, false));
    }
    return m;
  }

  // ------------------------------------------------------------------ server.py checks, ported
  function objectDetail(raw) {
    const o = validate(raw), aat = [];
    for (const [f, cat] of [['culture', 'cultures'], ['objectName', 'object_types'], ['classification', 'classifications'], ['medium', 'materials']]) {
      const v = o[f]; if (v) { const t = f === 'culture' ? v.split(',')[0].trim() : v; aat.push({ field: f, term: t, uri: aatUri(t, cat) }) }
    }
    return { raw, fields: Object.fromEntries(Object.entries(raw).map(([k, v]) => [k, present(v)])), model: JSON.stringify(o, null, 1), model_fields: Object.values(o).filter(present).length, aat,
      nodes: { images: (present(raw.primaryImage) ? 1 : 0) + (raw.additionalImages || []).length, measurements: (raw.measurements || []).length, persons: (raw.constituents || []).length, subjects: (raw.tags || []).length } };
  }
  function pyEq(a, b) {
    if (a === b) return true;
    const num = x => typeof x === 'number' || typeof x === 'boolean';
    if (num(a) && num(b)) return Number(a) === Number(b);
    if (a === null || b === null || a === undefined || b === undefined) return (a ?? null) === (b ?? null);
    if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((x, i) => pyEq(x, b[i]));
    if (obj(a) && obj(b)) { const ka = Object.keys(a), kb = Object.keys(b); return ka.length === kb.length && ka.every(k => k in b && pyEq(a[k], b[k])) }
    return false;
  }
  const BLANK = v => v === null || v === undefined || v === '' || (Array.isArray(v) && !v.length) || (obj(v) && !Object.keys(v).length);
  function equivalent(a, b) {
    if (pyEq(a, b)) return true;
    if (typeof a === 'string' && typeof b === 'number' && Number.isInteger(b)) return a.trim() === String(b);
    if (Array.isArray(a) && Array.isArray(b)) { const a2 = a.filter(x => x !== '' && x !== null), b2 = b.filter(x => x !== '' && x !== null); return a2.length === b2.length && a2.every((x, i) => equivalent(x, b2[i])) }
    if (obj(a) && obj(b)) return [...new Set([...Object.keys(a), ...Object.keys(b)])].every(k => (BLANK(a[k]) && BLANK(b[k])) || equivalent(a[k] ?? null, b[k] ?? null));
    return false;
  }
  function liveCompare(api, cached, status) {
    const out = { status, api, cached: cached || null };
    if (cached) { const keys = [...new Set([...Object.keys(api), ...Object.keys(cached)])].sort(); out.cache_diff = keys.filter(k => !pyEq(api[k] ?? null, cached[k] ?? null)).map(k => ({ field: k, api: api[k] ?? null, cached: cached[k] ?? null })); out.cache_metadataDate = cached.metadataDate ?? null }
    out.api_metadataDate = api.metadataDate ?? null;
    const dumped = validate(api);
    out.model_unknown_keys = Object.keys(api).filter(k => !MODEL_FIELDS.includes(k)).sort();
    out.model_changed = MODEL_FIELDS.filter(k => !BLANK(api[k]) && !pyEq(dumped[k], api[k]) && !equivalent(api[k], dumped[k])).map(k => ({ field: k, api: api[k] ?? null, model: dumped[k] }));
    return out;
  }
  function coverage(records) {
    const F = [['culture', 'cultures'], ['objectName', 'object_types'], ['classification', 'classifications'], ['medium', 'materials']];
    const fields = {}, terms = Object.fromEntries(F.map(([f]) => [f, new Map()]));
    for (const r of records) { for (const [k, v] of Object.entries(r)) if (present(v)) fields[k] = (fields[k] || 0) + 1; for (const [f] of F) if (present(r[f])) { const t = f === 'culture' ? String(r[f]).split(',')[0].trim() : r[f]; terms[f].set(t, (terms[f].get(t) || 0) + 1) } }
    const aat = {};
    for (const [f, cat] of F) { const rows = [...terms[f]].sort((a, b) => b[1] - a[1]).map(([t, c]) => ({ term: t, count: c, uri: aatUri(t, cat) })); aat[f] = { distinct: rows.length, objects: rows.reduce((s, r) => s + r.count, 0), mapped_objects: rows.filter(r => r.uri).reduce((s, r) => s + r.count, 0), unmapped: rows.filter(r => !r.uri).slice(0, 40) } }
    return { objects: records.length, fields: Object.fromEntries(Object.keys(fields).sort().map(k => [k, fields[k]])), aat };
  }
  // ------------------------------------------------------------------ records, kept in the browser (same store as live.html)
  const records = new Map(); let db = null;
  function openDb() { return new Promise(res => { try { const q = indexedDB.open('met-live-audit-dept10', 1); q.onupgradeneeded = () => q.result.createObjectStore('rec', { keyPath: 'objectID' }); q.onsuccess = () => { db = q.result; res() }; q.onerror = () => res() } catch (e) { res() } }) }
  const store = m => db.transaction('rec', m).objectStore('rec');
  function reload() { return new Promise(res => { if (!db) return res(records.size); const q = store('readonly').getAll(); q.onsuccess = () => { records.clear(); q.result.forEach(r => records.set(r.objectID, r)); res(records.size) }; q.onerror = () => res(records.size) }) }
  const save = r => { records.set(r.objectID, r); if (db) try { store('readwrite').put(r) } catch (e) {} };
  function saveMany(arr) { let st = null; if (db) try { st = store('readwrite') } catch (e) {} for (const r of arr) { if (!obj(r) || r.objectID == null) continue; records.set(r.objectID, r); if (st) try { st.put(r) } catch (e) {} } return records.size }
  const ready = openDb().then(reload);
  async function loadFiles(files) {
    let added = 0, bad = 0;
    const take = o => { if (obj(o) && o.objectID != null) { save(o); added++ } else bad++ };
    for (const f of files) { const t = await f.text(); try { const j = JSON.parse(t); Array.isArray(j) ? j.forEach(take) : j.objectID != null ? take(j) : Array.isArray(j.records) ? j.records.forEach(take) : bad++ } catch (x) { t.split(/\r?\n/).filter(l => l.trim()).forEach(l => { try { take(JSON.parse(l)) } catch (y) { bad++ } }) } }
    return { added, bad };
  }

  // ------------------------------------------------------------------ harvest, in the browser, pacing itself to what the Met accepts
  const H = { running: false, paused: false, done: 0, total: 0, fetched: 0, cached: 0, failed: 0, skipped: [], started: null, department: null, error: null, rate: 4, maxRate: 4, coolUntil: 0, note: '' };
  let stopFlag = false, variant = {};
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  class Refused extends Error {}
  async function getJSON(path, tries = 2) {
    let wait = 800;
    for (let i = 0; i < tries; i++) {
      let r; try { r = await fetch(API + path, variant) } catch (e) { if (i === tries - 1) throw new Refused('blocked or offline (' + e.message + ')'); await sleep(wait); wait *= 2; continue }
      if (r.ok) return r.json(); if (r.status === 404) throw new Error('HTTP 404 (no such object)');
      if ([403, 429, 500, 502, 503, 504].includes(r.status)) { if (i === tries - 1) throw new Refused('HTTP ' + r.status); await sleep(wait); wait *= 2; continue }
      throw new Error('HTTP ' + r.status);
    }
  }
  async function harvest(department, limit, maxRate) {
    if (H.running) return false;
    stopFlag = false; Object.assign(H, { running: true, paused: false, done: 0, total: 0, fetched: 0, cached: 0, failed: 0, skipped: [], started: Date.now() / 1000, department, error: null, rate: Math.min(4, maxRate), maxRate, coolUntil: 0, note: '' });
    (async () => {
      try {
        let ids = (await getJSON(`/objects?departmentIds=${department}`, 4)).objectIDs || [];
        if (limit) ids = ids.slice(0, limit); H.total = ids.length;
        const todo = []; for (const id of ids) { if (records.has(id)) { H.cached++; H.done++ } else todo.push(id) }
        if (todo.length) { // one object first, trying request variants; keep the first that works
          const tries = [{}, { referrerPolicy: 'no-referrer' }, { referrerPolicy: 'no-referrer', cache: 'no-store' }]; let ok = false;
          for (const v of tries) { try { const r = await fetch(`${API}/objects/${todo[0]}`, v); if (r.ok) { variant = v; ok = true; break } } catch (e) {} await sleep(1500) }
          if (!ok) throw new Error('The Met answered the department list but refused requests for individual objects from this page. Wait a few minutes and try 1 request a second, or harvest with analysis/fetch_api.py and load the file.');
        }
        let next = performance.now(), i = 0, streak = 0, failStreak = 0, cool = 5000, fetchedAny = false; const retry = [], tries = new Map();
        const take = () => retry.length ? retry.shift() : (i < todo.length ? todo[i++] : null);
        const worker = async w => {
          for (;;) {
            if (stopFlag) return; while (H.paused && !stopFlag) await sleep(300);
            if (w >= Math.max(1, Math.min(3, Math.floor(H.rate)))) { await sleep(400); if (i >= todo.length && !retry.length) return; continue }
            const now = performance.now(); if (now < H.coolUntil) { await sleep(Math.min(1000, H.coolUntil - now)); continue }
            const id = take(); if (id == null) return;
            next = Math.max(next + 1000 / H.rate, now); if (next - now > 0) await sleep(next - now);
            try {
              const raw = await getJSON('/objects/' + id); validate(raw); save(raw); H.fetched++; H.done++; fetchedAny = true; failStreak = 0;
              if (++streak >= 40 && H.rate < H.maxRate) { H.rate = Math.min(H.maxRate, H.rate * 1.25); streak = 0; cool = 5000 }
            } catch (e) {
              if (e instanceof Refused) {
                streak = 0; failStreak++; H.rate = Math.max(.5, H.rate / 2); H.coolUntil = performance.now() + cool; cool = Math.min(120000, cool * 2); H.note = 'last refusal: ' + e.message;
                if (!fetchedAny && failStreak >= 8) { stopFlag = true; H.error = `${failStreak} object requests in a row were refused (${e.message}). Press "Load published snapshot" instead.`; return }
                const n = (tries.get(id) || 0) + 1; tries.set(id, n); if (n <= 3) { retry.push(id); continue }
              }
              H.failed++; H.done++; if (H.skipped.length < 200) H.skipped.push({ objectID: id, error: String(e.message).slice(0, 200) });
            }
          }
        };
        await Promise.all([0, 1, 2].map(worker));
      } catch (e) { H.error = e.message + (e instanceof Refused || /refused/i.test(e.message) ? ' The Met does not accept requests from this page: press "Load published snapshot" to use the records harvested for the site.' : '') } finally { H.running = false }
    })();
    return true;
  }

  // ------------------------------------------------------------------ the /api/* router used by the page
  const json = (d, status = 200) => ({ status, d });
  async function route(path, opt = {}) {
    await ready;
    const u = new URL(path, location.href), q = Object.fromEntries(u.searchParams), p = u.pathname.replace(/^.*\/api\//, '/api/');
    if (p === '/api/status') return json({ ...H, in_cache: records.size, cache_dir: 'this browser' });
    if (p === '/api/objects') {
      let recs = [...records.values()]; const text = (q.q || '').toLowerCase();
      if (text) { const keys = ['title', 'objectName', 'culture', 'medium', 'accessionNumber', 'period', 'dynasty', 'reign', 'region', 'subregion', 'classification']; recs = recs.filter(r => keys.some(k => String(r[k] ?? '').toLowerCase().includes(text)) || text === String(r.objectID)) }
      if (q.missing) recs = recs.filter(r => !present(r[q.missing]));
      if (q.images === '1') recs = recs.filter(r => present(r.primaryImageSmall));
      recs.sort((a, b) => a.objectID - b.objectID);
      const off = +q.offset || 0, lim = +q.limit || 60;
      return json({ total: recs.length, items: recs.slice(off, off + lim).map(r => Object.fromEntries(['objectID', 'title', 'objectName', 'culture', 'period', 'objectDate', 'accessionNumber', 'primaryImageSmall'].map(k => [k, r[k] ?? null]))) });
    }
    let m = p.match(/^\/api\/object\/(\d+)$/);
    if (m) { const rec = records.get(+m[1]); if (!rec) return json({ error: 'not in cache' }, 404); try { return json(objectDetail(rec)) } catch (e) { return json({ error: 'the record model refused it: ' + e.message, raw: rec }, 500) } }
    m = p.match(/^\/api\/live\/(\d+)$/);
    if (m) {
      const id = +m[1]; let r;
      try { r = await fetch(`${API}/objects/${id}`, variant) } catch (e) { return json({ error: `could not reach the Met API from this page (${e.message}). The Met may refuse requests from other websites; the local server (python server.py) does not have this limit.` }, 502) }
      if (r.status !== 200) return json({ status: r.status, api: null, cached: records.get(id) || null, error: `API returned HTTP ${r.status}` });
      try { return json(liveCompare(await r.json(), records.get(id), r.status)) } catch (e) { return json({ error: e.message }, 500) }
    }
    if (p === '/api/coverage') return json(coverage([...records.values()]));
    if (p === '/api/harvest') return json({ started: await harvest(+q.department || 10, q.limit ? +q.limit : null, Math.min(70, Math.max(.5, +window.__maxRate || 4))) });
    if (p === '/api/pause') { H.paused = !H.paused; return json({ paused: H.paused }) }
    if (p === '/api/stop') { stopFlag = true; return json({ stopping: true }) }
    if (p === '/api/refresh') return json({ in_cache: await reload() });
    return json({ error: 'unknown endpoint' }, 404);
  }
  const api = (p, opt) => route(p, opt).then(r => r.d);
  return { api, loadFiles, saveMany, ready, reload, validate, objectDetail, liveCompare, coverage, aatUri, records };
})();
