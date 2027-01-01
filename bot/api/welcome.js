// Bienvenue : appelé toutes les 5 minutes (GitHub Actions). Poste une carte pour chaque nouveau membre
// dans 👋・bienvenue (pseudo, photo, rôle, FLIXORA en bas) et lui donne le rôle 🍿 Spectateur. Ne poste jamais deux fois.
const D = require('../lib/discord');

module.exports = async (req, res) => {
  if (require('../lib/guard')(req, res)) return;   // anti-DDoS
  try {
    D.patient = true;
    const g = await D.guildInfo();
    const [chans, roles] = await Promise.all([D.api('GET', '/guilds/' + g.guild + '/channels'), D.api('GET', '/guilds/' + g.guild + '/roles')]);
    return res.status(200).json({ ok: true, nouveaux: await run(g, chans, roles) });
  } catch (e) { return res.status(200).json({ ok: false, why: e.message }); }
};

async function run(g, chans, roles) {
  const done = [];
  {
    const ch = chans.find(c => c.name === '👋・bienvenue') || chans.find(c => c.type === 0 && /bienvenue/i.test(c.name));
    if (!ch) return 'pas de salon bienvenue';
    const spect = roles.find(r => r.name === '🍿 Spectateur');
    // les nouveaux des 40 dernières minutes
    let members = [], after = '0';
    for (let k = 0; k < 5; k++) {
      const page = await D.api('GET', '/guilds/' + g.guild + '/members?limit=1000&after=' + after, undefined, 8000);
      members = members.concat(page); if (page.length < 1000) break; after = page[page.length - 1].user.id;
    }
    const fresh = members.filter(m => !m.user.bot && Date.now() - Date.parse(m.joined_at) < 40 * 60 * 1000);
    if (!fresh.length) return [];
    const last = await D.api('GET', '/channels/' + ch.id + '/messages?limit=100');
    const seen = new Set();
    for (const m of last || []) for (const x of (m.content || '').matchAll(/<@!?(\d+)>/g)) seen.add(x[1]);
    const count = members.filter(m => !m.user.bot).length;
    for (const m of fresh) {
      const u = m.user;
      if (seen.has(u.id)) continue;
      const name = m.nick || u.global_name || u.username;
      const av = u.avatar ? 'https://cdn.discordapp.com/avatars/' + u.id + '/' + u.avatar + '.png?size=256'
        : 'https://cdn.discordapp.com/embed/avatars/' + (Number(BigInt(u.id) >> 22n) % 6) + '.png';
      await D.api('POST', '/channels/' + ch.id + '/messages', {
        content: 'Bienvenue <@' + u.id + '> !',
        allowed_mentions: { users: [u.id] },
        embeds: [{
          color: D.RED,
          author: { name: 'FLIXORA · le cinéma privé de math_0235', icon_url: 'https://flixora-bot-discord.vercel.app/icone.png' },
          title: '🎬 ' + name + ' entre dans le cinéma !',
          description: 'Installe-toi, les lumières s\'éteignent… 🍿\nTu es le **membre n°' + count + '** de FLIXORA.',
          fields: [
            { name: '① Débloque le serveur', value: 'Réponds à **3 petites questions** avec le bouton ci-dessous. Tu deviens **' + (spect ? spect.name : '🍿 Spectateur') + '**.' },
            { name: '② Demande ton accès', value: 'Dans 📁・catalogue, clique **🔑 Demander l\'accès**.' },
            { name: '③ Regarde', value: 'Sur ton téléphone, ton PC ou ta télé, avec « Se connecter avec Discord ».' }
          ],
          thumbnail: { url: av },
          image: { url: 'https://flixora-bot-discord.vercel.app/banner.png?v=3' },
          footer: { text: 'Accès privé, sur invitation · fait par math_0235' },
          timestamp: m.joined_at
        }],
        components: [{ type: 1, components: [
          { type: 2, style: 3, label: 'Débloquer le serveur', custom_id: 'flx:quiz', emoji: { name: '🔑' } },
          { type: 2, style: 5, label: 'FLIXORA Web', url: 'https://flixora-bot-discord.vercel.app/', emoji: { name: '🌐' } } ] }]
      });
      done.push(name);
    }
    return done;
  }
}
module.exports.run = run;
