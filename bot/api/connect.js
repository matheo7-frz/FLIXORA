// L'appli FLIXORA (téléphone ou PC) demande l'accès avec la connexion Discord : plus aucun code à coller.
// Entrée : { token } (jeton Discord de la personne). Sortie : { code, hosts, name } si elle a le rôle FLIXORA.
const D = require('../lib/discord');

// profil Discord comme dans l'appli : photo (animée si Nitro), bannière, décoration d'avatar, couleur
function profile(me) {
  const cdn = 'https://cdn.discordapp.com/';
  const anim = h => String(h || '').startsWith('a_');
  const dd = me.avatar_decoration_data;
  const acc = me.accent_color != null ? me.accent_color : me.banner_color;
  return {
    id: me.id, name: me.global_name || me.username, user: me.username,
    avatar: me.avatar ? cdn + 'avatars/' + me.id + '/' + me.avatar + (anim(me.avatar) ? '.gif' : '.png') + '?size=256' : '',
    banner: me.banner ? cdn + 'banners/' + me.id + '/' + me.banner + (anim(me.banner) ? '.gif' : '.png') + '?size=600' : '',
    deco: dd && dd.asset ? cdn + 'avatar-decoration-presets/' + dd.asset + '.png?size=240&passthrough=true' : '',
    color: typeof acc === 'number' ? '#' + ('000000' + acc.toString(16)).slice(-6) : (typeof acc === 'string' ? acc : '')
  };
}

module.exports.config = { api: { bodyParser: false } };

module.exports = async (req, res) => {
  if (require('../lib/guard')(req, res)) return;   // anti-DDoS
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (req.method !== 'POST') return res.status(405).json({ error: 'POST' });
  let token = '';
  try { token = JSON.parse(await D.readBody(req) || '{}').token || ''; } catch (e) {}
  if (!/^[A-Za-z0-9._-]{10,200}$/.test(token)) return res.status(400).json({ error: 'Connexion Discord invalide' });
  let me;
  try {
    const r = await fetch('https://discord.com/api/v10/users/@me', { headers: { Authorization: 'Bearer ' + token } });
    if (!r.ok) throw new Error(r.status);
    me = await r.json();
  } catch (e) { return res.status(401).json({ error: 'Discord n\'a pas confirmé ta connexion, réessaie.' }); }
  const g = await D.guildInfo();
  let ok = String(me.id) === D.OWNER;
  if (!ok && g.role) {
    try { const m = await D.api('GET', '/guilds/' + g.guild + '/members/' + me.id); ok = (m.roles || []).includes(g.role) || (!!g.friends && (m.roles || []).includes(g.friends)); } catch (e) { ok = false; }
  }
  if (!ok) return res.status(403).json({ error: 'Tu n\'as pas encore accès. Va sur le serveur Discord, salon FLIXORA, et clique « Demander l\'accès ».', ask: true });
  const c = await D.catalog();
  return res.status(200).json({ code: D.userKey(me.id), hosts: c.hosts || [], name: c.name || 'FLIXORA', id: me.id,
    user: me.global_name || me.username, avatar: me.avatar ? 'https://cdn.discordapp.com/avatars/' + me.id + '/' + me.avatar + '.png?size=96' : '',
    profile: profile(me) });
};
