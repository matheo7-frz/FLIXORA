// Protection anti-DDoS légère pour les fonctions du site (en plus de la protection automatique de Vercel) :
// une même adresse ne peut pas appeler plus de 60 fois par minute. Au-delà : « 429 Trop de demandes ».
const hits = new Map();
module.exports = function guard(req, res, max = 60) {
  const ip = String(req.headers['x-real-ip'] || (req.headers['x-forwarded-for'] || '').split(',')[0] || '').trim() || 'inconnu';
  const now = Date.now();
  let h = hits.get(ip);
  if (!h || now - h.t > 60000) { h = { t: now, n: 0 }; hits.set(ip, h); }
  h.n++;
  if (hits.size > 5000) for (const [k, v] of hits) if (now - v.t > 60000) hits.delete(k);
  if (h.n > max) {
    res.statusCode = 429;
    res.setHeader('Retry-After', '30');
    res.setHeader('Content-Type', 'text/plain; charset=utf-8');
    res.end('Trop de demandes. Réessaie dans un moment.');
    return true;
  }
  return false;
};
