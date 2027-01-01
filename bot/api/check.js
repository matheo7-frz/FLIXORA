// Page de contrôle : https://…vercel.app/api/check?key=TON_SECRET — n'affiche JAMAIS le jeton lui-même
module.exports = async (req, res) => {
  if (require('../lib/guard')(req, res)) return;   // anti-DDoS
  const out = [];
  const ok = (b, t) => out.push((b ? '✅ ' : '❌ ') + t);
  if (!process.env.FLIXORA_SECRET || req.query.key !== process.env.FLIXORA_SECRET) { out.push('❌ Mauvaise clé : ajoute ?key=TON_SECRET'); }
  else {
    const raw = process.env.DISCORD_TOKEN || '';
    const t = raw.trim();
    ok(raw.length > 0, 'DISCORD_TOKEN présent (' + raw.length + ' caractères)');
    ok(raw === t, raw === t ? 'pas d\'espace ni de retour à la ligne en trop' : 'il y a des espaces ou un retour à la ligne au début ou à la fin : efface et recolle');
    ok(!/^bot\s/i.test(t) && !/^["']/.test(t), 'pas de « Bot » ni de guillemets devant');
    ok(t.split('.').length === 3, 'forme d\'un jeton (3 parties séparées par des points) : ' + t.split('.').length + ' partie(s)');
    let app = '';
    try { app = Buffer.from(t.split('.')[0], 'base64').toString(); } catch (e) {}
    ok(app === '1577735928166748383', 'jeton de l\'appli FLIXORA (' + (app || '?') + ')');
    try {
      const r = await fetch('https://discord.com/api/v10/users/@me', { headers: { Authorization: 'Bot ' + t } });
      const d = await r.json().catch(() => ({}));
      ok(r.ok, r.ok ? 'Discord accepte le jeton : bot « ' + d.username + ' »' : 'Discord REFUSE ce jeton (' + r.status + ') : il a été réinitialisé après avoir été collé dans Vercel');
    } catch (e) { ok(false, 'Discord injoignable : ' + e.message); }
    const pk = (process.env.DISCORD_PUBLIC_KEY || '').trim();
    ok(/^[0-9a-f]{64}$/.test(pk), 'DISCORD_PUBLIC_KEY : ' + pk.length + ' caractères');
    out.push('ℹ️ Déploiement : ' + (process.env.VERCEL_GIT_COMMIT_SHA || '?').slice(0, 7) + ' · ' + (process.env.VERCEL_DEPLOYMENT_ID || '').slice(-6));
  }
  res.status(200).setHeader('Content-Type', 'text/html; charset=utf-8')
    .send('<meta name=viewport content="width=device-width"><body style="background:#111;color:#eee;font:16px system-ui;padding:24px"><h2 style="color:#ffffff">FLIXORA · contrôle du bot</h2>' + out.map(x => '<p>' + x + '</p>').join('') + '</body>');
};
