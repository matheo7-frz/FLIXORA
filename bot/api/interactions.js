// Bot Discord FLIXORA : toutes les commandes et tous les boutons, 24 h/24 (fait par math_0235)
const D = require('../lib/discord');
const ICONS = require('../lib/icons');
const INSTALL = require('../lib/install');

// la commande /installer apparaît toute seule pour toi (sans repasser par la page d'installation)
let cmdDone = false;
async function addInstallCmd(i) {
  if (cmdDone || !i.guild_id) return; cmdDone = true;
  try { await D.api('POST', '/applications/' + D.appId() + '/guilds/' + i.guild_id + '/commands', { name: 'installer', description: '(Propriétaire) Transformer le serveur en Cinéma FLIXORA (rôles, salons, permissions)' }); } catch (e) { cmdDone = false; }
}
let waitUntil = null;
try { ({ waitUntil } = require('@vercel/functions')); } catch (e) {}

module.exports.config = { api: { bodyParser: false } };

const EPH = 64;                       // message visible seulement par la personne
const reply = (res, data) => res.status(200).json(data);
const say = (res, content, extra) => reply(res, { type: 4, data: Object.assign({ content, flags: EPH }, extra || {}) });

function btn(label, id, style, emoji) {
  return { type: 2, label: label || undefined, custom_id: id, style: style || 2, emoji: emoji ? { name: emoji } : undefined };
}
const row = (...b) => ({ type: 1, components: b });

const BANNER = 'https://flixora-bot-discord.vercel.app/banner.png?v=3';
const LOGO = 'https://flixora-bot-discord.vercel.app/icone.png';
const SITE = 'https://flixora-bot-discord.vercel.app/';
const isAnime = it => !!it.anime || (it.genres || []).some(g => /anim/i.test(g));
const fmt = n => Number(n || 0).toLocaleString('fr-BE');
const plural = (n, w) => fmt(n) + ' ' + w + (n > 1 && !/s$/.test(w) ? 's' : '');

// le panneau du salon : façon page de manga (bannière encrée), les chiffres à jour, les derniers ajouts et le mieux noté
function panel(items, loading) {
  const films = items.filter(i => i.type !== 'serie' && !isAnime(i));
  const series = items.filter(i => i.type === 'serie' && !isAnime(i));
  const anim = items.filter(isAnime);
  const ss = series.reduce((a, i) => a + (i.seasons || 0), 0), ep = series.reduce((a, i) => a + (i.episodes || 0), 0);
  const fresh = items.slice().sort((a, b) => (b.added || 0) - (a.added || 0)).slice(0, 4);
  const best = items.filter(i => (i.votes || 0) >= 2).sort((a, b) => (b.score || 0) - (a.score || 0) || (b.votes || 0) - (a.votes || 0))[0];
  const e = {
    author: { name: 'FLIXORA · le cinéma privé de math_0235', icon_url: LOGO },
    color: D.RED, image: { url: BANNER }, thumbnail: { url: LOGO },
    description: loading ? 'Le catalogue se charge… Clique 🔎 **Rechercher** ou 🎬 **Catalogue** dans 2 secondes.' :
      'Films, séries et animés sur ton **téléphone**, ton **PC** et ta **télé**.\n' +
      'Tu reprends partout là où tu t\'es arrêté. ' + fmt(items.length) + ' titres à regarder.',
    fields: loading ? [] : [
      { name: '🎬 Films', value: '**' + fmt(films.length) + '**', inline: true },
      { name: '📺 Séries', value: '**' + fmt(series.length) + '**\n' + plural(ss, 'saison') + ' · ' + plural(ep, 'épisode'), inline: true },
      { name: '✨ Animés', value: '**' + fmt(anim.length) + '**', inline: true }
    ],
    footer: { text: 'Accès privé, sur invitation · fait par math_0235' },
    timestamp: new Date().toISOString()
  };
  if (!loading && fresh.length) e.fields.push({ name: '🆕 Derniers ajouts', value: fresh.map(i => '▸ **' + i.title + '**' + (i.year ? ' (' + i.year + ')' : '') + (i.type === 'serie' ? ' · série' : '')).join('\n') });
  if (!loading && best) e.fields.push({ name: '⭐ Le mieux noté', value: '**' + best.title + '** · 👍 ' + best.score + ' % (' + plural(best.votes, 'avis') + ')' });
  if (!loading) e.fields.push({ name: '🔒 Pour regarder', value: 'Clique **Demander l\'accès**. Une fois accepté, installe l\'appli avec le bouton **Guide**.' });
  return {
    embeds: [e],
    components: [
      row(btn('Rechercher', 'flx:search', 3, '🔎'), btn('Catalogue', 'flx:cat:0', 2, '🎬'), btn('Aléatoire', 'flx:random', 2, '🎲')),
      row(btn('Pour toi', 'flx:foryou', 2, '💖'), btn('Mon profil', 'flx:profile', 2, '👥'), btn('Guide', 'flx:guide', 2, '📁')),
      row(btn('Faire une demande d\'ajout', 'flx:req', 1, '📝'), btn('Demander l\'accès', 'flx:acces', 4, '🔑'), { type: 2, style: 5, url: SITE, label: 'FLIXORA Web', emoji: { name: '🌐' } })
    ]
  };
}

// quand quelqu'un touche un bouton du panneau, on remet ses chiffres à jour (au plus une fois toutes les 10 minutes)
const PANEL_SEEN = {};
function refreshPanel(i) {
  try {
    const m = i.message, e = m && m.embeds && m.embeds[0];
    if (!m || !e || !(e.title === 'FLIXORA' || (e.author && /^FLIXORA/.test(e.author.name || '')))) return;
    if (m.flags && (m.flags & 64)) return;                    // pas les messages privés « visibles seulement par toi »
    if (PANEL_SEEN[m.id] && Date.now() - PANEL_SEEN[m.id] < 600000) return;
    PANEL_SEEN[m.id] = Date.now();
    const job = (async () => {
      const cat = await D.catalog();
      if (cat.loading || !(cat.items || []).length) return;
      const have = await ICONS.get(false, 1500);
      await D.api('PATCH', '/channels/' + i.channel_id + '/messages/' + m.id, ICONS.skin(panel(cat.items, false), have));
    })().catch(() => {});
    if (waitUntil) waitUntil(job);
  } catch (e) {}
}

// ---- Catalogue : tous les titres, 15 par page, avec ◀ ▶
function catalogPage(items, page, kind) {
  const list = items.filter(i => !kind || (kind === 'serie' ? i.type === 'serie' : kind === 'anime' ? isAnime(i) : i.type !== 'serie'))
    .slice().sort((a, b) => D.norm(a.title).localeCompare(D.norm(b.title)));
  const per = 15, pages = Math.max(1, Math.ceil(list.length / per));
  page = Math.min(Math.max(0, page), pages - 1);
  const lines = list.slice(page * per, page * per + per).map(i => (i.type === 'serie' ? '📺 ' : '🎬 ') + '**' + i.title + '**' + (i.year ? ' (' + i.year + ')' : '') +
    (i.type === 'serie' && i.seasons ? ' · ' + i.seasons + ' saison' + (i.seasons > 1 ? 's' : '') : ''));
  const k = kind || 'all';
  return {
    content: '', embeds: [{ title: '🎬 Catalogue FLIXORA' + (kind === 'film' ? ' · Films' : kind === 'serie' ? ' · Séries' : kind === 'anime' ? ' · Animés' : ''), color: D.RED,
      description: lines.join('\n') || 'Rien ici pour l\'instant.', footer: { text: 'Page ' + (page + 1) + ' / ' + pages + ' · ' + list.length + ' titres' } }],
    components: [
      row(Object.assign(btn('', 'flx:catp:' + k + ':' + (page - 1) + ':p', 2, '◀'), { disabled: page === 0 }), Object.assign(btn('', 'flx:catp:' + k + ':' + (page + 1) + ':n', 2, '▶'), { disabled: page >= pages - 1 })),
      row(btn('Tout', 'flx:catp:all:0', k === 'all' ? 1 : 2), btn('Films', 'flx:catp:film:0', k === 'film' ? 1 : 2), btn('Séries', 'flx:catp:serie:0', k === 'serie' ? 1 : 2), btn('Animés', 'flx:catp:anime:0', k === 'anime' ? 1 : 2))
    ]
  };
}

function guide() {
  return { embeds: [{ title: '📁 Guide FLIXORA', color: D.RED, fields: [
    { name: '1. Avoir l\'accès', value: 'Clique **🔑 Demander l\'accès**. Une fois accepté, tu reçois un message privé du bot.' },
    { name: '2. Installer', value: '📱 [FLIXORA.apk](https://github.com/' + D.REPO + '/releases/latest/download/FLIXORA.apk) pour Android · 💻 [FLIXORA.exe](https://github.com/' + D.REPO + '/releases/latest/download/FLIXORA.exe) pour PC Windows · 🌐 [FLIXORA Web](https://flixora-bot-discord.vercel.app/) pour iPhone, Mac et tablette' },
    { name: '3. Se connecter', value: 'Dans l\'appli, appuie sur « Se connecter avec Discord ». Pas de clé, pas de code : ça marche en Wi-Fi, en 4G et en 5G.' },
    { name: '4. Regarder', value: 'Ton téléphone et ton PC sont reliés : tu reprends là où tu t\'es arrêté. Note les films 👍 pour aider les autres.' },
    { name: 'Un film manque ?', value: 'Clique **📝 Faire une demande d\'ajout**.' }
  ] }] };
}

function card(it) {
  const bits = [it.type === 'serie' ? 'Série' : 'Film'];
  if (it.year) bits.push(String(it.year));
  if (it.type === 'serie' && it.seasons) bits.push(it.seasons + ' saison' + (it.seasons > 1 ? 's' : '') + ' · ' + (it.episodes || 0) + ' épisodes');
  if (it.genres && it.genres.length) bits.push(it.genres.slice(0, 3).join(', '));
  if (it.score) bits.push('👍 ' + it.score + ' %');
  const e = { title: it.title, color: D.RED, description: (it.desc || '').slice(0, 300) || undefined, footer: { text: bits.join(' · ') + '  —  FLIXORA' } };
  if (it.poster) e.thumbnail = { url: it.poster };
  return e;
}

function dice(a, b) {
  const bg = s => { const o = []; for (let k = 0; k < s.length - 1; k++) o.push(s.slice(k, k + 2)); return o; };
  const x = bg(a), y = bg(b);
  if (!x.length || !y.length) return 0;
  let n = 0; const left = y.slice();
  for (const g of x) { const k = left.indexOf(g); if (k >= 0) { n++; left.splice(k, 1); } }
  return 2 * n / (x.length + y.length);
}

function search(items, q) {
  const qn = D.norm(q);
  if (!qn) return [];
  const exact = items.filter(i => D.norm(i.title) === qn);
  const part = items.filter(i => !exact.includes(i) && D.norm(i.title).includes(qn));
  const words = qn.split(' ');
  const loose = items.filter(i => !exact.includes(i) && !part.includes(i) && words.every(w => D.norm(i.title).includes(w)));
  const seen = exact.concat(part, loose);
  const fuzzy = items.filter(i => !seen.includes(i)).map(i => [i, dice(qn, D.norm(i.title))])     // fautes de frappe
    .filter(x => x[1] >= 0.6).sort((a, b) => b[1] - a[1]).map(x => x[0]);
  return seen.concat(fuzzy).slice(0, 5);
}

// bouton « Regarder » : seulement pour les personnes acceptées (ouvre le film dans l'APK ou le navigateur)
let CUR = null;
const WATCH = require('./watch');
async function canWatch() {
  if (!CUR) return false;
  if (CUR.ok === undefined) {
    CUR.ok = String(CUR.u.id) === D.OWNER;
    if (!CUR.ok) try { const g = await D.guildInfo(); const r = (CUR.m && CUR.m.roles) || []; CUR.ok = r.includes(g.role) || (!!g.friends && r.includes(g.friends)); } catch (e) {}
  }
  return CUR.ok;
}
async function watchRows(list) {
  list = list.filter(x => x.id);
  if (!list.length || !(await canWatch())) return [];
  const url = it => 'https://flixora-bot-discord.vercel.app/api/watch?u=' + CUR.u.id + '&t=' + encodeURIComponent(it.id) + '&s=' + WATCH.sig(CUR.u.id);
  const b = list.slice(0, 10).map(it => ({ type: 2, style: 5, url: url(it), label: (list.length > 1 ? 'Regarder ' + it.title : 'Regarder').slice(0, 80), emoji: { name: '▶️' } }));
  const rows = []; for (let k = 0; k < b.length; k += 3) rows.push({ type: 1, components: b.slice(k, k + 3) });
  return rows;
}
async function cards(res, items, title, empty) {
  if (!items.length) return say(res, empty);
  const list = items.slice(0, 6);
  return say(res, '**' + title + '**', { embeds: list.map(card), components: await watchRows(list) });
}

function welcome() {
  // plus de clé ni de captcha : on installe, on se connecte avec Discord, c'est tout
  const dl = f => 'https://github.com/' + D.REPO + '/releases/latest/download/' + f;
  return {
    embeds: [{
      author: { name: 'FLIXORA', icon_url: 'https://flixora-bot-discord.vercel.app/icone.png' },
      title: 'Tu es accepté ! Bienvenue sur FLIXORA 🍿', color: D.RED,
      description: '**1.** Android : installe l\'appli. PC Windows : installe FLIXORA.exe. iPhone, Mac ou tablette : ouvre **FLIXORA Web**.\n' +
        '**2.** Appuie sur **Se connecter avec Discord**.\n' +
        '**3.** C\'est tout : tes films et séries, en Wi-Fi, en 4G ou en 5G.\n\n' +
        'Pas de clé, pas de code. Ton téléphone et ton PC sont reliés à ton compte Discord : tu reprends là où tu t\'es arrêté.',
      image: { url: 'https://flixora-bot-discord.vercel.app/banner.png' },
      footer: { text: 'Propulsé par FLIXORA · fait par math_0235' }
    }],
    components: [{ type: 1, components: [
      { type: 2, style: 5, label: 'Télécharger pour Android', url: dl('FLIXORA.apk'), emoji: { name: '📱' } },
      { type: 2, style: 5, label: 'Télécharger pour PC', url: dl('FLIXORA.exe'), emoji: { name: '💻' } },
      { type: 2, style: 5, label: 'FLIXORA Web', url: 'https://flixora-bot-discord.vercel.app/', emoji: { name: '🌐' } }] }]
  };
}

// ---- captcha : un petit calcul avant de recevoir le code (la réponse n'est jamais écrite en clair)
const crypto = require('crypto');
const capSig = (uid, ans) => crypto.createHmac('sha256', process.env.FLIXORA_SECRET || '').update('cap:' + uid + ':' + ans).digest('hex').slice(0, 20);
const WORDS = ['zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf'];

function captcha(res, uid) {
  const a = 2 + Math.floor(Math.random() * 8), b = 2 + Math.floor(Math.random() * 8);
  const q = Math.random() < 0.5 ? 'Combien font ' + WORDS[a] + ' + ' + b + ' ?' : 'Combien font ' + a + ' + ' + WORDS[b] + ' ?';
  return reply(res, { type: 9, data: { custom_id: 'flx:capm:' + Math.floor(Date.now() / 1000) + ':' + capSig(uid, a + b), title: 'Petite vérification',
    components: [row({ type: 4, custom_id: 'a', label: q + ' (écris le nombre)', style: 1, min_length: 1, max_length: 3, required: true })] } });
}

async function giveCode(res, i) {
  const u = userOf(i);
  const parts = i.data.custom_id.split(':');            // flx:capm:<heure>:<signature>
  const ans = field(i, 'a').trim().replace(/\D/g, '');
  if (Date.now() / 1000 - Number(parts[2]) > 600) return say(res, '⌛ Trop tard, reclique « Recevoir mon code ».', { components: [row(btn('Recevoir mon code', 'flx:code', 1, '🔑'))] });
  if (!ans || capSig(u.id, ans) !== parts[3]) return say(res, '❌ Mauvaise réponse. Réessaie !', { components: [row(btn('Recevoir mon code', 'flx:code', 1, '🔑'))] });
  if (String(u.id) !== D.OWNER && !(await hasRole(u.id))) return say(res, 'Tu n\'as pas (ou plus) accès à FLIXORA.');
  const c = await D.catalog();
  if (!(c.hosts || []).length) return say(res, 'Le PC FLIXORA n\'a pas encore donné son adresse. Réessaie dans quelques minutes.');
  const inv = 'FLIXORA-' + Buffer.from(JSON.stringify({ h: c.hosts, c: D.userKey(u.id), n: c.name || 'FLIXORA' })).toString('base64')
    .replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  return say(res, '✅ Vérification réussie ! Voici ton code personnel (ne le partage pas) :\n```' + inv + '```\n' +
    'Colle-le dans FLIXORA (« J\'ai un code d\'invitation » sur le téléphone, ou au démarrage de FLIXORA.exe).');
}

async function dm(uid, msg) {
  const ch = await D.api('POST', '/users/@me/channels', { recipient_id: String(uid) });
  return D.api('POST', '/channels/' + ch.id + '/messages', msg);
}

const userOf = i => (i.member && i.member.user) || i.user || {};
const field = (i, id) => {
  for (const r of (i.data.components || [])) for (const c of (r.components || [])) if (c.custom_id === id) return c.value || '';
  return '';
};

async function hasRole(uid, member) {
  const g = await D.guildInfo();
  if (!g.role) return false;
  if (member && member.roles) return member.roles.includes(g.role);
  try { const m = await D.api('GET', '/guilds/' + g.guild + '/members/' + uid); return (m.roles || []).includes(g.role); }
  catch (e) { return false; }
}

async function askAccess(res, i) {
  const u = userOf(i);
  if (String(u.id) === D.OWNER) return say(res, 'Tu es le propriétaire : connecte-toi simplement avec Discord dans FLIXORA.');
  if (await hasRole(u.id, i.member)) {
    try { await dm(u.id, welcome()); } catch (e) {}
    return say(res, '✅ Tu as déjà accès : ouvre FLIXORA et connecte-toi avec Discord. (Je t\'ai renvoyé les liens en privé.)');
  }
  const g0 = await D.guildInfo();
  if (g0.friends && i.member && (i.member.roles || []).includes(g0.friends) && g0.role) {
    // un proche (rôle « Amis FLIXORA ») : accepté tout seul, il reçoit ses liens et son code en privé
    try { await D.api('PUT', '/guilds/' + g0.guild + '/members/' + u.id + '/roles/' + g0.role); }
    catch (e) { return say(res, 'Impossible de te donner l\'accès pour le moment, réessaie.'); }
    let sent = true;
    try { await dm(u.id, welcome()); } catch (e) { sent = false; }
    return say(res, sent ? '✅ Accès accepté automatiquement ! Regarde tes messages privés : installe FLIXORA et connecte-toi avec Discord.'
      : '✅ Accès accepté ! Installe FLIXORA, puis appuie sur « Se connecter avec Discord » dans l\'appli.');
  }
  const created = u.id ? new Date(Number((BigInt(u.id) >> 22n) + 1420070400000n)).toLocaleDateString('fr-BE') : '?';
  const av = u.avatar ? 'https://cdn.discordapp.com/avatars/' + u.id + '/' + u.avatar + '.png?size=128' : undefined;
  await dm(D.OWNER, {
    embeds: [{
      title: 'Nouvelle demande d\'accès à FLIXORA', color: D.RED,
      description: '**' + (u.global_name || u.username) + '** (' + u.username + ') veut regarder tes films et séries.\nCompte Discord créé le ' + created + '.',
      thumbnail: av ? { url: av } : undefined
    }],
    components: [row(btn('Accepter', 'flx:ok:' + u.id, 3, '✅'), btn('Refuser', 'flx:no:' + u.id, 2, '✖️'), btn('Tout accepter', 'flx:okall', 1, '✅'))]
  });
  return say(res, '📨 Demande envoyée ! Tu recevras la réponse en message privé (laisse-les ouverts).');
}

async function decide(res, i, ok, uid) {
  if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut répondre.');
  const g = await D.guildInfo();
  let user = null;
  try { user = await D.api('GET', '/users/' + uid); } catch (e) {}
  const who = user ? (user.global_name || user.username) : uid;
  if (ok) {
    if (!g.role) return say(res, 'Le rôle « FLIXORA » est introuvable : ouvre l\'adresse /api/setup du bot pour le créer.');
    try { await D.api('PUT', '/guilds/' + g.guild + '/members/' + uid + '/roles/' + g.role); }
    catch (e) { return say(res, 'Impossible de donner le rôle (' + e.message + '). Le rôle du bot doit être AU-DESSUS du rôle FLIXORA dans les paramètres du serveur.'); }
    let sent = true;
    try { await dm(uid, welcome()); } catch (e) { sent = false; }
    return reply(res, { type: 7, data: { content: '✅ **Accepté** : ' + who + (sent ? ' a reçu les liens en privé.' : ' (ses messages privés sont fermés, préviens-le toi-même).'), components: [] } });
  }
  try { await dm(uid, { content: 'Désolé, ta demande d\'accès à FLIXORA n\'a pas été acceptée.' }); } catch (e) {}
  return reply(res, { type: 7, data: { content: '✖️ **Refusé** : ' + who + '.', components: [] } });
}

/** « Tout accepter » : toutes les demandes encore en attente dans tes messages privés, d'un seul clic */
async function acceptAll(res, i) {
  if (!(await isOwnerId(userOf(i).id))) return say(res, 'Seul le propriétaire peut faire ça.');
  const g = await D.guildInfo();
  if (!g.role) return say(res, 'Le rôle « FLIXORA » est introuvable : rouvre /api/setup.');
  const ch = i.channel_id || (await D.api('POST', '/users/@me/channels', { recipient_id: String(userOf(i).id) })).id;
  const msgs = await D.api('GET', '/channels/' + ch + '/messages?limit=100');
  const done = [], fail = [];
  for (const m of msgs || []) {
    const b = ((m.components || [])[0] || {}).components || [];
    const ok = b.find(x => String(x.custom_id || '').startsWith('flx:ok:'));
    if (!ok) continue;
    const uid = ok.custom_id.split(':')[2];
    let who = uid;
    try { const us = await D.api('GET', '/users/' + uid); who = us.global_name || us.username; } catch (e) {}
    try {
      await D.api('PUT', '/guilds/' + g.guild + '/members/' + uid + '/roles/' + g.role);
      try { await dm(uid, welcome()); } catch (e) {}
      await D.api('PATCH', '/channels/' + ch + '/messages/' + m.id, { content: '✅ **Accepté** : ' + who, components: [] });
      done.push(who);
    } catch (e) { fail.push(who); }
  }
  if (!done.length && !fail.length) return say(res, 'Aucune demande en attente.');
  return say(res, '✅ ' + done.length + ' accepté' + (done.length > 1 ? 's' : '') + (done.length ? ' : ' + done.join(', ') : '') +
    (fail.length ? '\n❌ Pas réussi pour : ' + fail.join(', ') + ' (peut-être plus sur le serveur).' : ''));
}

async function isOwnerId(uid) { return String(uid) === D.OWNER; }

async function filmRequest(res, i) {
  const g = await D.guildInfo();
  const u = userOf(i);
  const title = field(i, 't').slice(0, 100), more = field(i, 'd').slice(0, 300);
  if (!g.req) return say(res, 'Le salon des demandes n\'existe pas encore (le propriétaire doit ouvrir /api/setup).');
  const items = (await D.catalog()).items || [];
  const already = search(items, title)[0];
  if (already && D.norm(already.title) === D.norm(title)) return say(res, '« ' + already.title + ' » est déjà sur FLIXORA 🎉', { embeds: [card(already)] });
  await D.api('POST', '/channels/' + g.req + '/messages', {
    embeds: [{ title: '🙋 ' + title, color: D.RED, description: (more || '') + '\n\nDemandé par <@' + u.id + '>' }],
    components: [row(btn('Ajouté', 'flx:radd:' + u.id, 3, '✅'), btn('Pas possible', 'flx:rno:' + u.id, 2, '✖️'))]
  });
  return say(res, '🙋 Demande envoyée pour « ' + title + ' ». Tu seras prévenu en privé quand il sera ajouté.');
}

async function requestDone(res, i, ok, uid) {
  if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut répondre.');
  const title = ((i.message.embeds || [])[0] || {}).title || 'ta demande';
  try { await dm(uid, { content: ok ? '🎉 ' + title.replace(/^🙋\s*/, '') + ' est maintenant sur FLIXORA !' : 'Ta demande « ' + title.replace(/^🙋\s*/, '') + ' » ne pourra pas être ajoutée, désolé.' }); } catch (e) {}
  const e = Object.assign({}, (i.message.embeds || [])[0], { color: ok ? 0x46D369 : 0x666666 });
  e.title = (ok ? '✅ ' : '✖️ ') + title.replace(/^🙋\s*/, '');
  return reply(res, { type: 7, data: { embeds: [e], components: [] } });
}

/** compte e-mail (sans Discord) : « Accepter / Refuser » depuis tes messages privés, même loin de chez toi */
async function mailDecide(res, i, ok, aid) {
  if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut répondre.');
  const c = await D.catalog();
  if (!c.pc) return say(res, '💤 Ton PC FLIXORA est éteint : allume FLIXORA Server puis réessaie (le bouton marche toujours).');
  try {
    const ctl = new AbortController(); setTimeout(() => ctl.abort(), 2400);
    const r = await fetch(c.pc.replace(/\/$/, '') + '/api/bot/mail?act=' + (ok ? 'ok' : 'no') + '&id=' + encodeURIComponent(aid),
      { signal: ctl.signal, headers: { 'X-Code': D.userKey(D.OWNER) } });
    const d = await r.json();
    if (d.error) return say(res, d.error === 'owner' ? 'Ton PC n\'a pas reconnu ton compte. Mets FLIXORA Server à jour.' : d.error);
    const e = Object.assign({}, (i.message.embeds || [])[0] || {}, { color: ok ? 0x46D369 : 0x666666 });
    e.title = (ok ? '✅ Compte accepté : ' : '✖️ Compte refusé : ') + d.name;
    e.description = '**E-mail :** ' + d.email + (ok ? '\n\nIl peut maintenant se connecter sur le site, l\'appli ou le .exe.' : '');
    return reply(res, { type: 7, data: { embeds: [e], components: [] } });
  } catch (err) {
    return say(res, '💤 Ton PC FLIXORA ne répond pas pour le moment : réessaie dans un instant (le bouton marche toujours).');
  }
}

async function resume(res, i) {
  const u = userOf(i);
  const c = await D.catalog();
  if (!c.pc) return say(res, 'Ton PC FLIXORA n\'a pas encore donné son adresse au bot.');
  try {
    const ctl = new AbortController(); setTimeout(() => ctl.abort(), 2500);
    const r = await fetch(c.pc.replace(/\/$/, '') + '/api/bot/continue?uid=' + u.id, { signal: ctl.signal, headers: { 'X-Code': D.userKey(u.id) } });
    const d = await r.json();
    if (!d.items || !d.items.length) return say(res, 'Rien en cours pour toi. Lance un film dans FLIXORA !');
    return say(res, '**▶️ Tu étais en train de regarder**\n' + d.items.slice(0, 8).map(x => '• **' + x.title + '**' + (x.sub ? ' — ' + x.sub : '') + (x.left ? '  (' + x.left + ' restantes)' : '')).join('\n'));
  } catch (e) {
    return say(res, '💤 Le PC FLIXORA est éteint pour le moment : réessaie plus tard.');
  }
}

// ce qui doit lire la liste des films (ou joindre ton PC) : on répond « réfléchit… » tout de suite, puis la vraie réponse
const SLOW_CMD = ['flixora', 'panneau', 'film', 'nouveautes', 'continuer'];
const SLOW_BTN = ['flx:ticket', 'flx:install', 'flx:new', 'flx:top', 'flx:cont', 'flx:okall', 'flx:cat:0', 'flx:random', 'flx:foryou', 'flx:profile'];
const SLOW_MODAL = ['flx:searchq', 'flx:reqm', 'flx:quizm'];
function isSlow(i) {
  if (i.type === 2) return SLOW_CMD.includes(i.data.name);
  if (i.type === 3) return SLOW_BTN.includes(i.data.custom_id) || i.data.custom_id.startsWith('flx:catp:') || i.data.custom_id.startsWith('flx:watch:');
  if (i.type === 5) return SLOW_MODAL.includes(i.data.custom_id) || i.data.custom_id.startsWith('flx:quizm:');
  return false;
}

module.exports = async (req, res) => {
  if (req.method !== 'POST') return res.status(200).send('Bot FLIXORA en ligne ✔');
  const raw = await D.readBody(req);
  if (!D.verify(raw, req.headers['x-signature-ed25519'] || '', req.headers['x-signature-timestamp'] || '')) return res.status(401).send('signature');
  const i = JSON.parse(raw);
  if (String(((i.member || {}).user || i.user || {}).id) === D.OWNER) await Promise.race([addInstallCmd(i), new Promise(r => setTimeout(r, 700))]);
  if (i.type === 1) return reply(res, { type: 1 });          // Discord vérifie que le bot répond
  if (!isSlow(i)) {
    const have = await ICONS.get(false, 900);
    const cap = { status() { return this; }, json(d) { this.d = d; return this; }, send(d) { this.d = d; return this; } };
    await handle(i, cap);
    const d = cap.d || { type: 4, data: { content: 'Oups.', flags: EPH } };
    if (d.data) ICONS.skin(d.data, have);
    return res.status(200).json(d);
  }
  const pub = i.type === 2 && i.data.name === 'panneau';
  const upd = i.type === 3 && i.data.custom_id.startsWith('flx:catp:');      // pages ◀ ▶ : on modifie le même message
  res.status(200).json(upd ? { type: 6 } : { type: 5, data: pub ? {} : { flags: EPH } });
  const job = (async () => {
    const cap = { status() { return this; }, json(d) { this.d = d; return this; }, send(d) { this.d = d; return this; } };
    D.patient = true;                                         // ici on a le temps : pas de limite de 3 secondes
    if (i.guild_id) D.guildHint = i.guild_id;
    const [have] = await Promise.all([ICONS.get(i.type === 2 && i.data.name === 'panneau', 6000), handle(i, cap)]);
    const d = ICONS.skin((cap.d && cap.d.data) || { content: 'Oups, pas de réponse.' }, have);
    if (D.lastErr()) d.content = (d.content || '') + '\n-# ⚠️ ' + D.lastErr();
    await D.api('PATCH', '/webhooks/' + i.application_id + '/' + i.token + '/messages/@original',
      { content: d.content || '', embeds: d.embeds || [], components: d.components || [] }, 8000);
  })().catch(e => D.api('PATCH', '/webhooks/' + i.application_id + '/' + i.token + '/messages/@original',
    { content: 'Oups, une erreur est survenue (' + String(e.message || e).slice(0, 120) + '). Réessaie.' }).catch(() => {}));
  if (waitUntil) waitUntil(job); else await job;
};

async function handle(i, res) {
  CUR = { u: userOf(i), m: i.member };
  try {
    if (i.type === 2) {                                       // commandes /…
      const n = i.data.name, opt = k => ((i.data.options || []).find(o => o.name === k) || {}).value;
      const cat0 = n === 'acces' || n === 'continuer' || n === 'retirer' || n === 'remettre' ? { items: [] } : await D.catalog();
      const items = cat0.items || [];
      if (n === 'flixora') return say(res, null, panel(items, cat0.loading));
      if (n === 'panneau') {
        if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut poser le panneau.');
        return reply(res, { type: 4, data: panel(items, cat0.loading) });
      }
      if (n === 'film') return cards(res, search(items, opt('titre') || ''), '🔎 « ' + (opt('titre') || '') + ' »', '❌ « ' + (opt('titre') || '') + ' » n\'est pas (encore) sur FLIXORA. Tu peux le demander avec le bouton 🙋.');
      if (n === 'nouveautes') return cards(res, items.slice().sort((a, b) => (b.added || 0) - (a.added || 0)).slice(0, 6), '🆕 Les derniers ajouts', 'La liste se charge, reclique dans 2 secondes.');
      if (n === 'acces') return askAccess(res, i);
      if (n === 'installer') {
        if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut faire ça.');
        return say(res, null, { embeds: [{ color: D.RED, title: 'Installer le Cinéma FLIXORA ?', description:
          'Le bot organise ton serveur comme HeiwaStream, en une seule fois :\n• serveur renommé **FLIXORA** avec ton logo\n• rôles **Fondateur** (toi), **Administrateur**, **Projectionniste**, **Partenaire**, **FLIXORA**, **Amis FLIXORA**, **Nouveautés**, **Giveaways**, **Spectateur**\n' +
          '• catégories **Accueil**, **Communauté**, **Streaming**, **Salles de cinéma**, **Giveaway**, **Partenariat**, **Support**, **Coulisses**, avec tous leurs salons et leurs permissions\n• tops, sorties, versus, règles, bienvenue, choix des rôles, tickets et panneau déjà posés\n\nIl **ne supprime rien**. Les salons qui existent déjà sont renommés ou rangés.' }],
          components: [row(btn('Installer le cinéma', 'flx:install', 3, '🎬'))] });
      }
      if (n === 'continuer') return resume(res, i);
      if (n === 'retirer') {
        if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut faire ça.');
        const g = await D.guildInfo(), uid = opt('membre');
        try { await D.api('DELETE', '/guilds/' + g.guild + '/members/' + uid + '/roles/' + g.role); } catch (e) { return say(res, 'Impossible : ' + e.message); }
        return say(res, '🚫 Accès retiré à <@' + uid + '>. Il ne peut plus rien regarder.');
      }
      if (n === 'remettre') {
        if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut faire ça.');
        const g = await D.guildInfo(), uid = opt('membre');
        try { await D.api('PUT', '/guilds/' + g.guild + '/members/' + uid + '/roles/' + g.role); } catch (e) { return say(res, 'Impossible : ' + e.message); }
        return say(res, '✅ Accès remis à <@' + uid + '>. Sa progression et ses tickets sont toujours là.');
      }
      return say(res, 'Commande inconnue.');
    }
    if (i.type === 3) {                                       // boutons
      const id = i.data.custom_id;
      refreshPanel(i);                                        // le panneau se remet à jour tout seul (chiffres, derniers ajouts)
      if (id === 'flx:acces') return askAccess(res, i);
      if (id === 'flx:cont') return resume(res, i);
      if (id === 'flx:code') {
        const u = userOf(i);
        if (String(u.id) !== D.OWNER && !(await hasRole(u.id, i.member))) return say(res, 'Tu n\'as pas encore accès : clique d\'abord « Demander l\'accès ».');
        return say(res, null, welcome());           // anciens messages : plus de code, juste les liens
      }
      if (id === 'flx:search') return reply(res, { type: 9, data: { custom_id: 'flx:searchq', title: 'Chercher sur FLIXORA', components: [row({ type: 4, custom_id: 'q', label: 'Titre du film ou de la série', style: 1, max_length: 80, required: true })] } });
      if (id === 'flx:req') return reply(res, { type: 9, data: { custom_id: 'flx:reqm', title: 'Demander un film ou une série', components: [
        row({ type: 4, custom_id: 't', label: 'Titre', style: 1, max_length: 100, required: true }),
        row({ type: 4, custom_id: 'd', label: 'Précisions (année, saison…)', style: 2, max_length: 300, required: false })] } });
      if (id === 'flx:okall') return acceptAll(res, i);
      if (id === 'flx:quiz') {                                // questionnaire d'entrée
        const sp = ((await D.api('GET', '/guilds/' + i.guild_id + '/roles')) || []).find(r => r.name === '🍿 Spectateur');
        if (sp && ((i.member || {}).roles || []).includes(sp.id)) return say(res, 'Tu as déjà débloqué le serveur ✅');
        return say(res, '**Question 1/3 : comment tu as connu le serveur ?**', { components: [row(
          btn('TikTok', 'flx:quizc:tiktok', 2, '📱'), btn('Par un ami', 'flx:quizc:ami', 2, '👥'), btn('Par un groupe', 'flx:quizc:groupe', 2, '💬'))] });
      }
      if (id.startsWith('flx:quizc:')) {
        const c = id.slice(10);
        if (!['tiktok', 'ami', 'groupe'].includes(c)) return say(res, 'Choix inconnu.');
        const q = (cid, label, ph, max) => row({ type: 4, custom_id: cid, label, placeholder: ph, style: 1, min_length: 2, max_length: max, required: true });
        return reply(res, { type: 9, data: { custom_id: 'flx:quizm:' + c, title: 'Bienvenue sur FLIXORA', components: [
          q('fav', '2/3 · Ton film ou ta série préféré(e) ?', 'Par exemple : Deadpool', 100),
          q('regles', '3/3 · As-tu lu et accepté le règlement ?', 'Écris « oui »', 10)] } });
      }
      if (id.startsWith('flx:role:')) {                       // rôles de notification, au choix de chacun
        const name = id.slice(9), u = userOf(i), gid = i.guild_id;
        if (!['🔔 Nouveautés', '🎉 Giveaways'].includes(name)) return say(res, 'Rôle inconnu.');
        const r = ((await D.api('GET', '/guilds/' + gid + '/roles')) || []).find(x => x.name === name);
        if (!r) return say(res, 'Ce rôle n\'existe pas encore : demande au fondateur de relancer /installer.');
        const has = ((i.member || {}).roles || []).includes(r.id);
        await D.api(has ? 'DELETE' : 'PUT', '/guilds/' + gid + '/members/' + u.id + '/roles/' + r.id);
        return say(res, has ? 'Rôle **' + name + '** enlevé.' : 'Rôle **' + name + '** ajouté ✅');
      }
      if (id === 'flx:ticket') {                              // salon privé entre la personne et le staff
        const u = userOf(i), gid = i.guild_id;
        const [chans, roles] = await Promise.all([D.api('GET', '/guilds/' + gid + '/channels'), D.api('GET', '/guilds/' + gid + '/roles')]);
        const mine = chans.find(c => (c.topic || '').includes('ticket:' + u.id));
        if (mine) return say(res, 'Tu as déjà un ticket ouvert : <#' + mine.id + '>');
        const parent = (chans.find(c => c.id === i.channel_id) || {}).parent_id;
        const staff = roles.filter(r => ['🎬 Projectionniste', '🛡️ Administrateur'].includes(r.name)).map(r => r.id);
        const C = INSTALL.S(...INSTALL.CHAT);
        const ch = await D.api('POST', '/guilds/' + gid + '/channels', { name: '🎫・ticket-' + (u.username || 'membre').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 20), type: 0, parent_id: parent, topic: 'ticket:' + u.id,
          permission_overwrites: [{ id: gid, type: 0, deny: String(INSTALL.P.VIEW) }, { id: u.id, type: 1, allow: C }, { id: D.appId(), type: 1, allow: C }, { id: D.OWNER, type: 1, allow: C }].concat(staff.map(id => ({ id, type: 0, allow: C }))) });
        await D.api('POST', '/channels/' + ch.id + '/messages', ICONS.skin({ content: '<@' + u.id + '>', embeds: [{ color: D.RED, title: 'Ticket ouvert', description: 'Explique ton souci ici, le staff te répond vite.\nQuand c\'est réglé, clique **Fermer**.' }],
          components: [row(btn('Fermer le ticket', 'flx:tclose', 4, '🔒'))] }, await ICONS.get(false, 800)));
        return say(res, '🎫 Ton ticket est ouvert : <#' + ch.id + '>');
      }
      if (id === 'flx:tclose') {
        const u = userOf(i), gid = i.guild_id;
        const ch = await D.api('GET', '/channels/' + i.channel_id);
        if (!(ch.topic || '').startsWith('ticket:')) return say(res, 'Ce n\'est pas un ticket.');
        const roles = (await D.api('GET', '/guilds/' + gid + '/roles')).filter(r => ['👑 Fondateur', '🎬 Projectionniste', '🛡️ Administrateur'].includes(r.name)).map(r => r.id);
        const ok = ch.topic === 'ticket:' + u.id || String(u.id) === D.OWNER || ((i.member || {}).roles || []).some(r => roles.includes(r));
        if (!ok) return say(res, 'Seuls la personne du ticket et le staff peuvent le fermer.');
        await D.api('DELETE', '/channels/' + i.channel_id);
        return reply(res, { type: 6 });
      }
      if (id === 'flx:install') {
        if (String(userOf(i).id) !== D.OWNER) return say(res, 'Seul le propriétaire peut faire ça.');
        const lines = [];
        const items = (await D.catalog()).items || [];
        const have = await ICONS.get(true, 8000);
        try { await INSTALL.install(i.guild_id || (await D.guildInfo()).guild, { items, panel: ICONS.skin(panel(items, false), have), skin: m => ICONS.skin(m, have) }, l => lines.push(l)); }
        catch (e) { lines.push('❌ Arrêté : ' + e.message + '. Relance /installer, il reprendra où il s\'est arrêté.'); }
        return say(res, null, { embeds: [{ color: D.RED, title: 'Cinéma FLIXORA installé', description: lines.map(l => '• ' + l).join('\n').slice(0, 4000) }] });
      }
      if (id === 'flx:guide') return say(res, null, guide());
      if (id.startsWith('flx:ok:') || id.startsWith('flx:no:')) return decide(res, i, id.startsWith('flx:ok:'), id.split(':')[2]);
      if (id.startsWith('flx:mok:') || id.startsWith('flx:mno:')) return mailDecide(res, i, id.startsWith('flx:mok:'), id.split(':')[2]);
      if (id.startsWith('flx:radd:') || id.startsWith('flx:rno:')) return requestDone(res, i, id.startsWith('flx:radd:'), id.split(':')[2]);
      const items = (await D.catalog()).items || [];
      if (id.startsWith('flx:cat:')) return say(res, null, catalogPage(items, 0, ''));
      if (id.startsWith('flx:watch:')) {                      // bouton « Regarder » des cartes de nouveautés
        const it = items.find(x => x.id === id.slice(10));
        if (!it) return say(res, 'Ce titre n\'est plus sur FLIXORA (ou la liste se charge : reclique dans 2 secondes).');
        if (!(await canWatch())) return say(res, '🔒 Pour regarder **' + it.title + '**, il faut d\'abord l\'accès FLIXORA.', { components: [row(btn('Demander l\'accès', 'flx:acces', 4, '🔑'))] });
        return say(res, null, { embeds: [card(it)], components: await watchRows([it]) });
      }
      if (id.startsWith('flx:catp:')) { const [, , k, pg] = id.split(':'); return reply(res, { type: 7, data: catalogPage(items, Number(pg) || 0, k === 'all' ? '' : k) }); }
      if (id === 'flx:random') {
        if (!items.length) return say(res, 'La liste se charge, reclique dans 2 secondes.');
        const it = items[Math.floor(Math.random() * items.length)];
        return say(res, '🎲 **Et pourquoi pas…**', { embeds: [card(it)], components: (await watchRows([it])).concat([row(btn('Un autre', 'flx:random', 2, '🔀'))]) });
      }
      if (id === 'flx:foryou') {
        const top = items.filter(x => x.score).sort((a, b) => b.score - a.score).slice(0, 3);
        const fresh = items.slice().sort((a, b) => (b.added || 0) - (a.added || 0)).filter(x => !top.includes(x)).slice(0, 3);
        const pick = top.concat(fresh).slice(0, 6);
        return cards(res, pick, '💖 Pour toi : les mieux notés et les nouveautés', 'La liste se charge, reclique dans 2 secondes.');
      }
      if (id === 'flx:profile') {
        const u = userOf(i);
        const has = await D.isOwnerSafe(u.id) || await hasRole(u.id, i.member);
        let cont = '';
        try {
          const c = await D.catalog();
          if (has && c.pc) {
            const ctl = new AbortController(); setTimeout(() => ctl.abort(), 3000);
            const r = await fetch(c.pc.replace(/\/$/, '') + '/api/bot/continue?uid=' + u.id, { signal: ctl.signal, headers: { 'X-Code': D.userKey(u.id) } });
            const d = await r.json();
            cont = (d.items || []).length ? d.items.slice(0, 5).map(x => '• ' + x.title + (x.sub ? ' — ' + x.sub : '')).join('\n') : 'Rien en cours.';
          }
        } catch (e) { cont = 'PC FLIXORA éteint pour le moment.'; }
        return say(res, null, { embeds: [{ title: '👥 ' + (u.global_name || u.username), color: D.RED,
          thumbnail: u.avatar ? { url: 'https://cdn.discordapp.com/avatars/' + u.id + '/' + u.avatar + '.png?size=128' } : undefined,
          fields: [{ name: 'Accès FLIXORA', value: has ? '✅ Accepté' : '🔒 Pas encore : clique « Demander l\'accès »' }].concat(has ? [{ name: '▶️ En cours', value: cont || '—' }] : []) }],
          components: has ? welcome().components : [row(btn('Demander l\'accès', 'flx:acces', 4, '🔑'))] });
      }
      if (id === 'flx:new') return cards(res, items.slice().sort((a, b) => (b.added || 0) - (a.added || 0)).slice(0, 6), '🆕 Les derniers ajouts', 'La liste se charge, reclique dans 2 secondes.');
      if (id === 'flx:top') return cards(res, items.filter(x => x.score).sort((a, b) => b.score * 10 + (b.votes || 0) - a.score * 10 - (a.votes || 0)).slice(0, 6), '⭐ Les mieux notés', 'Personne n\'a encore noté de titre (👍 Noter dans l\'appli).');
      return say(res, 'Bouton inconnu.');
    }
    if (i.type === 5) {                                       // formulaires
      const id = i.data.custom_id;
      if (id.startsWith('flx:quizm:')) {
        const u = userOf(i), gid = i.guild_id;
        if (!/^(oui|yes|ouais|ok)\b/i.test(D.norm(field(i, 'regles')))) return say(res, '❌ Il faut lire le **📜 règlement** et répondre « oui » à la dernière question. Réessaie avec le bouton.');
        const [roles, chans] = await Promise.all([D.api('GET', '/guilds/' + gid + '/roles'), D.api('GET', '/guilds/' + gid + '/channels')]);
        const sp = roles.find(r => r.name === '🍿 Spectateur');
        if (!sp) return say(res, 'Le serveur n\'est pas encore installé : le fondateur doit lancer /installer.');
        await D.api('PUT', '/guilds/' + gid + '/members/' + u.id + '/roles/' + sp.id);
        const logs = chans.find(c => c.name === '📋・logs');
        if (logs) await D.api('POST', '/channels/' + logs.id + '/messages', { embeds: [{ color: D.RED, title: 'Questionnaire réussi', description: '<@' + u.id + '> (' + (u.global_name || u.username) + ')',
          fields: [{ name: 'Connu par', value: ({ tiktok: '📱 TikTok', ami: '👥 Par un ami', groupe: '💬 Par un groupe' })[id.slice(10)] || '—' }, { name: 'Préféré', value: field(i, 'fav').slice(0, 200) }], timestamp: new Date().toISOString() }] }).catch(() => {});
        const cat = chans.find(c => c.name === '📁・catalogue');
        return say(res, '✅ **Serveur débloqué !** Bienvenue chez nous 🍿\n' + (cat ? 'Pour regarder les films, demande ton accès dans <#' + cat.id + '>.' : ''));
      }
      if (id === 'flx:searchq') { const q = field(i, 'q'); return cards(res, search((await D.catalog()).items || [], q), '🔎 « ' + q + ' »', '❌ « ' + q + ' » n\'est pas (encore) sur FLIXORA. Tu peux le demander avec le bouton 🙋.'); }
      if (id === 'flx:reqm') return filmRequest(res, i);
      if (id.startsWith('flx:capm:')) return giveCode(res, i);
    }
    return say(res, 'Action inconnue.');
  } catch (e) {
    return say(res, 'Oups, une erreur est survenue (' + String(e.message || e).slice(0, 120) + '). Réessaie.');
  }
}
