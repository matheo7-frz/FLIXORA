// Les emojis FLIXORA : icônes blanches à contours (comme sur HeiwaStream), à la place des emojis du téléphone.
// Le bot les ajoute lui-même à ses « emojis d'application » la première fois, puis s'en sert partout.
const D = require('./discord');
const DATA = require('./icons-data');

// emoji du téléphone → icône FLIXORA
const MAP = [['▶️', 'flx_encours'], ['🔎', 'flx_search'], ['🎬', 'flx_films'], ['📺', 'flx_series'], ['✨', 'flx_anime'],
  ['💖', 'flx_pourtoi'], ['📁', 'flx_guide'], ['👥', 'flx_profil'], ['🎲', 'flx_alea'], ['📝', 'flx_demande'], ['🙋', 'flx_demande'],
  ['🔑', 'flx_acces'], ['◀', 'flx_prec'], ['▶', 'flx_suiv'], ['🔀', 'flx_autre']];

let cache = null, at = 0;
async function load(create) {
  if (cache && Date.now() - at < 600000 && (!create || Object.keys(cache).length >= Object.keys(DATA).length)) return cache;
  const app = D.appId();
  const r = await D.api('GET', '/applications/' + app + '/emojis');
  const have = {};
  for (const e of (r.items || r || [])) have[e.name] = e.id;
  if (create) for (const n of Object.keys(DATA)) if (!have[n]) {
    try { const e = await D.api('POST', '/applications/' + app + '/emojis', { name: n, image: 'data:image/png;base64,' + DATA[n] }); have[n] = e.id; } catch (e) {}
  }
  cache = have; at = Date.now();
  return have;
}
// ne bloque jamais la réponse : si Discord est lent, on garde les emojis normaux
async function get(create, ms) {
  try { return await Promise.race([load(create), new Promise(r => setTimeout(() => r(cache || {}), ms || 1200))]); } catch (e) { return cache || {}; }
}

const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
function skin(data, have) {
  if (!data || !have || !Object.keys(have).length) return data;
  const list = MAP.filter(([, n]) => have[n]);
  const txt = s => { if (typeof s !== 'string') return s; for (const [u, n] of list) s = s.replace(new RegExp(esc(u) + '\\uFE0F?', 'g'), '<:' + n + ':' + have[n] + '>'); return s; };
  const bare = s => { if (typeof s !== 'string') return s; for (const [u, n] of list) s = s.replace(new RegExp(esc(u) + '\\uFE0F?\\s?', 'g'), ''); return s; };  // titres : Discord n'y affiche pas ces emojis
  data.content = txt(data.content);
  for (const e of data.embeds || []) {
    e.title = bare(e.title); e.description = txt(e.description);
    if (e.footer) e.footer.text = bare(e.footer.text);
    for (const f of e.fields || []) { f.name = txt(f.name); f.value = txt(f.value); }
  }
  for (const r of data.components || []) for (const b of r.components || []) if (b.emoji && b.emoji.name) {
    const m = MAP.find(([u]) => b.emoji.name === u) || MAP.find(([u]) => b.emoji.name.replace(/️/g, '') === u.replace(/️/g, ''));
    if (m && have[m[1]]) b.emoji = { id: have[m[1]], name: m[1] };
  }
  return data;
}
module.exports = { get, skin, load };
