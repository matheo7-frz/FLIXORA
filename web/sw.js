// FLIXORA — service worker : le site s'ouvre même sans internet (pour les téléchargements)
// et prend toujours la dernière version quand il y a du réseau.
const SITE = "flixora-site-v3";
const IMAGES = "flixora-images";
const COQUILLE = ["/", "/index.html", "/style.css", "/app.js", "/config.js", "/logo.png", "/manifest.webmanifest", "/icon-192.png", "/icon-512.png", "/icons/discord.svg", "/icons/google.svg", "/icons/microsoft.svg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SITE).then((c) => c.addAll(COQUILLE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((cles) => Promise.all(cles.filter((k) => k !== SITE && k !== IMAGES).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const u = new URL(req.url);

  // Affiches et miniatures venant du PC : d'abord la copie gardée, sinon le réseau
  if (/^\/(image|cache)\//.test(u.pathname)) {
    e.respondWith(
      caches.open(IMAGES).then(async (c) => {
        const garde = await c.match(req);
        if (garde) return garde;
        try {
          const r = await fetch(req);
          if (r.ok) c.put(req, r.clone());
          return r;
        } catch {
          return new Response("", { status: 504 });
        }
      })
    );
    return;
  }

  // Le site lui-même : réseau d'abord (toujours à jour), sinon la copie (hors-ligne)
  if (u.origin !== location.origin) return;
  if (u.pathname.startsWith("/api/") || u.pathname.startsWith("/video/") || u.pathname === "/version.json") return;
  e.respondWith(
    fetch(req)
      .then((r) => {
        if (r.ok && r.type === "basic") { const copie = r.clone(); caches.open(SITE).then((c) => c.put(req, copie)); }
        return r;
      })
      .catch(async () => {
        const c = await caches.open(SITE);
        return (await c.match(req, { ignoreSearch: true })) || (req.mode === "navigate" ? c.match("/index.html") : new Response("", { status: 504 }));
      })
  );
});
