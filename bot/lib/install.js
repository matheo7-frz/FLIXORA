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
  { name: '👑 Fondateur', color: 0xFFFFFF, hoist: true, perm: S(P.ADMIN) },
  { name: '🛡️ Administrateur', color: 0xF5C518, hoist: true, perm: S(P.ADMIN) },
  { name: '🎬 Projectionniste', color: 0x5865F2, hoist: true, perm: S(P.MANAGE_MSG, P.KICK, P.TIMEOUT, P.MANAGE_NICK, P.MOVE, P.MUTE) },
  { name: '🤝 Partenaire', color: 0xEB459E, hoist: true },
  { name: 'Amis FLIXORA', color: 0x46D369, hoist: false },
  { name: 'FLIXORA', color: 0xFFFFFF, hoist: true },
  { name: '🔔 Nouveautés', color: 0x99AAB5, hoist: false, self: true },
  { name: '🎉 Giveaways', color: 0x99AAB5, hoist: false, self: true },
  { name: '🍿 Spectateur', color: 0x99AAB5, hoist: false }
];
const CAT = t => '── • ' + t;

// type 0 = texte, 5 = annonces, 2 = vocal, 15 = forum. acc : 'all' (tout le monde), 'flx' (accès FLIXORA), 'staff'. ro = lecture seule
const PLAN = [
  { cat: CAT('STATISTIQUES'), acc: 'stats', chans: [
    { name: '👥 Membres : …', type: 2, stat: 'membres' },
    { name: '🎬 Films : …', type: 2, stat: 'films' },
    { name: '📺 Séries : …', type: 2, stat: 'series' } ] },
  { cat: CAT('ACCUEIL'), old: ['🎟️ ACCUEIL'], acc: 'all', chans: [
    { name: '📢・annonces', ro: true, topic: 'Les infos FLIXORA.' },
    { name: '📜・règles', ro: true, topic: 'Les règles du serveur.', rename: ['📜・règlement', 'règles', 'regles', 'règlement', 'reglement'] },
    { name: '👋・bienvenue', ro: true, topic: 'Bienvenue sur FLIXORA 🍿 Réponds aux questions dans 📜・règles pour tout débloquer.', rename: ['bienvenue'] },
    { name: '🎭・rôles', ro: true, topic: 'Choisis tes notifications.' },
    { name: '🚀・boosts', ro: true, topic: 'Merci à ceux qui boostent le serveur !' } ] },
  { cat: CAT('COMMUNAUTÉ'), old: ['🍿 LE HALL'], acc: 'mem', chans: [
    { name: '💬・discussion', topic: 'On discute de tout.', rename: ['💬・hall', 'général', 'general', 'discussion', 'chat', 'général-chat'] },
    { name: '📷・médias', topic: 'Photos, mèmes, captures.', rename: ['🤳・médias', 'médias', 'medias'] },
    { name: '🤖・commandes', topic: 'Les commandes du bot : /film, /nouveautes, /continuer…' },
    { name: '💡・idées', type: 15, topic: 'Une idée pour améliorer FLIXORA ? Crée un post. Un post = une idée, explique bien et choisis un tag.',
      tags: [['Appli', '📱'], ['Site', '💻'], ['Bot Discord', '🤖'], ['Serveur', '🏠'], ['Autre', '💡']], react: '🔥',
      first: { name: 'Comment proposer une idée', tag: 'Autre', text: 'Un post = une idée.\nDonne un titre clair, explique ce que tu veux et pourquoi, puis choisis un tag.\nVote pour les idées des autres avec 🔥 !' } },
    { name: '⭐・coups-de-cœur', type: 15, topic: 'Un post par film ou série que tu as adoré. Pas de spoil sans ||barres|| !',
      tags: [['Film', '🎬'], ['Série', '📺'], ['Animé', '✨'], ['Sur FLIXORA', '🍿']], react: '❤️',
      first: { name: 'Ton coup de cœur du moment ?', tag: 'Film', text: 'Partage le film ou la série que tu as adoré : le titre, pourquoi tu l\'aimes, et une note sur 10.\nPas de spoil sans `||barres||` !' } } ] },
  { cat: CAT('STREAMING'), acc: 'mem', chans: [
    { name: '📁・catalogue', ro: true, topic: 'Le panneau FLIXORA : accès, catalogue, recherche, demandes.', rename: ['🎟️・billetterie'] },
    { name: '✨・nouveautés', ro: true, topic: 'Les derniers films et séries arrivés sur FLIXORA.', rename: ['🎞️・nouveautés'] },
    { name: '🏆・top-de-la-semaine', ro: true, topic: 'Les mieux notés de la semaine.' },
    { name: '🏆・top-du-mois', ro: true, topic: 'Les mieux notés du mois.' },
    { name: '🎬・sortie-de-la-semaine', ro: true, topic: 'Ajoutés cette semaine.' },
    { name: '🎬・sortie-du-mois', ro: true, topic: 'Ajoutés ce mois-ci.' },
    { name: '⭐・avis', topic: 'Ton avis sur ce que tu as regardé (sans spoil !).', rename: ['⭐・critiques'] },
    { name: '🔐・codes', ro: true, topic: 'Les codes secrets FLIXORA : tape le numéro dans la recherche de l\'appli.' },
    { name: '📊・versus', ro: true, vote: true, topic: 'Duels de films : vote pour ton préféré !' },
    { name: '📨・demandes', topic: 'Demande un film ou une série (ou bouton « Faire une demande d\'ajout »).', rename: ['🙋・suggestions'] } ] },
  { cat: CAT('SALLES DE CINÉMA'), old: ['🎬 LES SALLES'], acc: 'flx', chans: [
    { name: '🍿・salle-chat', topic: 'On commente le film ensemble.' },
    { name: 'Salle 1', type: 2, rename: ['Général', 'General', 'général', 'general'] },
    { name: 'Salle 2', type: 2 },
    { name: 'Salle 3', type: 2 },
    { name: '🎥 Salle VIP', type: 2, vip: true } ] },
  { cat: CAT('GIVEAWAY'), acc: 'mem', chans: [
    { name: '🎉・annonces-giveaway', ro: true, topic: 'Les concours FLIXORA.' },
    { name: '🎁・participation-1', ro: true, vote: true, topic: 'Participe en réagissant au message.' },
    { name: '🎁・participation-2', ro: true, vote: true, topic: 'Participe en réagissant au message.' },
    { name: '🎁・participation-3', ro: true, vote: true, topic: 'Participe en réagissant au message.' },
    { name: '🥇・gagnants', ro: true, topic: 'Bravo aux gagnants !' } ] },
  { cat: CAT('PARTENARIAT'), acc: 'mem', chans: [
    { name: '✨・partenaire', ro: true, topic: 'Nos partenaires.' },
    { name: '🌞・notre-affiche', ro: true, topic: 'Notre pub à partager.' } ] },
  { cat: CAT('SUPPORT'), acc: 'mem', chans: [
    { name: '🎫・ouvrir-ticket', ro: true, topic: 'Un souci ? Ouvre un ticket, le staff te répond en privé.' } ] },
  { cat: CAT('COULISSES'), old: ['🔒 COULISSES'], acc: 'staff', chans: [
    { name: '🛠️・staff', topic: 'Entre le staff.' },
    { name: '📋・logs', topic: 'Le journal du serveur.' },
    { name: 'flixora-demandes', keep: true, staffRead: true, topic: 'Les demandes de films et séries des membres.' },
    { name: 'flixora-donnees', keep: true, secret: true, topic: 'Données de FLIXORA (le catalogue envoyé par ton PC). Ne rien écrire ici.' } ] }
];

const RULES = [
  '**1.** Respect de tout le monde : pas d\'insultes, pas de harcèlement, pas de racisme.',
  '**2.** Pas de spoil sans prévenir (mets-le entre `||barres||`).',
  '**3.** Pas de pub ni de spam (les partenariats passent par un ticket).',
  '**4.** FLIXORA est privé : on ne partage pas son code ni son accès.',
  '**5.** Un film manque ? Demande-le dans 📨・demandes ou avec le bouton du 📁・catalogue.',
  '**6.** Un souci ? Ouvre un ticket dans 🎫・ouvrir-ticket.',
  '**7.** Le staff (👑 Fondateur, 🛡️ Administrateur, 🎬 Projectionniste) a le dernier mot.'
];

const ms = a => (a || 0) < 1e12 ? (a || 0) * 1000 : a;
const lineOf = (it, k) => '**' + (k + 1) + '.** ' + (it.type === 'serie' ? '📺 ' : '🎬 ') + '**' + it.title + '**' + (it.year ? ' (' + it.year + ')' : '') + (it.score ? ' · 👍 ' + it.score + ' %' : '');
function tops(items) {
  const now = Date.now();
  const recent = d => items.filter(i => now - ms(i.added) < d * 864e5);
  const best = l => l.slice().sort((a, b) => (b.score || 0) - (a.score || 0) || (b.votes || 0) - (a.votes || 0)).slice(0, 10);
  const top = (d, t) => { const l = best(recent(d).filter(i => i.score)); return { title: t, l: (l.length ? l : best(items.filter(i => i.score))).map(lineOf) }; };
  const out = (d, t) => { const l = recent(d).sort((a, b) => ms(b.added) - ms(a.added)).slice(0, 15); return { title: t, l: (l.length ? l : items.slice().sort((a, b) => ms(b.added) - ms(a.added)).slice(0, 10)).map(lineOf) }; };
  return { '🏆・top-de-la-semaine': top(7, 'Top de la semaine'), '🏆・top-du-mois': top(30, 'Top du mois'),
    '🎬・sortie-de-la-semaine': out(7, 'Sorties de la semaine'), '🎬・sortie-du-mois': out(30, 'Sorties du mois') };
}

async function install(gid, extras, log) {
  const app = D.appId();
  const [roles0, chans0] = await Promise.all([call('GET', '/guilds/' + gid + '/roles'), call('GET', '/guilds/' + gid + '/channels')]);
  const roles = {};
  // ---- salons retirés à la demande de math_0235 : la catégorie JEUX (film du jour, devine le film)
  try {
    const GONE = ['🎲・film-du-jour', '🧩・devine-le-film', 'film-du-jour', 'devine-le-film'];
    const jeux = (chans0 || []).filter(c => c.type === 4 && /JEUX/i.test(c.name));
    for (const c of chans0 || []) if (c.type !== 4 && (GONE.includes(c.name) || /devine-le-film|film-du-jour/.test(c.name))) {
      await call('DELETE', '/channels/' + c.id).then(() => log('Salon retiré : #' + c.name)).catch(() => {});
      c._gone = true;
    }
    for (const k of jeux) if (!(chans0 || []).some(c => c.parent_id === k.id && !c._gone)) await call('DELETE', '/channels/' + k.id).then(() => log('Catégorie retirée : ' + k.name)).catch(() => {});
  } catch (e) {}
  // ---- le serveur
  try { await call('PATCH', '/guilds/' + gid, { name: 'FLIXORA', icon: LOGO, default_message_notifications: 1 }); log('Serveur renommé **FLIXORA**, avec ton logo'); }
  catch (e) { try { await call('PATCH', '/guilds/' + gid, { name: 'FLIXORA' }); log('Serveur renommé **FLIXORA**'); } catch (e2) { log('⚠️ Nom du serveur : ' + e2.message); } }
  // ---- les rôles
  for (const r of ROLES) {
    const plain = r.name.replace(/^[^\p{L}]+\s/u, '').toLowerCase();                  // « 👑 Fondateur » → « fondateur »
    let ex = roles0.find(x => !x.managed && !Object.values(roles).includes(x.id) && (x.name === r.name || x.name.replace(/^[^\p{L}]+\s/u, '').toLowerCase() === plain));
    if (!ex) { ex = await call('POST', '/guilds/' + gid + '/roles', { name: r.name, color: r.color, hoist: r.hoist, permissions: r.perm || '0', mentionable: false }); log('Rôle ' + r.name + ' créé'); }
    else { try { await call('PATCH', '/guilds/' + gid + '/roles/' + ex.id, { name: r.name, color: r.color, hoist: r.hoist, permissions: r.perm || '0', mentionable: false }); } catch (e) {} }
    roles[r.name] = ex.id;
  }
  // ranger les rôles dans l'ordre, juste sous le rôle du bot
  try {
    const me = await call('GET', '/guilds/' + gid + '/members/' + app);
    const all = await call('GET', '/guilds/' + gid + '/roles');
    const top = Math.max(...all.filter(x => me.roles.includes(x.id)).map(x => x.position));
    await call('PATCH', '/guilds/' + gid + '/roles', ROLES.map((r, k) => ({ id: roles[r.name], position: Math.max(1, top - 1 - k) })));
  } catch (e) { log('⚠️ Ordre des rôles : mets le rôle du bot tout en haut, puis relance /installer'); }
  // protection : @everyone ne garde que le strict nécessaire (lire, écrire là où c'est permis, vocal).
  // Plus de @everyone / @here, plus de liens d'invitation, plus de gestion de salons ou de rôles pour les membres.
  try {
    await call('PATCH', '/guilds/' + gid + '/roles/' + gid, { permissions: S(P.VIEW, P.HISTORY, P.REACT, P.SEND, P.EMBED, P.ATTACH, P.APPCMD, P.THREAD_SEND, P.CONNECT, P.SPEAK, P.STREAM, P.VAD, P.NICK) });
    log('🔒 Permissions de base verrouillées (plus de @everyone, d\'invitations ni de gestion pour les membres)');
  } catch (e) { log('⚠️ Permissions de base : ' + e.message); }
  // les autres rôles (pas ceux de FLIXORA) perdent les pouvoirs dangereux, sauf les rôles des bots
  try {
    const mine = new Set(Object.values(roles)), danger = P.ADMIN | (1n << 4n) | (1n << 5n) | (1n << 28n) | (1n << 29n) | P.BAN | P.KICK | (1n << 17n) | P.MANAGE_MSG;
    for (const r of await call('GET', '/guilds/' + gid + '/roles')) {
      if (r.managed || r.id === gid || mine.has(r.id)) continue;
      const pm = BigInt(r.permissions || '0');
      if (pm & danger) { await call('PATCH', '/guilds/' + gid + '/roles/' + r.id, { permissions: String(pm & ~danger) }).catch(() => {}); log('🔒 Rôle « ' + r.name + ' » : pouvoirs dangereux retirés'); }
    }
  } catch (e) {}
  // toi = Fondateur
  try { await call('PUT', '/guilds/' + gid + '/members/' + D.OWNER + '/roles/' + roles['👑 Fondateur']); log('Tu es **👑 Fondateur**'); } catch (e) { log('⚠️ Rôle Fondateur : ' + e.message); }

  // ---- les permissions
  const flx = [roles['FLIXORA'], roles['Amis FLIXORA']];
  const staff = [roles['🎬 Projectionniste']];
  const ow = (acc, ch) => {
    const o = [{ id: app, type: 1, allow: S(...CHAT, ...VOICE, P.MANAGE_MSG) }];       // le bot voit et écrit partout
    if (acc === 'stats') {                     // compteurs : on voit, on ne rejoint pas
      o.push({ id: gid, type: 0, allow: S(P.VIEW), deny: S(P.CONNECT) });
    } else if (acc === 'all') {
      o.push({ id: gid, type: 0, allow: S(...(ch && ch.ro ? READ : CHAT)), deny: ch && ch.ro ? S(P.SEND, P.THREADS) : '0' });
      if (ch && ch.ro) staff.forEach(id => o.push({ id, type: 0, allow: S(P.SEND, P.THREADS) }));
    } else if (acc === 'mem') {                 // seulement après le questionnaire (rôle 🍿 Spectateur)
      const ro = ch && ch.ro;
      o.push({ id: gid, type: 0, deny: S(P.VIEW) });
      [roles['🍿 Spectateur']].concat(flx).forEach(id => o.push({ id, type: 0, allow: S(...(ro ? READ : CHAT)), deny: ro ? S(P.SEND, P.THREADS) : '0' }));
      staff.forEach(id => o.push({ id, type: 0, allow: S(...CHAT) }));
    } else if (acc === 'flx') {
      o.push({ id: gid, type: 0, deny: S(P.VIEW) });
      if (ch && ch.vip) o.push({ id: roles['Amis FLIXORA'], type: 0, allow: S(...VOICE) });
      else flx.forEach(id => o.push({ id, type: 0, allow: S(...CHAT, ...VOICE) }));
      staff.forEach(id => o.push({ id, type: 0, allow: S(...CHAT, ...VOICE, P.MOVE, P.MUTE) }));
    } else {
      // coulisses : invisibles pour tout le monde sauf le staff ; les données de ton PC, seulement toi et le bot
      o.push({ id: gid, type: 0, deny: S(P.VIEW, P.SEND, P.THREADS, P.INVITE) });
      [roles['🍿 Spectateur'], roles['🔔 Nouveautés'], roles['🎉 Giveaways'], roles['🤝 Partenaire']].concat(flx).forEach(id => id && o.push({ id, type: 0, deny: S(P.VIEW) }));
      if (ch && ch.secret) staff.forEach(id => o.push({ id, type: 0, deny: S(P.VIEW) }));
      else if (ch && ch.staffRead) staff.forEach(id => o.push({ id, type: 0, allow: S(...READ), deny: S(P.SEND, P.THREADS) }));
      else staff.forEach(id => o.push({ id, type: 0, allow: S(...CHAT) }));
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
    let cat = chans.find(x => x.type === 4 && (x.name === c.cat || (c.old || []).includes(x.name)));
    if (!cat) { cat = await call('POST', '/guilds/' + gid + '/channels', { name: c.cat, type: 4, position: pos, permission_overwrites: ow(c.acc) }); log('Catégorie ' + c.cat); }
    else { if (cat.name !== c.cat) log('Catégorie « ' + cat.name + ' » renommée'); await call('PATCH', '/channels/' + cat.id, { name: c.cat, position: pos, permission_overwrites: ow(c.acc) }).catch(() => {}); }
    pos++;
    for (const ch of c.chans) {
      const type = ch.type || 0;
      const same = x => !used.has(x.id) && (ch.stat ? (x.type === 2 && x.name.startsWith(ch.name.split(':')[0])) : true) && (x.type === type || (type === 0 && x.type === 5) || (type === 15 && x.type === 0 && (ch.rename || []).includes(x.name))) && (x.name === ch.name || x.name === ch.name.toLowerCase() || (ch.rename || []).includes(x.name));
      let ex = ch.stat ? chans.find(x => !used.has(x.id) && x.type === 2 && x.name.startsWith(ch.name.split(':')[0])) : chans.find(same);
      const body = { name: ex && ch.stat ? ex.name : ch.name, parent_id: cat.id, permission_overwrites: ow(c.acc, ch) };
      if (type === 0 || type === 15) body.topic = ch.topic;
      if (type === 15 && ch.tags) {
        const keep = (ex0 => (ex0 && ex0.available_tags) || [])(chans.find(same));
        body.available_tags = ch.tags.map(([n, e]) => Object.assign({ name: n, emoji_name: e, moderated: false }, (keep.find(t => t.name === n) || {}).id ? { id: keep.find(t => t.name === n).id } : {}));
        body.default_reaction_emoji = { emoji_name: ch.react };
        body.default_sort_order = 0;
      }
      if (!ex) { ex = await call('POST', '/guilds/' + gid + '/channels', { ...body, type }); log((type === 2 ? '🔊 ' : '#') + ch.name); }
      else {
        if (ex.name !== ch.name) log('« ' + ex.name + ' » renommé en ' + ch.name);
        await call('PATCH', '/channels/' + ex.id, body);
      }
      used.add(ex.id); out[ch.name] = ex.id;
      if (type === 15 && ch.first && ex.type === 15) {        // premier post du forum (une seule fois)
        try {
          const act = await call('GET', '/guilds/' + gid + '/threads/active');
          const fresh = await call('GET', '/channels/' + ex.id);
          const has = (act.threads || []).some(t => t.parent_id === ex.id) || fresh.last_message_id;
          if (!has) {
            const tag = (fresh.available_tags || []).find(t => t.name === ch.first.tag);
            await call('POST', '/channels/' + ex.id + '/threads', { name: ch.first.name, applied_tags: tag ? [tag.id] : [],
              message: { embeds: [{ color: D.RED, title: ch.first.name, description: ch.first.text, footer: { text: 'FLIXORA' } }] } });
            log('Premier post dans ' + ch.name);
          }
        } catch (e) { log('⚠️ Forum ' + ch.name + ' : ' + e.message); }
      }
      await sleep(150);
    }
  }
  // ---- messages (chaque salon une seule fois : s'il y a déjà un message du bot, on n'en remet pas)
  try { await call('PATCH', '/guilds/' + gid, { system_channel_id: out['🚀・boosts'] || out['👋・bienvenue'], system_channel_flags: 1 | 4 | 8 }); } catch (e) {}
  const fix = m => extras && extras.skin ? extras.skin(m) : m;
  // un message du bot dans un salon : s'il existe déjà, on le MET À JOUR (nouveau texte, nouvelle bannière) ; sinon on le poste
  const once = async (name, m, old) => {
    const id = out[name]; if (!id) return;
    const e0 = (m.embeds && m.embeds[0]) || {}, t0 = e0.title, a0 = e0.author && e0.author.name;
    const body = fix(m), e1 = (body.embeds && body.embeds[0]) || {};
    const keys = [t0, a0, e1.title, e1.author && e1.author.name].concat(old || []).filter(Boolean);
    const same = x => x.author && x.author.id === app && (x.embeds || []).some(e => keys.some(k => k === e.title || (e.author && e.author.name === k)));
    let found = null;
    try { const last = await call('GET', '/channels/' + id + '/messages?limit=30'); found = (last || []).find(same) || null; } catch (e) {}
    const clean = Object.assign({}, body); delete clean.flags;
    if (found) return call('PATCH', '/channels/' + id + '/messages/' + found.id, clean).then(() => log('Message mis à jour dans ' + name)).catch(e => log('⚠️ ' + name + ' : ' + e.message));
    await call('POST', '/channels/' + id + '/messages', body).then(() => log('Message posté dans ' + name)).catch(e => log('⚠️ ' + name + ' : ' + e.message));
  };
  const E = (title, description, more) => ({ embeds: [Object.assign({ color: D.RED, title, description, footer: { text: 'Propulsé par FLIXORA · fait par math_0235' } }, more || {})] });
  const BANNER = { image: { url: 'https://flixora-bot-discord.vercel.app/banner.png?v=3' } };
  const LOGO = 'https://flixora-bot-discord.vercel.app/icone.png';
  // le message de bienvenue : façon page de manga, en 4 étapes claires, avec les liens directs
  await once('👋・bienvenue', {
    embeds: [{ color: D.RED, title: '🍿 Bienvenue sur FLIXORA !', author: { name: 'FLIXORA · le cinéma privé de math_0235', icon_url: LOGO }, thumbnail: { url: LOGO },
      description: 'Installe-toi, les lumières s\'éteignent… 🎬\nIci, tu regardes des **films**, des **séries** et des **animés** sur ton téléphone, ton PC et ta télé.',
      fields: [
        { name: '① Lis les règles', value: 'Dans <#' + out['📜・règles'] + '>, puis réponds aux 3 petites questions pour débloquer le serveur.' },
        { name: '② Demande ton accès', value: 'Dans <#' + out['📁・catalogue'] + '>, clique **🔑 Demander l\'accès**. math_0235 accepte, et tu reçois un message privé.' },
        { name: '③ Installe FLIXORA', value: '📱 Android : l\'appli · 💻 PC : FLIXORA.exe · 🌐 iPhone, Mac, tablette : FLIXORA Web. Connecte-toi avec Discord, c\'est tout.' },
        { name: '④ Profite', value: '🎭 Choisis tes notifications dans <#' + out['🎭・rôles'] + '> · 💬 Viens parler films dans <#' + out['💬・discussion'] + '>.' }
      ],
      image: BANNER.image, footer: { text: 'Accès privé, sur invitation · fait par math_0235' } }],
    components: [{ type: 1, components: [
      { type: 2, style: 5, label: 'FLIXORA Web', url: 'https://flixora-bot-discord.vercel.app/', emoji: { name: '🌐' } },
      { type: 2, style: 5, label: 'Appli Android', url: 'https://github.com/' + D.REPO + '/releases/latest/download/FLIXORA.apk', emoji: { name: '📱' } },
      { type: 2, style: 5, label: 'Pour PC', url: 'https://github.com/' + D.REPO + '/releases/latest/download/FLIXORA.exe', emoji: { name: '💻' } } ] }]
  }, ['Bienvenue sur FLIXORA 🍿', 'Bienvenue sur FLIXORA']);
  await once('📜・règles', E('Règles du serveur', RULES.join('\n\n')));
  await once('📜・règles', { ...E('Débloquer le serveur', 'Pour voir tous les salons, réponds à **3 petites questions**.\nClique sur le bouton ci-dessous 👇'),
    components: [{ type: 1, components: [{ type: 2, style: 3, label: 'Débloquer le serveur', custom_id: 'flx:quiz', emoji: { name: '🔑' } }] }] });
  // ceux qui sont déjà sur le serveur gardent tout : ils reçoivent 🍿 Spectateur sans questionnaire
  try {
    const sp = roles['🍿 Spectateur']; let n = 0;
    const ms = await call('GET', '/guilds/' + gid + '/members?limit=1000');
    for (const m of ms || []) if (!m.user.bot && !(m.roles || []).includes(sp) && n < 150) { await call('PUT', '/guilds/' + gid + '/members/' + m.user.id + '/roles/' + sp).catch(() => {}); n++; }
    if (n) log(n + ' membre(s) déjà présents ont reçu 🍿 Spectateur (pas besoin du questionnaire)');
  } catch (e) { log('⚠️ Membres déjà présents : active « Server Members Intent » dans le portail Discord, puis relance /installer'); }
  await once('🎭・rôles', { ...E('Choisis tes rôles', '🔔 **Nouveautés** : être prévenu quand un film ou une série arrive.\n🎉 **Giveaways** : être prévenu des concours.\n\nClique encore pour enlever le rôle.'),
    components: [{ type: 1, components: [{ type: 2, style: 2, label: 'Nouveautés', custom_id: 'flx:role:🔔 Nouveautés', emoji: { name: '🔔' } }, { type: 2, style: 2, label: 'Giveaways', custom_id: 'flx:role:🎉 Giveaways', emoji: { name: '🎉' } }] }] });
  await once('🚀・boosts', E('Merci pour les boosts 🚀', 'Chaque boost rend le serveur plus beau.\n\n🎁 **Tu boostes le serveur ?** Tu reçois un **objet surprise** de la Boutique FLIXORA (cadre, pseudo, effet ou bannière), directement dans ton inventaire.\nLes remerciements s\'affichent ici.'), ['Merci pour les boosts 🚀', 'Merci pour les boosts']);
  await once('🔐・codes', E('Codes secrets FLIXORA', 'Tape un de ces numéros dans la **recherche** de l\'appli (ou de FLIXORA Web) : tu tombes direct sur le genre caché.\n\n' +
    [['6548', 'Comédie'], ['8711', 'Horreur'], ['1365', 'Action'], ['5763', 'Drame'], ['1492', 'Science-fiction'], ['7424', 'Animés'], ['4698', 'Animation'],
     ['783', 'Familial'], ['8883', 'Romance'], ['8933', 'Thriller'], ['6839', 'Documentaires'], ['9744', 'Fantastique'], ['5824', 'Policier'], ['7442', 'Aventure'],
     ['11714', 'Guerre'], ['1701', 'Musique'], ['9994', 'Mystère'], ['7700', 'Western'], ['5349', 'Histoire'], ['107985', 'Films de Noël']]
      .map(function(c){ return '`' + c[0] + '` · ' + c[1]; }).join('\n') + '\n\nGarde-les pour toi 🤫'));
  await once('🤖・commandes', E('Les commandes', '`/film` chercher un titre\n`/nouveautes` les derniers ajouts\n`/continuer` reprendre où tu t\'étais arrêté\n`/flixora` le panneau en privé'));
  if (extras && extras.panel) await once('📁・catalogue', extras.panel, ['FLIXORA']);
  const T = tops((extras && extras.items) || []);
  for (const k of Object.keys(T)) await once(k, E(T[k].title, T[k].l.join('\n') || 'Rien pour l\'instant.'));
  const its = ((extras && extras.items) || []).filter(i => i.type !== 'serie');
  if (its.length >= 2) {
    const a = its[Math.floor(Math.random() * its.length)]; let b = a; while (b === a) b = its[Math.floor(Math.random() * its.length)];
    await once('📊・versus', { poll: { question: { text: 'Versus : lequel tu préfères ?' }, answers: [{ poll_media: { text: a.title.slice(0, 55), emoji: { name: '🎬' } } }, { poll_media: { text: b.title.slice(0, 55), emoji: { name: '🎬' } } }], duration: 168, allow_multiselect: false } });
  }
  await once('🎉・annonces-giveaway', E('Giveaways', 'Les concours FLIXORA arrivent ici. Prends le rôle 🎉 Giveaways dans <#' + out['🎭・rôles'] + '> pour être prévenu.'));
  await once('✨・partenaire', E('Partenaires', 'Tu veux devenir partenaire ? Ouvre un ticket dans <#' + out['🎫・ouvrir-ticket'] + '>.'));
  await once('🌞・notre-affiche', E('FLIXORA', '🍿 **FLIXORA**, le cinéma privé entre amis.\nFilms, séries et animés, sur téléphone et sur PC.', BANNER));
  await once('🎫・ouvrir-ticket', { ...E('Support', 'Un souci avec l\'appli, ton accès ou un film ?\nClique sur le bouton : un salon privé s\'ouvre entre toi et le staff.'),
    components: [{ type: 1, components: [{ type: 2, style: 1, label: 'Ouvrir un ticket', custom_id: 'flx:ticket', emoji: { name: '🎫' } }] }] });
  return out;
}

module.exports = { install, PLAN, ROLES, P, S, CHAT, tops, lineOf };
