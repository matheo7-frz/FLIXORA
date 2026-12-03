// FLIXORA — /api/serveur
// Le programme du PC envoie ici son adresse publique (elle change à chaque démarrage).
// Le site et l'APK la lisent pour savoir où sont les vidéos.
// Stockage : Upstash Redis (gratuit, à ajouter en 1 clic dans Vercel > Storage).

const CLE_REDIS = "flixora:serveur";

function redis() {
  const url = process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL;
  const token = process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN;
  if (!url || !token) return null;
  return async (commande) => {
    const r = await fetch(url, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(commande),
    });
    const j = await r.json();
    if (j.error) throw new Error(j.error);
    return j.result;
  };
}

async function lireCorps(req) {
  if (req.body && typeof req.body === "object") return req.body;
  if (typeof req.body === "string") { try { return JSON.parse(req.body); } catch { return {}; } }
  return {};
}

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();

  const db = redis();
  if (!db) return res.status(200).json({ url: null, erreur: "Base Redis pas encore reliée au projet Vercel" });

  try {
    if (req.method === "POST") {
      const { url, cle } = await lireCorps(req);
      if (!process.env.FLIXORA_CLE || cle !== process.env.FLIXORA_CLE) {
        return res.status(401).json({ erreur: "Mauvaise clé" });
      }
      if (typeof url !== "string" || !/^https:\/\/[a-z0-9.-]+(:\d+)?\/?$/i.test(url)) {
        return res.status(400).json({ erreur: "Adresse invalide" });
      }
      await db(["SET", CLE_REDIS, JSON.stringify({ url: url.replace(/\/$/, ""), maj: Date.now() })]);
      return res.status(200).json({ ok: true });
    }
    const v = await db(["GET", CLE_REDIS]);
    const data = v ? JSON.parse(v) : {};
    return res.status(200).json({ url: data.url || null, maj: data.maj || null });
  } catch (e) {
    return res.status(500).json({ erreur: String(e.message || e) });
  }
};
