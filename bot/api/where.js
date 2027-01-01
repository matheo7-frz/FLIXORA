// Adresse Internet actuelle du PC FLIXORA (elle change à chaque démarrage du tunnel Cloudflare).
// Les applis la demandent quand l'ancienne ne répond plus. L'adresse seule ne donne accès à rien sans connexion Discord.
// On teste les adresses connues (Cloudflare d'abord, puis Tailscale en secours) et on donne la première qui répond.
const D = require('../lib/discord');

async function alive(u) {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 4000);
  try {
    const r = await fetch(u + '/api/ping', { signal: ctl.signal, headers: { 'User-Agent': 'FLIXORA bot' } });
    return r.status < 500;
  } catch (e) { return false; } finally { clearTimeout(t); }
}

module.exports = async (req, res) => {
  if (require('../lib/guard')(req, res)) return;   // anti-DDoS
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Access-Control-Allow-Origin', '*');
  try {
    D.patient = true;
    const c = (await D.catalog()) || {};
    const list = [];
    for (const u of [c.pc].concat(c.hosts || [])) {
      const s = String(u || '').replace(/\/$/, '');
      if (/^https:\/\//.test(s) && !list.includes(s)) list.push(s);
    }
    // Cloudflare d'abord (marche partout) ; Tailscale Funnel (….ts.net) seulement en secours
    list.sort((a, b) => (/\.ts\.net$/.test(a) ? 1 : 0) - (/\.ts\.net$/.test(b) ? 1 : 0));
    if (!list.length) return res.status(200).json({ ok: false, pc: '' });
    const ok = await Promise.all(list.map(alive));
    const i = ok.indexOf(true);
    return res.status(200).json({ ok: i >= 0, pc: list[i >= 0 ? i : 0], all: list });
  } catch (e) {
    return res.status(200).json({ ok: false, pc: '' });
  }
};
