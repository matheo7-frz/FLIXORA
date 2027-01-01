// À ouvrir UNE fois (et après chaque mise à jour du bot) : https://TON-BOT.vercel.app/api/setup?key=TON_SECRET
// Crée le rôle FLIXORA, les salons privés du bot et enregistre les commandes /…
const D = require('../lib/discord');

const COMMANDS = [
  { name: 'flixora', description: 'Le panneau FLIXORA : accès, nouveautés, recherche' },
  { name: 'panneau', description: '(Propriétaire) Poser le panneau FLIXORA dans ce salon' },
  { name: 'film', description: 'Chercher un film ou une série sur FLIXORA', options: [{ type: 3, name: 'titre', description: 'Le titre', required: true }] },
  { name: 'nouveautes', description: 'Les derniers films et séries ajoutés' },
  { name: 'acces', description: 'Demander l\'accès à FLIXORA' },
  { name: 'continuer', description: 'Ce que tu étais en train de regarder' },
  { name: 'installer', description: '(Propriétaire) Transformer le serveur en Cinéma FLIXORA (rôles, salons, permissions)' },
  { name: 'retirer', description: '(Propriétaire) Retirer l\'accès FLIXORA de quelqu\'un', options: [{ type: 6, name: 'membre', description: 'La personne', required: true }] },
  { name: 'remettre', description: '(Propriétaire) Remettre l\'accès FLIXORA à quelqu\'un', options: [{ type: 6, name: 'membre', description: 'La personne', required: true }] }
];

module.exports = async (req, res) => {
  if (require('../lib/guard')(req, res)) return;   // anti-DDoS
  const out = [];
  const page = (ok) => res.status(ok ? 200 : 400).setHeader('Content-Type', 'text/html; charset=utf-8')
    .send('<meta name=viewport content="width=device-width"><body style="background:#111;color:#eee;font:16px system-ui;padding:24px"><h2 style="color:#ffffff">FLIXORA · installation du bot</h2><ul>' + out.map(x => '<li style="margin:8px 0">' + x + '</li>').join('') + '</ul></body>');
  if (!process.env.FLIXORA_SECRET || req.query.key !== process.env.FLIXORA_SECRET) { out.push('❌ Mauvaise clé : ajoute ?key=TON_SECRET (le « Secret du bot » de FLIXORA Server).'); return page(false); }
  try {
    const app = D.appId();
    const g = await D.guildInfo();
    const gid = g.guild;
    await D.api('PUT', '/applications/' + app + '/guilds/' + gid + '/commands', COMMANDS);
    out.push('✅ Commandes /flixora, /panneau, /film, /nouveautes, /acces, /continuer, /retirer, /remettre, /installer enregistrées');
    const roles = await D.api('GET', '/guilds/' + gid + '/roles');
    if (!roles.find(r => r.name === 'FLIXORA' && !r.managed)) {
      await D.api('POST', '/guilds/' + gid + '/roles', { name: 'FLIXORA', color: D.RED, mentionable: false });
      out.push('✅ Rôle « FLIXORA » créé (les personnes acceptées le reçoivent)');
    } else out.push('✔ Rôle « FLIXORA » déjà là');
    if (!roles.find(r => r.name === 'Amis FLIXORA' && !r.managed)) {
      await D.api('POST', '/guilds/' + gid + '/roles', { name: 'Amis FLIXORA', color: 0x46D369, mentionable: false });
      out.push('✅ Rôle « Amis FLIXORA » créé : donne-le à tes proches, ils seront acceptés tout seuls');
    } else out.push('✔ Rôle « Amis FLIXORA » déjà là');
    const chans = await D.api('GET', '/guilds/' + gid + '/channels');
    const priv = [
      { id: gid, type: 0, deny: '1024' },                                        // @everyone : ne voit pas
      { id: app, type: 1, allow: String(1024 + 2048 + 16384 + 32768 + 65536) },  // le bot : voit, écrit, joint des fichiers
      { id: D.OWNER, type: 1, allow: String(1024 + 65536) }                      // toi : tu vois
    ];
    for (const [name, topic] of [['flixora-donnees', 'Données de FLIXORA (le catalogue envoyé par ton PC). Ne rien écrire ici.'],
      ['flixora-demandes', 'Les demandes de films et séries des membres.']]) {
      if (!chans.find(c => c.name === name)) {
        await D.api('POST', '/guilds/' + gid + '/channels', { name, type: 0, topic, permission_overwrites: priv });
        out.push('✅ Salon privé #' + name + ' créé (visible seulement par toi et le bot)');
      } else out.push('✔ Salon #' + name + ' déjà là');
    }
    out.push('👉 Dernière étape : dans le salon de ton choix, tape <b>/panneau</b> pour poser le panneau FLIXORA.');
    out.push('⚠️ Dans Paramètres du serveur → Rôles, mets le rôle du bot AU-DESSUS du rôle « FLIXORA », sinon il ne peut pas le donner.');
    return page(true);
  } catch (e) {
    out.push('❌ ' + e.message + ' — vérifie DISCORD_TOKEN et que le bot est bien invité sur ton serveur (avec la permission Administrateur ou Gérer les rôles + Gérer les salons).');
    return page(false);
  }
};
