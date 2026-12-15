// Adresse Internet actuelle du PC FLIXORA (elle change à chaque démarrage du tunnel Cloudflare).
// Les applis la demandent quand l'ancienne ne répond plus. L'adresse seule ne donne accès à rien sans connexion Discord.
const D = require('../lib/discord');
module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('Access-Control-Allow-Origin', '*');
  try {
    D.patient = true;
    const c = await D.catalog();
    const pc = String((c && c.pc) || '');
    return res.status(200).json({ ok: !!pc, pc: /^https:\/\//.test(pc) ? pc.replace(/\/$/, '') : '' });
  } catch (e) {
    return res.status(200).json({ ok: false, pc: '' });
  }
};
