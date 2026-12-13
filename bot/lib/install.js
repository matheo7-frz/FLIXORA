// /installer : transforme le serveur Discord en « Cinéma FLIXORA » (rôles, salons, permissions), en une fois.
// Ne supprime jamais rien. Si on le relance, il ne crée que ce qui manque.
const D = require('./discord');
const LOGO = require('./logo-data');

const P = {                       // permissions Discord
  VIEW: 1n << 10n, SEND: 1n << 11n, REACT: 1n << 6n, HISTORY: 1n << 16n, EMBED: 1n << 14n, ATTACH: 1n << 15n,
  CONNECT: 1n << 20n, SPEAK: 1n << 21n, STREAM: 1n << 9n, VAD: 1n << 25n, APPCMD: 1n << 31n, THREADS: 1n << 35n,
  THREAD_SEND: 1n << 38n, ADMIN: 1n << 3n, MANAGE_MSG: 1n << 13n, KICK: 1n << 1n, BAN: 1n << 2n, TIMEOUT: 1n << 40n,
  MANAGE_NICK: 1n << 27n, MOVE: 1n << 24n, MUTE: 1n << 22n, NICK: 1n << 26n, INVITE: 1n << 0n
};
const S = (...b) => String(b.reduce((a, x) => a | x, 0n));
const READ = [P.VIEW, P.HISTORY, P.REACT];
const CHAT = [P.VIEW, P.HISTORY, P.REACT, P.SEND, P.EMBED, P.ATTACH, P.APPCMD, P.THREADS, P.THREAD_SEND];
const VOICE = [P.VIEW, P.CONNECT, P.SPEAK, P.STREAM, P.VAD];

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function call(m, p, b) {                       // avec une 2e chance si Discord dit « trop vite »
  for (let k = 0; k < 4; k++) {
    try { return await D.api(m, p, b, 8000); } catch (e) { if (e.status === 429 && k < 3) { await sleep(1500); continue; } throw e; }
  }
}

const ROLES = [
  { name: '👑 Fondateur', color: 0xE50914, hoist: true, perm: S(P.ADMIN) },
  { name: '🛡️ Administrateur', color: 0xF5C518, hoist: true, perm: S(P.ADMIN) },
  { name: '🎬 Projectionniste', color: 0x5865F2, hoist: true, perm: S(P.MANAGE_MSG, P.KICK, P.TIMEOUT, P.MANAGE_NICK, P.MOVE, P.MUTE) },
  { name: 'Amis FLIXORA', color: 0x46D369, hoist: false },
  { name: 'FLIXORA', color: 0xE50914, hoist: true },
  { name: '🍿 Spectateur', color: 0x99AAB5, hoist: false }
];

// type 0 = texte, 2 = vocal, 4 = catégorie, 13 = scène. acc : 'all' (tout le monde), 'flx' (accès FLIXORA), 'staff'
const PLAN = [
  { cat: '🎟️ ACCUEIL', acc: 'all', chans: [
    { name: '👋・bienvenue', ro: true, topic: 'Bienvenue au Cinéma FLIXORA 🍿' },
    { name: '📜・règlement', ro: true, topic: 'Les règles du cinéma.' },
    { name: '📢・annonces', ro: true, topic: 'Les nouveautés et infos FLIXORA.' },
    { name: '🎟️・billetterie', ro: true, topic: 'Le panneau FLIXORA : accès, catalogue, recherche, demandes.' } ] },
  { cat: '🍿 LE HALL', acc: 'all', chans: [
    { name: '💬・hall', topic: 'On discute de tout, entre spectateurs.', rename: ['général', 'general', 'discussion', 'chat', 'général-chat'] },
    { name: '🎞️・nouveautés', ro: true, topic: 'Les derniers films et séries arrivés sur FLIXORA.' },
    { name: '⭐・critiques', topic: 'Ton avis sur ce que tu as regardé (sans spoil !).' },
    { name: '🙋・suggestions', topic: 'Des idées de films ou de séries ? Ou utilise le bouton « Faire une demande d\'ajout ».' },
    { name: '🤳・médias', topic: 'Photos, mèmes, captures.' } ] },
  { cat: '🎬 LES SALLES', acc: 'flx', chans: [
    { name: '🍿・salle-chat', topic: 'Le chat des salles : on commente le film ensemble.' },
    { name: 'Salle 1', type: 2, rename: ['Général', 'General', 'général', 'general'] },
    { name: 'Salle 2', type: 2 },
    { name: 'Salle 3', type: 2 },
    { name: '🎥 Salle VIP', type: 2, vip: true } ] },
  { cat: '🔒 COULISSES', acc: 'staff', chans: [
    { name: '🛠️・staff', topic: 'Entre le staff du cinéma.' },
    { name: '📋・logs', topic: 'Le journal du serveur.' },
    { name: 'flixora-demandes', keep: true, topic: 'Les demandes de films et séries des membres.' },
    { name: 'flixora-donnees', keep: true, topic: 'Données de FLIXORA (le catalogue envoyé par ton PC). Ne rien écrire ici.' } ] }
];

const RULES = [
  '**1.** Respect de tout le monde : pas d\'insultes, pas de harcèlement, pas de racisme.',
  '**2.** Pas de spoil sans prévenir (mets-le entre `||barres||`).',
  '**3.** Pas de pub ni de spam.',
  '**4.** FLIXORA est privé : on ne partage pas son code ni son accès.',
  '**5.** Un film manque ? Demande-le dans 🎟️・billetterie avec « Faire une demande d\'ajout ».',
  '**6.** Le staff (👑 Fondateur, 🛡️ Administrateur, 🎬 Projectionniste) a le dernier mot.'
];

async function install(gid, extras, log) {
  const app = D.appId();
  const [roles0, chans0] = await Promise.all([call('GET', '/guilds/' + gid + '/roles'), call('GET', '/guilds/' + gid + '/channels')]);
  const roles = {};
  // ---- le serveur
  try { await call('PATCH', '/guilds/' + gid, { name: 'FLIXORA', icon: LOGO, default_message_notifications: 1 }); log('Serveur renommé **FLIXORA**, avec ton logo'); }
  catch (e) { try { await call('PATCH', '/guilds/' + gid, { name: 'FLIXORA' }); log('Serveur renommé **FLIXORA**'); } catch (e2) { log('⚠️ Nom du serveur : ' + e2.message); } }
  // ---- les rôles
  for (const r of ROLES) {
    const plain = r.name.replace(/^[^\p{L}]+\s/u, '').toLowerCase();                  // « 👑 Fondateur » → « fondateur »
    let ex = roles0.find(x => !x.managed && !Object.values(roles).includes(x.id) && (x.name === r.name || x.name.replace(/^[^\p{L}]+\s/u, '').toLowerCase() === plain));
    if (!ex) { ex = await call('POST', '/guilds/' + gid + '/roles', { name: r.name, color: r.color, hoist: r.hoist, permissions: r.perm || '0', mentionable: false }); log('Rôle ' + r.name + ' créé'); }
    else { try { await call('PATCH', '/guilds/' + gid + '/roles/' + ex.id, { name: r.name, color: r.color, hoist: r.hoist, ...(r.perm ? { permissions: r.perm } : {}) }); } catch (e) {} }
    roles[r.name] = ex.id;
  }
  // ranger les rôles dans l'ordre, juste sous le rôle du bot
  try {
    const me = await call('GET', '/guilds/' + gid + '/members/' + app);
    const all = await call('GET', '/guilds/' + gid + '/roles');
    const top = Math.max(...all.filter(x => me.roles.includes(x.id)).map(x => x.position));
    await call('PATCH', '/guilds/' + gid + '/roles', ROLES.map((r, k) => ({ id: roles[r.name], position: Math.max(1, top - 1 - k) })));
  } catch (e) { log('⚠️ Ordre des rôles : mets le rôle du bot tout en haut, puis relance /installer'); }
  // toi = Fondateur
  try { await call('PUT', '/guilds/' + gid + '/members/' + D.OWNER + '/roles/' + roles['👑 Fondateur']); log('Tu es **👑 Fondateur**'); } catch (e) { log('⚠️ Rôle Fondateur : ' + e.message); }

  // ---- les permissions
  const flx = [roles['FLIXORA'], roles['Amis FLIXORA']];
  const staff = [roles['🎬 Projectionniste']];
  const ow = (acc, ch) => {
    const o = [{ id: app, type: 1, allow: S(...CHAT, ...VOICE, P.MANAGE_MSG) }];       // le bot voit et écrit partout
    if (acc === 'all') {
      o.push({ id: gid, type: 0, allow: S(...(ch && ch.ro ? READ : CHAT)), deny: ch && ch.ro ? S(P.SEND, P.THREADS) : '0' });
      if (ch && ch.ro) staff.forEach(id => o.push({ id, type: 0, allow: S(P.SEND) }));
    } else if (acc === 'flx') {
      o.push({ id: gid, type: 0, deny: S(P.VIEW) });
      if (ch && ch.vip) o.push({ id: roles['Amis FLIXORA'], type: 0, allow: S(...VOICE) });
      else flx.forEach(id => o.push({ id, type: 0, allow: S(...CHAT, ...VOICE) }));
      staff.forEach(id => o.push({ id, type: 0, allow: S(...CHAT, ...VOICE, P.MOVE, P.MUTE) }));
    } else {
      o.push({ id: gid, type: 0, deny: S(P.VIEW) });
      staff.forEach(id => o.push({ id, type: 0, allow: S(...CHAT) }));
      o.push({ id: D.OWNER, type: 1, allow: S(...CHAT) });
    }
    return o.filter(x => x.id);
  };

  // ---- catégories et salons (on réutilise et renomme ceux qui existent déjà)
  let chans = chans0.slice();
  const used = new Set();
  const out = {};
  let pos = 0;
  for (const c of PLAN) {
    let cat = chans.find(x => x.type === 4 && x.name === c.cat);
    if (!cat) { cat = await call('POST', '/guilds/' + gid + '/channels', { name: c.cat, type: 4, position: pos, permission_overwrites: ow(c.acc) }); log('Catégorie ' + c.cat); }
    else await call('PATCH', '/channels/' + cat.id, { position: pos, permission_overwrites: ow(c.acc) }).catch(() => {});
    pos++;
    for (const ch of c.chans) {
      const type = ch.type || 0;
      const same = x => !used.has(x.id) && (x.type === type || (type === 0 && x.type === 5)) && (x.name === ch.name || x.name === ch.name.toLowerCase() || (ch.rename || []).includes(x.name));
      let ex = chans.find(same);
      const body = { name: ch.name, parent_id: cat.id, permission_overwrites: ow(c.acc, ch) };
      if (type === 0) body.topic = ch.topic;
      if (!ex) { ex = await call('POST', '/guilds/' + gid + '/channels', { ...body, type }); log((type === 2 ? '🔊 ' : '#') + ch.name); }
      else {
        if (ex.name !== ch.name) log('« ' + ex.name + ' » renommé en ' + ch.name);
        await call('PATCH', '/channels/' + ex.id, body);
      }
      used.add(ex.id); out[ch.name] = ex.id;
      await sleep(250);
    }
  }
  // ---- messages : bienvenue, règlement, panneau
  try { await call('PATCH', '/guilds/' + gid, { system_channel_id: out['👋・bienvenue'], rules_channel_id: undefined }); } catch (e) {}
  const post = (id, m) => call('POST', '/channels/' + id + '/messages', extras && extras.skin ? extras.skin(m) : m).catch(e => log('⚠️ Message : ' + e.message));
  await post(out['👋・bienvenue'], { embeds: [{ color: D.RED, title: 'Bienvenue au Cinéma FLIXORA 🍿',
    description: 'Installe-toi, les lumières s\'éteignent…\n\n📜 Lis le <#' + out['📜・règlement'] + '>\n🎟️ Passe à la <#' + out['🎟️・billetterie'] + '> pour demander ton accès\n💬 Viens discuter dans le <#' + out['💬・hall'] + '>',
    image: { url: 'https://flixora-bot-discord.vercel.app/banner.png' }, footer: { text: 'Propulsé par FLIXORA · fait par math_0235' } }] });
  await post(out['📜・règlement'], { embeds: [{ color: D.RED, title: 'Règlement du cinéma', description: RULES.join('\n\n'), footer: { text: 'En restant sur le serveur, tu acceptes ces règles.' } }] });
  if (extras && extras.panel) await post(out['🎟️・billetterie'], extras.panel);
  log('Panneau posé dans 🎟️・billetterie');
  return out;
}

module.exports = { install, PLAN, ROLES };
