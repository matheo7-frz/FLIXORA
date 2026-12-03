// FLIXORA : le site s'ouvre même sans Wi-Fi (pour regarder les téléchargements)
const SITE = "flixora-web-v2";
const IMAGES = "flixora-images";
const COQUILLE = ["/", "/index.html", "/logo.png", "/icon-192.png", "/icon-512.png", "/manifest.webmanifest", "/compte.js", "/icons/discord.svg", "/icons/google.svg", "/icons/microsoft.svg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SITE).then((c) => c.addAll(COQUILLE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== SITE && x !== IMAGES).map((x) => caches.delete(x))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const u = new URL(req.url);
  // affiches du serveur : gardées pour le mode sans Wi-Fi
  if (u.origin !== location.origin && u.pathname.startsWith("/img/")) {
    e.respondWith(caches.open(IMAGES).then(async (c) => {
      const garde = await c.match(u.pathname);
      try {
        const r = await fetch(req);
        if (r.ok) c.put(u.pathname, r.clone());
        return r;
      } catch (err) {
        return garde || new Response("", { status: 504 });
      }
    }));
    return;
  }
  if (u.origin !== location.origin || u.pathname.startsWith("/api/")) return;
  e.respondWith(
    fetch(req).then((r) => {
      if (r.ok && r.type === "basic") { const copie = r.clone(); caches.open(SITE).then((c) => c.put(req, copie)); }
      return r;
    }).catch(async () => {
      const c = await caches.open(SITE);
      return (await c.match(req, { ignoreSearch: true })) || (req.mode === "navigate" ? c.match("/index.html") : new Response("", { status: 504 }));
    })
  );
});
