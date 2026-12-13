// Lien « Regarder » du bot : vérifie que la personne est acceptée, puis ouvre le film dans l'APK ou dans le navigateur (PC).
const crypto = require('crypto');
const D = require('../lib/discord');

const sig = uid => crypto.createHmac('sha256', process.env.FLIXORA_SECRET || '').update('w:' + uid).digest('hex').slice(0, 20);
const esc = s => String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

function page(res, code, body) {
  res.status(code).setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.send('<!doctype html><html lang=fr><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>FLIXORA</title>' +
    '<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0b0b0d;color:#eee;font:16px system-ui,Segoe UI,sans-serif}' +
    '.c{max-width:420px;padding:28px;text-align:center}img{width:84px;height:84px}h1{color:#e50914;letter-spacing:2px;margin:10px 0 4px}h2{margin:18px 0 6px;font-size:22px}' +
    'p{color:#aaa;line-height:1.5}a.b{display:block;margin:12px 0;padding:15px;border-radius:8px;text-decoration:none;font-weight:700;color:#fff;background:#e50914}' +
    'a.g{background:#2a2a2e}small{color:#666}</style><div class=c><img src="/icone.png" alt=""><h1>FLIXORA</h1>' + body + '</div></html>');
}

module.exports = async (req, res) => {
  const uid = String(req.query.u || ''), id = String(req.query.t || ''), s = String(req.query.s || '');
  if (!/^\d{5,25}$/.test(uid) || !/^[A-Za-z0-9_.-]{1,80}$/.test(id) || s !== sig(uid)) return page(res, 403, '<p>Ce lien n\'est pas valide.</p>');
  try {
    D.patient = true;
    let ok = uid === D.OWNER;
    if (!ok) {
      const g = await D.guildInfo();
      const m = await D.api('GET', '/guilds/' + g.guild + '/members/' + uid).catch(() => null);
      ok = !!(m && (m.roles || []).some(r => r === g.role || r === g.friends));
    }
    if (!ok) return page(res, 403, '<p>Tu n\'as pas (ou plus) l\'accès à FLIXORA.<br>Demande-le avec le bouton « Demander l\'accès » sur Discord.</p>');
    const c = await D.catalog();
    const it = (c.items || []).find(x => x.id === id) || {};
    const pc = String(c.pc || '').replace(/\/$/, '');
    let nm = '';
    try { const u = await D.api('GET', '/users/' + uid); nm = u.global_name || u.username || ''; } catch (e) {}
    const web = pc ? pc + '/app?k=' + encodeURIComponent(D.userKey(uid)) + '&open=' + encodeURIComponent(id) + (nm ? '&n=' + encodeURIComponent(nm) : '') : '';
    const apk = 'intent://open?id=' + encodeURIComponent(id) + '#Intent;scheme=flixora;package=com.math0235.flixora;S.browser_fallback_url=' +
      encodeURIComponent('https://github.com/' + D.REPO + '/releases/latest/download/FLIXORA.apk') + ';end';
    const android = /android/i.test(req.headers['user-agent'] || '');
    const bApk = '<a class=b href="' + esc(apk) + '">📱 Ouvrir dans l\'appli FLIXORA</a>';
    const bWeb = web ? '<a class="b' + (android ? ' g' : '') + '" href="' + esc(web) + '">💻 Regarder dans le navigateur</a>' : '<p>Le PC FLIXORA est éteint pour le moment.</p>';
    return page(res, 200, '<h2>' + esc(it.title || 'Ton film') + (it.year ? ' <small>(' + esc(it.year) + ')</small>' : '') + '</h2>' +
      '<p>' + esc((it.desc || '').slice(0, 160)) + '</p>' + (android ? bApk + bWeb : bWeb + bApk) +
      '<p><small>Si l\'appli ne s\'ouvre pas, installe-la puis reclique sur le lien.</small></p>');
  } catch (e) {
    return page(res, 500, '<p>Oups : ' + esc(e.message) + '. Réessaie dans un instant.</p>');
  }
};
module.exports.sig = sig;
