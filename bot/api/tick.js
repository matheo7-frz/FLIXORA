// Toutes les 5 minutes (GitHub Actions) : bienvenue des nouveaux, compteurs, nouveautés,
// film du jour, devine le film, versus du jour, tops et sorties à jour. Ne poste jamais deux fois la même chose.
const D = require('../lib/discord');
const ICONS = require('../lib/icons');
const INSTALL = require('../lib/install');
const welcome = require('./welcome');

const DAY = 864e5;
const ms = a => (a || 0) < 1e12 ? (a || 0) * 1000 : a;
const pick = l => l[Math.floor(Math.random() * l.length)];
const isAnime = it => (it.genres || []).some(g => /anim/i.test(g));
const cardOf = (it, title) => ({ color: D.RED, title: title || it.title, description: [title ? '**' + it.title + '**' + (it.year ? ' (' + it.year + ')' : '') : '', (it.desc || '').slice(0, 350)].filter(Boolean).join('\n\n'),
  footer: { text: [it.type === 'serie' ? 'Série' : 'Film', it.year, (it.genres || []).slice(0, 3).join(', '), it.score ? '👍 ' + it.score + ' %' : ''].filter(Boolean).join(' · ') + '  —  FLIXORA' } });

module.exports = async (req, res) => {
  const out = {};
  const step = async (k, f) => { try { out[k] = await f(); } catch (e) { out[k] = 'erreur : ' + e.message; } };
  try {
    D.patient = true;
    const g = await D.guildInfo();
    const gid = g.guild, app = D.appId();
    const [chans, roles, cat] = await Promise.all([D.api('GET', '/guilds/' + gid + '/channels'), D.api('GET', '/guilds/' + gid + '/roles'), D.catalog()]);
    const items = (cat && cat.items) || [];
    const ch = n => chans.find(c => c.name === n);
    const have = await ICONS.get(false, 3000);
    const skin = m => ICONS.skin(m, have);
    const lastBot = async (c, n) => ((await D.api('GET', '/channels/' + c.id + '/messages?limit=' + (n || 50))) || []).filter(m => m.author && m.author.id === app);
    const daily = async (name, make) => {                    // une fois par jour
      const c = ch(name); if (!c) return 'pas de salon';
      const mine = await lastBot(c, 20);
      if (mine.length && Date.now() - Date.parse(mine[0].timestamp) < 20 * 3600e3) return 'déjà fait aujourd\'hui';
      const m = make(); if (!m) return 'rien à poster';
      await D.api('POST', '/channels/' + c.id + '/messages', skin(m)); return 'posté';
    };

    await step('bienvenue', () => welcome.run(g, chans, roles));

    await step('compteurs', async () => {
      let n = 0;
      try { const ms0 = await D.api('GET', '/guilds/' + gid + '?with_counts=true'); n = ms0.approximate_member_count || 0; } catch (e) {}
      const want = { '👥 Membres': n, '🎬 Films': items.filter(i => i.type !== 'serie').length, '📺 Séries': items.filter(i => i.type === 'serie').length };
      const done = [];
      for (const k of Object.keys(want)) {
        const c = chans.find(x => x.type === 2 && x.name.startsWith(k));
        const nm = k + ' : ' + want[k];
        if (c && c.name !== nm && (k !== '👥 Membres' || n)) { await D.api('PATCH', '/channels/' + c.id, { name: nm }).catch(() => {}); done.push(nm); }
      }
      return done;
    });

    await step('nouveautes', async () => {
      const c = ch('✨・nouveautés'); if (!c || !items.length) return 'rien';
      const seen = new Set((await lastBot(c, 100)).flatMap(m => (m.embeds || []).map(e => e.title)));
      const notif = roles.find(r => r.name === '🔔 Nouveautés');
      const nw = items.filter(i => Date.now() - ms(i.added) < 3 * DAY && !seen.has(i.title)).sort((a, b) => ms(a.added) - ms(b.added)).slice(0, 5);
      for (const it of nw) await D.api('POST', '/channels/' + c.id + '/messages', skin({ content: (notif ? '<@&' + notif.id + '> ' : '') + '🍿 **Nouveau sur FLIXORA !**',
        allowed_mentions: { roles: notif ? [notif.id] : [] }, embeds: [cardOf(it)] }));
      return nw.map(i => i.title);
    });

    await step('film_du_jour', () => daily('🎲・film-du-jour', () => {
      const l = items.filter(i => i.desc); if (!l.length) return null;
      const it = pick(l);
      return { embeds: [cardOf(it, '🎲 Le film du jour')], content: '' };
    }));

    await step('devine', () => daily('🧩・devine-le-film', () => {
      const l = items.filter(i => (i.desc || '').length > 60); if (!l.length) return null;
      const it = pick(l);
      let d = it.desc.slice(0, 400);
      for (const w of it.title.split(/[\s:,'’.!?-]+/).filter(w => w.length > 2)) d = d.replace(new RegExp(w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), '▒▒▒');
      return { embeds: [{ color: D.RED, title: '🧩 Devine le film !', description: d + '\n\n' + [it.type === 'serie' ? '📺 Série' : '🎬 Film', it.year, (it.genres || []).slice(0, 2).join(', ')].filter(Boolean).join(' · ') +
        '\n\nRéponds ici 👇\nLa réponse : ||' + it.title + '||', footer: { text: 'Un nouveau chaque jour · FLIXORA' } }] };
    }));

    await step('versus', () => daily('📊・versus', () => {
      const l = items.filter(i => i.type !== 'serie'); if (l.length < 2) return null;
      const a = pick(l); let b = a; while (b === a) b = pick(l);
      return { poll: { question: { text: 'Versus du jour : lequel tu préfères ?' }, answers: [{ poll_media: { text: a.title.slice(0, 55), emoji: { name: '🎬' } } }, { poll_media: { text: b.title.slice(0, 55), emoji: { name: '🎬' } } }], duration: 24, allow_multiselect: false } };
    }));

    await step('tops', async () => {
      const T = INSTALL.tops(items); const done = [];
      for (const k of Object.keys(T)) {
        const c = ch(k); if (!c) continue;
        const desc = T[k].l.join('\n') || 'Rien pour l\'instant.';
        const m = (await lastBot(c, 10)).find(x => (x.embeds || []).some(e => e.title === T[k].title));
        const body = skin({ embeds: [{ color: D.RED, title: T[k].title, description: desc, footer: { text: 'Mis à jour automatiquement · FLIXORA' } }] });
        if (!m) { await D.api('POST', '/channels/' + c.id + '/messages', body); done.push(k); }
        else if ((m.embeds[0].description || '') !== body.embeds[0].description) { await D.api('PATCH', '/channels/' + c.id + '/messages/' + m.id, body); done.push(k); }
      }
      return done;
    });
    return res.status(200).json({ ok: true, ...out });
  } catch (e) {
    return res.status(200).json({ ok: false, why: e.message, ...out });
  }
};
