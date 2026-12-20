// Outils Discord pour le bot FLIXORA (sans aucune dépendance)
const crypto = require('crypto');

const API = 'https://discord.com/api/v10';
const TOKEN = process.env.DISCORD_TOKEN || '';
const OWNER = process.env.OWNER_ID || '1538670851900309545';   // seul toi acceptes et gères
const RED = 0xFFFFFF;   // noir et blanc, comme le logo
const REPO = 'matheo7-frz/FLIXORA';

function appId() {
  try { return Buffer.from(TOKEN.split('.')[0], 'base64').toString(); } catch (e) { return ''; }
}

/** vérifie que la requête vient bien de Discord (signature Ed25519) */
function verify(raw, sig, ts) {
  try {
    const pub = process.env.DISCORD_PUBLIC_KEY || '';
    const key = crypto.createPublicKey({
      key: Buffer.concat([Buffer.from('302a300506032b6570032100', 'hex'), Buffer.from(pub, 'hex')]),
      format: 'der', type: 'spki'
    });
    return crypto.verify(null, Buffer.from(ts + raw), key, Buffer.from(sig, 'hex'));
  } catch (e) { return false; }
}

async function api(method, path, body, timeout) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), timeout || 4000);
  try {
    const r = await fetch(API + path, {
      method, signal: ctl.signal,
      headers: { Authorization: 'Bot ' + TOKEN, 'Content-Type': 'application/json', 'User-Agent': 'FLIXORA bot (math_0235)' },
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    const txt = await r.text();
    let data = null; try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = txt; }
    if (!r.ok) { const err = new Error('Discord ' + r.status + ' ' + (data && data.message || '')); err.status = r.status; throw err; }
    return data;
  } finally { clearTimeout(t); }
}

// ---- ton serveur Discord, le rôle FLIXORA et les salons privés du bot (trouvés par leur nom, gardés en mémoire)
const mem = { at: 0 };
async function guildInfo() {
  if (mem.guild && Date.now() - mem.at < 10 * 60 * 1000) return mem;
  let gid = process.env.GUILD_ID || module.exports.guildHint || '';
  if (!gid) {
    const gs = (await api('GET', '/users/@me/guilds')) || [];
    if (!gs.length) throw new Error('Le bot n\'est sur aucun serveur');
    gid = gs[0].id;
    for (const g of gs) {                                   // le serveur qui a le salon #flixora-donnees
      try { const cs = await api('GET', '/guilds/' + g.id + '/channels'); if (cs.find(c => c.name === 'flixora-donnees')) { gid = g.id; break; } } catch (e) {}
    }
  }
  const [roles, chans] = await Promise.all([api('GET', '/guilds/' + gid + '/roles'), api('GET', '/guilds/' + gid + '/channels')]);
  mem.guild = gid;
  mem.role = (roles.find(r => r.name === 'FLIXORA' && !r.managed) || {}).id || '';   // pas le rôle automatique du bot
  mem.friends = (roles.find(r => r.name === 'Amis FLIXORA' && !r.managed) || {}).id || '';   // acceptés tout seuls
  mem.data = (chans.find(c => c.name === 'flixora-donnees') || {}).id || '';
  mem.req = (chans.find(c => c.name === 'flixora-demandes') || {}).id || '';
  mem.at = Date.now();
  return mem;
}

/** le catalogue envoyé par ton PC (dernier fichier catalogue.json du salon privé), gardé 60 s */
const cat = { at: 0, data: null };
/** Discord laisse 3 secondes pour répondre : si le catalogue tarde, on répond avec ce qu'on a */
async function catalog() {
  if (module.exports.patient) return catalogNow().catch(e => { cat.err = String(e.message || e); return cat.data || { items: [], err: cat.err }; });
  const slow = new Promise(r => setTimeout(() => r(cat.data || { items: [], loading: true }), 2400));
  return Promise.race([catalogNow().catch(() => cat.data || { items: [] }), slow]);
}

async function catalogNow() {
  if (cat.data && Date.now() - cat.at < 60 * 1000) return cat.data;
  const g = await guildInfo();
  if (!g.data) { cat.err = 'salon #flixora-donnees introuvable'; return { items: [], err: 'salon #flixora-donnees introuvable sur le serveur ' + g.guild }; }
  const msgs = await api('GET', '/channels/' + g.data + '/messages?limit=10');
  for (const m of msgs || []) {
    const a = (m.attachments || []).find(x => x.filename === 'catalogue.json');
    if (!a) continue;
    const r = await fetch(a.url);
    if (!r.ok) throw new Error('fichier catalogue illisible (' + r.status + ')');
    cat.data = await r.json();
    cat.err = '';
    cat.at = Date.now();
    return cat.data;
  }
  cat.err = 'aucun fichier catalogue.json dans #flixora-donnees';
  return { items: [], err: 'aucun fichier catalogue.json dans #flixora-donnees (' + (msgs || []).length + ' messages lus)' };
}

function norm(s) {
  return String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
}

/** clé de connexion d'un compte Discord accepté (le PC sait la vérifier avec le même secret) */
function userKey(uid) {
  const h = crypto.createHmac('sha256', process.env.FLIXORA_SECRET || '').update(String(uid)).digest('hex').slice(0, 32);
  return 'dc:' + uid + ':' + h;
}

async function readBody(req) {
  if (typeof req.body === 'string') return req.body;
  if (Buffer.isBuffer(req.body)) return req.body.toString('utf8');
  const chunks = [];
  for await (const c of req) chunks.push(c);
  return Buffer.concat(chunks).toString('utf8');
}

async function isOwnerSafe(uid) { return String(uid) === OWNER; }

function lastErr() { return cat.err || ''; }

module.exports = { isOwnerSafe, lastErr, api, verify, appId, guildInfo, catalog, norm, userKey, readBody, OWNER, RED, REPO, TOKEN };
