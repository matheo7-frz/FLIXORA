/* FLIXORA
   Le site (sur Vercel) va chercher l'adresse du serveur qui tourne sur le PC,
   puis lit le catalogue et les vidéos directement depuis ce PC. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const store = {
    get(k, d) { try { const v = localStorage.getItem("flixora:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) {
      try { localStorage.setItem("flixora:" + k, JSON.stringify(v)); } catch {}
      if (/^(profils|prog:|liste:)/.test(k) && window.__flixoraCompte) window.__flixoraCompte.planifier();
    },
  };

  const COULEURS = ["#e50914", "#2f80ed", "#27ae60", "#f2994a", "#9b51e0", "#eb5757", "#00b8a9", "#f2c94c"];
  let serveur = "";          // ex: https://xxxx.trycloudflare.com
  let catalogue = [];        // films + séries
  let profil = null;         // profil actif
  let filtre = "tout";

  /* ---------- Téléchargements (hors-ligne, sur le téléphone ou l'ordi) ---------- */
  const DL = {
    enCours: {},            // id -> { recu, total, annuler }
    meta() { return store.get("telechargements", {}); },
    sauverMeta(m) { store.set("telechargements", m); },
    possible() { return !!(navigator.storage && navigator.storage.getDirectory); },
    async dossier() {
      const racine = await navigator.storage.getDirectory();
      return racine.getDirectoryHandle("flixora-videos", { create: true });
    },
    estFini(id) { const m = this.meta()[id]; return !!(m && m.fini); },
    async urlLocale(id) {
      if (!this.estFini(id)) return null;
      try {
        const d = await this.dossier();
        const f = await (await d.getFileHandle(id)).getFile();
        return URL.createObjectURL(f);
      } catch { return null; }
    },
    async telecharger(el, ep) {
      if (!this.possible()) return toast("Ce navigateur ne peut pas télécharger. Utilise Chrome, Opera ou l'appli.");
      if (this.enCours[ep.id] || this.estFini(ep.id)) return;
      try { navigator.storage.persist && navigator.storage.persist(); } catch {}
      const ctrl = new AbortController();
      const etat = this.enCours[ep.id] = { recu: 0, total: 0, annuler: () => ctrl.abort() };
      majBoutonsDL();
      const m = this.meta();
      m[ep.id] = { id: ep.id, elId: el.id, titre: el.titre, sousTitre: el.type === "serie" ? `${ep.saison} · ${ep.titre}` : "",
                   fini: false, date: Date.now(), el: JSON.parse(JSON.stringify(el)), affiche: ep.miniature || el.affiche };
      this.sauverMeta(m);
      // garder l'image pour le mode hors-ligne
      try { const c = await caches.open("flixora-images"); [el.affiche, ep.miniature].filter(Boolean).forEach(a => c.add(url(a)).catch(() => {})); } catch {}
      let ecrivain;
      try {
        const r = await fetch(url(ep.video), { signal: ctrl.signal });
        if (!r.ok || !r.body) throw new Error("HTTP " + r.status);
        etat.total = +r.headers.get("Content-Length") || 0;
        const d = await this.dossier();
        ecrivain = await (await d.getFileHandle(ep.id, { create: true })).createWritable();
        const lecteurFlux = r.body.getReader();
        let derniereMaj = 0;
        for (;;) {
          const { done, value } = await lecteurFlux.read();
          if (done) break;
          await ecrivain.write(value);
          etat.recu += value.length;
          if (Date.now() - derniereMaj > 400) { derniereMaj = Date.now(); majBoutonsDL(); }
        }
        await ecrivain.close();
        const m2 = this.meta(); if (m2[ep.id]) { m2[ep.id].fini = true; m2[ep.id].taille = etat.recu; this.sauverMeta(m2); }
        toast(`Téléchargé : ${el.titre}${el.type === "serie" ? " · " + ep.titre : ""}`);
      } catch (e) {
        try { ecrivain && await ecrivain.abort(); } catch {}
        await this.supprimer(ep.id, true);
        if (e.name !== "AbortError") toast("Téléchargement raté (le PC est peut-être éteint ou le téléphone est plein)");
      } finally {
        delete this.enCours[ep.id];
        majBoutonsDL();
      }
    },
    async supprimer(id, silencieux) {
      if (this.enCours[id]) this.enCours[id].annuler();
      const m = this.meta(); delete m[id]; this.sauverMeta(m);
      try { const d = await this.dossier(); await d.removeEntry(id); } catch {}
      if (!silencieux) { toast("Téléchargement supprimé"); majBoutonsDL(); }
    },
    // catalogue fait uniquement de ce qui est téléchargé (pour le mode hors-ligne)
    catalogueHorsLigne() {
      const fini = Object.values(this.meta()).filter(x => x.fini);
      const parEl = {};
      fini.forEach(x => {
        const el = parEl[x.elId] || (parEl[x.elId] = JSON.parse(JSON.stringify(x.el)));
        if (el.type === "serie") {
          el.saisons = (x.el.saisons || []).map(sa => ({ ...sa, episodes: sa.episodes.filter(e => fini.some(f => f.id === e.id)) }))
            .filter(sa => sa.episodes.length);
        }
      });
      return Object.values(parEl);
    },
  };
  const taille = (o) => o > 1e9 ? (o / 1e9).toFixed(1) + " Go" : Math.round(o / 1e6) + " Mo";
  function etatDL(id) {
    const e = DL.enCours[id];
    if (e) return { classe: "encours", texte: e.total ? Math.floor((e.recu / e.total) * 100) + "%" : "…" };
    if (DL.estFini(id)) return { classe: "fait", texte: "✓" };
    return { classe: "", texte: "⬇" };
  }
  function majBoutonsDL() {
    $$("[data-dl]").forEach(b => {
      const e = etatDL(b.dataset.dl);
      if (b.classList.contains("btn-dl")) { b.className = "btn-dl " + e.classe; b.textContent = e.texte; }
      else b.textContent = e.classe === "fait" ? "✓ Téléchargé" : e.classe === "encours" ? "⬇ " + e.texte : "⬇ Télécharger";
    });
    if (filtre === "telechargements" && $("#ecran-accueil").classList.contains("actif")) afficherTelechargements();
  }
  function clicDL(el, ep) {
    if (DL.enCours[ep.id]) { if (confirm("Arrêter ce téléchargement ?")) DL.supprimer(ep.id); }
    else if (DL.estFini(ep.id)) { if (confirm("Supprimer ce téléchargement du téléphone ?")) DL.supprimer(ep.id); }
    else DL.telecharger(el, ep);
  }

  async function afficherTelechargements() {
    const zone = $("#rangees");
    const items = Object.values(DL.meta()).sort((a, b) => b.date - a.date);
    let espace = "";
    try { const est = await navigator.storage.estimate(); espace = `${taille(est.usage || 0)} utilisés · ${taille(Math.max(0, (est.quota || 0) - (est.usage || 0)))} libres`; } catch {}
    zone.innerHTML = `<div class="liste-dl"><h2>Téléchargements</h2><p class="espace"></p><div></div></div>`;
    $(".espace", zone).textContent = DL.possible() ? espace : "Ce navigateur ne permet pas les téléchargements.";
    const liste = $(".liste-dl > div", zone);
    if (!items.length) { liste.innerHTML = `<p class="espace">Rien pour l'instant. Appuie sur ⬇ sur un film ou un épisode pour le regarder sans internet.</p>`; return; }
    items.forEach(x => {
      const e = DL.enCours[x.id];
      const l = document.createElement("div"); l.className = "ligne-dl";
      l.innerHTML = `<div class="mini"></div><div class="txt"><strong></strong><span></span>${e ? `<div class="barre-dl"><i style="width:${e.total ? (e.recu / e.total) * 100 : 3}%"></i></div>` : ""}</div><button class="btn-dl" data-dl="${x.id}"></button>`;
      const mini = $(".mini", l);
      if (x.affiche) mini.style.backgroundImage = `url("${url(x.affiche)}")`; else fondAffiche(mini, x.el);
      $("strong", l).textContent = x.titre;
      $(".txt span", l).textContent = x.sousTitre || (e ? `${taille(e.recu)} / ${e.total ? taille(e.total) : "?"}` : x.taille ? taille(x.taille) : "");
      if (e && x.sousTitre) $(".txt span", l).textContent += ` — ${taille(e.recu)}`;
      $(".btn-dl", l).onclick = (ev) => { ev.stopPropagation(); clicDL(x.el, { id: x.id }); };
      if (x.fini) $(".txt", l).onclick = $(".mini", l).onclick = () => {
        const el = catalogue.find(c => c.id === x.elId) || x.el;
        const ep = el.type === "serie" ? episodes(el).find(p => p.id === x.id) : el;
        if (ep) lire(el, ep, prog()[x.id]);
      };
      liste.appendChild(l);
    });
    majBoutonsDL.enCoursAffichage = true;
    $$("[data-dl]", zone).forEach(b => { const s = etatDL(b.dataset.dl); b.className = "btn-dl " + s.classe; b.textContent = s.texte; });
  }

  /* ---------- Mises à jour (site + appli) ---------- */
  const MAJ = {
    version: null,
    async lire() {
      try { const r = await fetch("/version.json?t=" + Date.now(), { cache: "no-store" }); return r.ok ? await r.json() : null; } catch { return null; }
    },
    bandeau(texte, bouton, action) {
      $("#bandeau-texte").textContent = texte; $("#bandeau-bouton").textContent = bouton;
      $("#bandeau-bouton").onclick = action;
      $("#bandeau-fermer").onclick = () => $("#bandeau-maj").classList.add("cachee");
      $("#bandeau-maj").classList.remove("cachee");
    },
    async verifier() {
      const v = await this.lire(); if (!v) return;
      // 1) le site a changé sur Vercel → on recharge
      if (this.version && v.site !== this.version.site) {
        return this.bandeau("Nouvelle version de Flixora disponible", "Mettre à jour", () => location.reload());
      }
      this.version = this.version || v;
      // 2) l'APK est plus vieille que la dernière version → on propose la nouvelle
      const cap = window.Capacitor;
      if (cap && cap.isNativePlatform && cap.isNativePlatform() && cap.Plugins && cap.Plugins.App) {
        try {
          const info = await cap.Plugins.App.getInfo();
          const n = (x) => String(x || "0").split(".").map(Number);
          const [a, b] = [n(info.version), n(v.apk)];
          const plusVieille = [0, 1, 2].some((i) => { for (let j = 0; j < i; j++) if ((a[j] || 0) !== (b[j] || 0)) return false; return (a[i] || 0) < (b[i] || 0); });
          if (plusVieille && v.apk_url) this.bandeau(`Nouvelle appli Flixora ${v.apk}`, "Télécharger", () => { location.href = v.apk_url; });
        } catch {}
      }
    },
  };

  /* ---------- Comptes (Discord, Gmail, Hotmail, e-mail) via Supabase ---------- */
  const Compte = {
    sb: null, user: null, minuterie: null, modeCreation: false,
    init() {
      const c = window.FLIXORA_CONFIG || {};
      if (!c.supabaseUrl || !c.supabaseKey || !window.supabase) return;
      this.sb = window.supabase.createClient(c.supabaseUrl, c.supabaseKey, {
        auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: "pkce" },
      });
      window.__flixoraCompte = this;
    },
    actif() { return !!this.sb; },
    async session() {
      if (!this.sb) return null;
      try { const { data } = await this.sb.auth.getSession(); this.user = data.session ? data.session.user : null; }
      catch { this.user = null; }
      return this.user;
    },
    nom() {
      const u = this.user; if (!u) return "";
      const m = u.user_metadata || {};
      return m.full_name || m.name || m.user_name || u.email || "";
    },
    collecter() {
      const d = { profils: store.get("profils", []), prog: {}, liste: {} };
      d.profils.forEach(p => { d.prog[p.id] = store.get("prog:" + p.id, {}); d.liste[p.id] = store.get("liste:" + p.id, []); });
      return d;
    },
    viderLocal() {
      Object.keys(localStorage).filter(k => /^flixora:(profils|prog:|liste:|dernier-profil)/.test(k)).forEach(k => localStorage.removeItem(k));
    },
    appliquer(d) {
      this.viderLocal();
      const brut = (k, v) => { try { localStorage.setItem("flixora:" + k, JSON.stringify(v)); } catch {} };
      brut("profils", d.profils || []);
      Object.entries(d.prog || {}).forEach(([id, v]) => brut("prog:" + id, v));
      Object.entries(d.liste || {}).forEach(([id, v]) => brut("liste:" + id, v));
    },
    async charger() {
      if (!this.user) return;
      const memeCompte = store.get("compte", null) === this.user.id;
      try {
        const { data, error } = await this.sb.from("flixora_comptes").select("donnees, maj").eq("user_id", this.user.id).maybeSingle();
        if (error) throw error;
        const majLocale = store.get("compte-maj", 0);
        if (data && (!memeCompte || new Date(data.maj).getTime() >= majLocale)) this.appliquer(data.donnees || {});
        else if (!data && !memeCompte) this.viderLocal();
        localStorage.setItem("flixora:compte", JSON.stringify(this.user.id));
        if (!data || (memeCompte && majLocale > new Date(data.maj).getTime())) await this.envoyer();
      } catch {
        if (!memeCompte) this.viderLocal();
        localStorage.setItem("flixora:compte", JSON.stringify(this.user.id));
      }
    },
    planifier() {
      if (!this.user) return;
      try { localStorage.setItem("flixora:compte-maj", JSON.stringify(Date.now())); } catch {}
      clearTimeout(this.minuterie);
      this.minuterie = setTimeout(() => this.envoyer(), 3000);
    },
    async envoyer() {
      if (!this.user) return;
      try {
        await this.sb.from("flixora_comptes").upsert({ user_id: this.user.id, donnees: this.collecter(), maj: new Date().toISOString() });
      } catch {}
    },
    async deconnecter() {
      await this.envoyer();
      try { await this.sb.auth.signOut(); } catch {}
      this.user = null; profil = null; this.viderLocal(); localStorage.removeItem("flixora:compte");
      this.ecran();
    },
    message(t) { $("#cx-message").textContent = t || ""; },
    traduire(e) {
      const m = String((e && e.message) || e);
      if (/Invalid login/i.test(m)) return "E-mail ou mot de passe incorrect.";
      if (/already registered/i.test(m)) return "Ce compte existe déjà : connecte-toi.";
      if (/Email not confirmed/i.test(m)) return "Confirme d'abord ton e-mail (regarde ta boîte mail).";
      if (/provider is not enabled|Unsupported provider/i.test(m)) return "Cette connexion n'est pas encore disponible.";
      if (/Password should be/i.test(m)) return "Le mot de passe doit faire au moins 6 caractères.";
      return "Erreur : " + m;
    },
    ecran() {
      this.modeCreation = false; this.majTextes(); this.message("");
      montrer("ecran-connexion");
    },
    majTextes() {
      $("#cx-titre").textContent = this.modeCreation ? "Créer un compte" : "Se connecter";
      $("#cx-envoyer").textContent = this.modeCreation ? "Créer mon compte" : "Se connecter";
      $("#cx-question").textContent = this.modeCreation ? "Déjà un compte ?" : "Nouveau sur Flixora ?";
      $("#cx-basculer").textContent = this.modeCreation ? "Se connecter" : "Créer un compte";
      $("#cx-mdp").autocomplete = this.modeCreation ? "new-password" : "current-password";
    },
    brancher() {
      $$("[data-fournisseur]").forEach(b => b.onclick = async () => {
        this.message("Ouverture…");
        const fournisseur = b.dataset.fournisseur;
        const { error } = await this.sb.auth.signInWithOAuth({
          provider: fournisseur,
          options: { redirectTo: location.origin + "/", scopes: fournisseur === "azure" ? "email openid profile" : undefined },
        });
        if (error) this.message(this.traduire(error));
      });
      $("#cx-basculer").onclick = () => { this.modeCreation = !this.modeCreation; this.majTextes(); this.message(""); };
      $("#cx-form").onsubmit = async (e) => {
        e.preventDefault();
        const email = $("#cx-email").value.trim(), password = $("#cx-mdp").value;
        this.message(this.modeCreation ? "Création du compte…" : "Connexion…");
        const r = this.modeCreation
          ? await this.sb.auth.signUp({ email, password, options: { emailRedirectTo: location.origin + "/" } })
          : await this.sb.auth.signInWithPassword({ email, password });
        if (r.error) return this.message(this.traduire(r.error));
        if (!r.data.session) return this.message("C'est presque fini : clique sur le lien reçu par e-mail pour confirmer ton compte.");
        this.user = r.data.session.user;
        this.message("");
        await this.charger();
        connecter();
      };
      $("#btn-deconnexion").onclick = () => this.deconnecter();
    },
  };
  Compte.init();

  /* ---------- Écrans ---------- */
  function montrer(id) {
    $$(".ecran").forEach(e => e.classList.toggle("actif", e.id === id));
    window.scrollTo(0, 0);
  }
  function toast(msg) {
    const t = $("#toast"); t.textContent = msg; t.classList.add("visible");
    clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("visible"), 2200);
  }
  const url = (chemin) => chemin ? (/^https?:/.test(chemin) ? chemin : serveur + chemin) : "";

  /* ---------- Trouver le serveur du PC ---------- */
  async function essayer(base) {
    if (!base) return null;
    base = base.replace(/\/+$/, "");
    try {
      const ctrl = new AbortController(); const to = setTimeout(() => ctrl.abort(), 8000);
      const r = await fetch(base + "/api/catalogue", { signal: ctrl.signal, cache: "no-store" });
      clearTimeout(to);
      if (!r.ok) return null;
      const data = await r.json();
      if (!Array.isArray(data.elements)) return null;
      return { base, data };
    } catch { return null; }
  }

  async function connecter() {
    montrer("ecran-chargement");
    if (Compte.actif()) {
      const u = await Compte.session();
      if (!u) {
        // sans internet, on laisse quand même regarder les téléchargements
        if (!navigator.onLine && DL.catalogueHorsLigne().length) { /* continue */ }
        else return Compte.ecran();
      } else if (store.get("compte", null) !== u.id || !connecter.dejaCharge) {
        connecter.dejaCharge = true;
        await Compte.charger();
      }
    }
    $("#chargement-texte").textContent = "Connexion au serveur…";
    const params = new URLSearchParams(location.search);
    const candidats = [];
    if (params.get("serveur")) candidats.push(params.get("serveur"));
    candidats.push(location.origin);                       // site ouvert directement depuis le PC
    try {
      const r = await fetch("/api/serveur", { cache: "no-store" });
      if (r.ok) { const j = await r.json(); if (j.url) candidats.push(j.url); }
    } catch {}
    candidats.push(store.get("serveur", ""));

    for (const c of [...new Set(candidats.filter(Boolean))]) {
      const ok = await essayer(c);
      if (ok) {
        serveur = ok.base === location.origin ? "" : ok.base;
        if (serveur) store.set("serveur", serveur);
        catalogue = ok.data.elements;
        $("#bandeau-hors-ligne").classList.add("cachee");
        if (params.has("serveur")) history.replaceState(null, "", location.pathname);
        return demarrer();
      }
    }
    // Serveur éteint : on entre quand même, avec ce qui est téléchargé sur l'appareil
    catalogue = DL.catalogueHorsLigne();
    $("#bandeau-hors-ligne").classList.remove("cachee");
    return demarrer(true);
  }

  // Rafraîchir le catalogue toutes les 60 s : ce que tu ajoutes sur le PC apparaît tout seul
  async function rafraichir() {
    if (!$("#bandeau-hors-ligne").classList.contains("cachee")) {
      const ok = await essayer(serveur || location.origin);
      if (ok) { catalogue = ok.data.elements; $("#bandeau-hors-ligne").classList.add("cachee"); toast("De retour en ligne"); afficherAccueil(); }
      return;
    }
    const ok = await essayer(serveur || location.origin);
    if (ok && JSON.stringify(ok.data.elements) !== JSON.stringify(catalogue)) {
      const avant = catalogue.length;
      catalogue = ok.data.elements;
      if ($("#ecran-accueil").classList.contains("actif")) afficherAccueil();
      if (catalogue.length > avant) toast("Nouveau sur Flixora !");
    }
  }

  /* ---------- Profils ---------- */
  const profils = () => store.get("profils", []);
  const initiales = (n) => (n || "?").trim().charAt(0).toUpperCase();

  function afficherProfils(gestion = false) {
    const liste = $("#liste-profils");
    liste.classList.toggle("gestion", gestion);
    liste.innerHTML = "";
    profils().forEach(p => {
      const b = document.createElement("button");
      b.className = "profil";
      b.innerHTML = `<div class="avatar" style="background:${p.couleur}">${initiales(p.nom)}</div><span></span>`;
      b.querySelector("span").textContent = p.nom;
      b.onclick = () => gestion ? editerProfil(p) : choisirProfil(p);
      liste.appendChild(b);
    });
    if (profils().length < 6) {
      const b = document.createElement("button");
      b.className = "profil";
      b.innerHTML = `<div class="avatar ajouter">+</div><span>Ajouter</span>`;
      b.onclick = () => editerProfil(null);
      liste.appendChild(b);
    }
    $("#compte-info").classList.toggle("cachee", !Compte.user);
    if (Compte.user) $("#compte-info span").textContent = Compte.nom();
    $("#btn-gerer").textContent = gestion ? "Terminé" : "Gérer les profils";
    $("#btn-gerer").onclick = () => afficherProfils(!gestion);
    montrer("ecran-profils");
  }

  function editerProfil(p) {
    const boite = $("#edition-profil");
    let couleur = p ? p.couleur : COULEURS[profils().length % COULEURS.length];
    $("#edition-titre").textContent = p ? "Modifier le profil" : "Nouveau profil";
    $("#edition-nom").value = p ? p.nom : "";
    $("#edition-supprimer").classList.toggle("cachee", !p);
    const zone = $("#edition-couleurs"); zone.innerHTML = "";
    COULEURS.forEach(c => {
      const b = document.createElement("button");
      b.style.background = c; b.classList.toggle("choisie", c === couleur);
      b.onclick = () => { couleur = c; $$("button", zone).forEach(x => x.classList.toggle("choisie", x === b)); };
      zone.appendChild(b);
    });
    boite.classList.remove("cachee");
    setTimeout(() => $("#edition-nom").focus(), 50);
    const fermer = () => boite.classList.add("cachee");
    $("#edition-annuler").onclick = fermer;
    $("#edition-ok").onclick = () => {
      const nom = $("#edition-nom").value.trim();
      if (!nom) return toast("Écris un prénom");
      const liste = profils();
      if (p) Object.assign(liste.find(x => x.id === p.id), { nom, couleur });
      else liste.push({ id: Date.now().toString(36), nom, couleur });
      store.set("profils", liste); fermer(); afficherProfils($("#liste-profils").classList.contains("gestion"));
    };
    $("#edition-supprimer").onclick = () => {
      if (!confirm(`Supprimer le profil ${p.nom} ?`)) return;
      store.set("profils", profils().filter(x => x.id !== p.id));
      localStorage.removeItem("flixora:prog:" + p.id); localStorage.removeItem("flixora:liste:" + p.id);
      fermer(); afficherProfils(true);
    };
  }

  function choisirProfil(p) {
    profil = p; store.set("dernier-profil", p.id);
    const av = $("#avatar-actuel");
    av.style.background = p.couleur; av.textContent = initiales(p.nom);
    afficherAccueil(); montrer("ecran-accueil");
  }

  /* ---------- Progression & Ma liste (séparées par profil) ---------- */
  const prog = () => store.get("prog:" + profil.id, {});
  function sauverProg(id, t, d, parent) {
    const p = prog(); p[id] = { t, d, ts: Date.now(), parent }; store.set("prog:" + profil.id, p);
  }
  const maListe = () => store.get("liste:" + profil.id, []);
  function basculerListe(id) {
    let l = maListe();
    l = l.includes(id) ? l.filter(x => x !== id) : [id, ...l];
    store.set("liste:" + profil.id, l);
    toast(l.includes(id) ? "Ajouté à Ma liste" : "Retiré de Ma liste");
    return l.includes(id);
  }
  const pourcent = (p) => p && p.d ? Math.min(100, (p.t / p.d) * 100) : 0;
  const episodes = (s) => s.saisons.flatMap(sa => sa.episodes.map(e => ({ ...e, saison: sa.nom })));

  // Où reprendre une série : l'épisode le plus récemment regardé (ou le suivant s'il est fini)
  function aReprendre(el) {
    if (el.type === "film") return { video: el, depart: prog()[el.id] };
    const eps = episodes(el), p = prog();
    let dernier = null;
    eps.forEach((e, i) => { if (p[e.id] && (!dernier || p[e.id].ts > dernier.ts)) dernier = { i, ts: p[e.id].ts }; });
    if (!dernier) return { video: eps[0], depart: null };
    const e = eps[dernier.i];
    if (pourcent(p[e.id]) > 92 && eps[dernier.i + 1]) return { video: eps[dernier.i + 1], depart: null };
    return { video: e, depart: p[e.id] };
  }

  /* ---------- Accueil ---------- */
  function fondAffiche(node, el) {
    if (el.affiche) node.style.backgroundImage = `url("${url(el.affiche)}")`;
    else {
      let h = 0; for (const ch of el.titre) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
      node.classList.add("affiche-auto");
      node.style.setProperty("--c1", `hsl(${h % 360} 70% 32%)`);
      node.style.setProperty("--c2", `hsl(${(h >> 8) % 360} 60% 10%)`);
      node.dataset.lettres = el.titre.slice(0, 2).toUpperCase();
    }
  }

  function carte(el, { progression } = {}) {
    const b = document.createElement("button");
    b.className = "carte";
    fondAffiche(b, el);
    b.innerHTML = `${el.type === "serie" ? '<span class="etiquette">SÉRIE</span>' : ""}<div class="nom"></div>` +
      (progression ? `<div class="progression"><i style="width:${progression}%"></i></div>` : "");
    b.querySelector(".nom").textContent = el.titre;
    b.onclick = () => ouvrirFiche(el);
    return b;
  }

  function rangee(titre, elements, opts) {
    if (!elements.length) return null;
    const r = document.createElement("section"); r.className = "rangee";
    r.innerHTML = `<h3></h3><div class="defile"></div>`;
    r.querySelector("h3").textContent = titre;
    const d = r.querySelector(".defile");
    elements.forEach(e => d.appendChild(carte(e, opts && opts(e))));
    return r;
  }

  function afficherHero(el) {
    const h = $("#hero");
    if (!el) { h.innerHTML = ""; h.style.backgroundImage = ""; return; }
    h.style.backgroundImage = el.affiche ? `url("${url(el.affiche)}")` : "";
    if (!el.affiche) { h.style.background = "radial-gradient(circle at 70% 30%,#5a0a10,#0b0b0b 70%)"; }
    h.innerHTML = `<div class="hero-contenu">
      <div class="hero-type"><b>F</b>${el.type === "serie" ? "SÉRIE" : "FILM"}</div>
      <h1></h1><p></p>
      <div class="ligne-boutons">
        <button class="btn btn-blanc" data-a="lire">▶ Lecture</button>
        <button class="btn btn-gris" data-a="infos">ⓘ Plus d'infos</button>
      </div></div>`;
    $("h1", h).textContent = el.titre;
    $("p", h).textContent = el.description || (el.type === "serie" ? `${episodes(el).length} épisodes` : "Film");
    $('[data-a="lire"]', h).onclick = () => { const r = aReprendre(el); lire(el, r.video, r.depart); };
    $('[data-a="infos"]', h).onclick = () => ouvrirFiche(el);
  }

  function afficherAccueil() {
    const zone = $("#rangees"); zone.innerHTML = "";
    const recherche = $("#recherche").value.trim().toLowerCase();
    $("#hero").classList.toggle("cachee", !!recherche || filtre !== "tout");
    if (filtre === "telechargements" && !recherche) return afficherTelechargements();

    if (!catalogue.length) {
      afficherHero(null);
      zone.innerHTML = !$("#bandeau-hors-ligne").classList.contains("cachee")
        ? `<div class="vide">Le serveur est éteint pour l'instant.<br>Les vidéos téléchargées se regardent dans « Téléchargements », même sans serveur.</div>`
        : `<div class="vide">Aucune vidéo pour l'instant.<br>Elles arrivent ici dès qu'elles sont ajoutées sur le serveur.</div>`;
      return;
    }

    if (recherche || filtre !== "tout") {
      let liste = catalogue;
      if (filtre === "serie" || filtre === "film") liste = liste.filter(e => e.type === filtre);
      if (filtre === "ma-liste") liste = maListe().map(id => catalogue.find(e => e.id === id)).filter(Boolean);
      if (recherche) liste = liste.filter(e => e.titre.toLowerCase().includes(recherche) ||
        (e.type === "serie" && episodes(e).some(x => x.titre.toLowerCase().includes(recherche))));
      if (!liste.length) { zone.innerHTML = `<div class="vide">Rien trouvé.</div>`; return; }
      const g = document.createElement("div"); g.className = "grille";
      liste.forEach(e => g.appendChild(carte(e)));
      zone.appendChild(g); return;
    }

    const recents = [...catalogue].sort((a, b) => b.ajoute - a.ajoute);
    afficherHero(recents[0]);

    const p = prog();
    const enCours = catalogue
      .map(el => {
        const ids = el.type === "film" ? [el.id] : episodes(el).map(e => e.id);
        const derniers = ids.map(id => p[id]).filter(Boolean).sort((a, b) => b.ts - a.ts);
        return derniers.length ? { el, ts: derniers[0].ts } : null;
      })
      .filter(Boolean)
      .filter(({ el }) => { const r = aReprendre(el); return !(el.type === "film" && pourcent(r.depart) > 95); })
      .sort((a, b) => b.ts - a.ts).map(x => x.el);

    const ajout = (n) => n && zone.appendChild(n);
    ajout(rangee(`Reprendre avec ${profil.nom}`, enCours, el => ({ progression: pourcent(aReprendre(el).depart) || 2 })));
    ajout(rangee("Nouveautés", recents.slice(0, 15)));
    ajout(rangee("Ma liste", maListe().map(id => catalogue.find(e => e.id === id)).filter(Boolean)));
    ajout(rangee("Séries", catalogue.filter(e => e.type === "serie")));
    ajout(rangee("Films et vidéos", catalogue.filter(e => e.type === "film")));
  }

  /* ---------- Fiche ---------- */
  function ouvrirFiche(el) {
    const f = $("#fiche");
    const v = $("#fiche-visuel");
    v.className = "fiche-visuel"; v.style.cssText = ""; fondAffiche(v, el);
    $("#fiche-titre").textContent = el.titre;
    const eps = el.type === "serie" ? episodes(el) : [];
    $("#fiche-meta").textContent = el.type === "serie"
      ? `Série · ${el.saisons.length > 1 ? el.saisons.length + " saisons" : eps.length + " épisodes"}`
      : "Film · Flixora Original";
    $("#fiche-description").textContent = el.description || "";
    const r = aReprendre(el);
    $("#fiche-lecture").textContent = r.depart && pourcent(r.depart) > 1 ? "▶ Reprendre" : "▶ Lecture";
    $("#fiche-lecture").onclick = () => { fermerFiche(); lire(el, r.video, r.depart); };
    const btnDL = $("#fiche-telecharger");
    btnDL.classList.toggle("cachee", el.type !== "film");
    btnDL.dataset.dl = el.id;
    btnDL.onclick = () => clicDL(el, el);
    const btnListe = $("#fiche-liste");
    btnListe.textContent = maListe().includes(el.id) ? "✓" : "＋";
    btnListe.onclick = () => { btnListe.textContent = basculerListe(el.id) ? "✓" : "＋"; };

    const zone = $("#fiche-episodes"); zone.innerHTML = "";
    if (el.type === "serie") {
      const entete = document.createElement("div"); entete.className = "saisons";
      entete.innerHTML = `<h3>Épisodes</h3>`;
      let saisonActive = el.saisons.findIndex(s => s.episodes.some(e => e.id === r.video.id));
      if (saisonActive < 0) saisonActive = 0;
      if (el.saisons.length > 1) {
        const sel = document.createElement("select");
        el.saisons.forEach((s, i) => sel.add(new Option(s.nom, i)));
        sel.value = saisonActive;
        sel.onchange = () => listeEpisodes(+sel.value);
        entete.appendChild(sel);
      }
      zone.appendChild(entete);
      const liste = document.createElement("div"); zone.appendChild(liste);
      const listeEpisodes = (i) => {
        liste.innerHTML = "";
        const p = prog();
        el.saisons[i].episodes.forEach((e, n) => {
          const b = document.createElement("div"); b.className = "episode"; b.tabIndex = 0; b.setAttribute("role", "button");
          b.innerHTML = `<span class="num">${n + 1}</span><div class="mini"><div class="progression"><i style="width:${pourcent(p[e.id])}%"></i></div></div><div class="txt"><strong></strong><span></span></div><button class="btn-dl" data-dl="${e.id}" aria-label="Télécharger"></button>`;
          $(".btn-dl", b).onclick = (ev) => { ev.stopPropagation(); clicDL(el, { ...e, saison: el.saisons[i].nom }); };
          const mini = $(".mini", b);
          if (e.miniature) mini.style.backgroundImage = `url("${url(e.miniature)}")`; else fondAffiche(mini, el);
          $("strong", b).textContent = e.titre;
          $(".txt span", b).textContent = p[e.id] ? (pourcent(p[e.id]) > 92 ? "Vu" : `Arrêté à ${duree(p[e.id].t)}`) : el.saisons[i].nom;
          b.onclick = () => { fermerFiche(); lire(el, { ...e, saison: el.saisons[i].nom }, p[e.id]); };
          b.onkeydown = (ev) => { if (ev.key === "Enter") b.onclick(); };
          liste.appendChild(b);
        });
        majBoutonsDL();
      };
      listeEpisodes(saisonActive);
    }
    majBoutonsDL();
    f.classList.remove("cachee");
    document.body.style.overflow = "hidden";
  }
  function fermerFiche() { $("#fiche").classList.add("cachee"); document.body.style.overflow = ""; }

  /* ---------- Lecteur ---------- */
  const video = $("#video");
  const lecteur = $("#lecteur");
  let enLecture = null;  // { el, ep }
  let minuterieControles, minuterieSuivant, dernierSave = 0;

  function duree(s) {
    s = Math.max(0, Math.floor(s || 0));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = String(s % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
  }
  function suivantDe(el, ep) {
    if (el.type !== "serie") return null;
    const eps = episodes(el); const i = eps.findIndex(e => e.id === ep.id);
    return eps[i + 1] || null;
  }

  let urlObjet = null;
  async function lire(el, ep, depart) {
    enLecture = { el, ep };
    $("#lecteur-titre").textContent = el.titre;
    $("#lecteur-sous-titre").textContent = el.type === "serie" ? `${ep.saison} · ${ep.titre}` : "";
    $("#btn-episode-suivant").classList.toggle("cachee", !suivantDe(el, ep));
    $("#carte-suivant").classList.add("cachee"); clearInterval(minuterieSuivant);
    lecteur.classList.remove("cachee");
    document.body.style.overflow = "hidden";
    if (urlObjet) { URL.revokeObjectURL(urlObjet); urlObjet = null; }
    urlObjet = await DL.urlLocale(ep.id);
    if (enLecture.ep !== ep) return;
    video.src = urlObjet || url(ep.video);
    const debut = depart && pourcent(depart) < 95 ? Math.max(0, depart.t - 3) : 0;
    video.addEventListener("loadedmetadata", () => { if (debut) video.currentTime = debut; }, { once: true });
    video.play().catch(() => {});
    montrerControles();
    try { screen.orientation && screen.orientation.lock && screen.orientation.lock("landscape").catch(() => {}); } catch {}
  }

  function sauver(force) {
    if (!enLecture || !video.duration || !isFinite(video.duration)) return;
    if (!force && Date.now() - dernierSave < 4000) return;
    dernierSave = Date.now();
    sauverProg(enLecture.ep.id, video.currentTime, video.duration, enLecture.el.id);
  }

  function fermerLecteur() {
    sauver(true);
    video.pause(); video.removeAttribute("src"); video.load();
    lecteur.classList.add("cachee"); document.body.style.overflow = "";
    clearInterval(minuterieSuivant);
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    try { screen.orientation && screen.orientation.unlock && screen.orientation.unlock(); } catch {}
    enLecture = null;
    afficherAccueil();
  }

  function montrerControles() {
    lecteur.classList.add("controles");
    clearTimeout(minuterieControles);
    minuterieControles = setTimeout(() => { if (!video.paused) lecteur.classList.remove("controles"); }, 3200);
  }

  function lancerSuivant() {
    const s = suivantDe(enLecture.el, enLecture.ep);
    if (s) lire(enLecture.el, s, prog()[s.id]);
  }

  function proposerSuivant() {
    const s = suivantDe(enLecture.el, enLecture.ep);
    if (!s || !$("#carte-suivant").classList.contains("cachee")) return;
    $("#titre-suivant").textContent = `${s.saison} · ${s.titre}`;
    $("#carte-suivant").classList.remove("cachee");
    let n = 10; $("#compte-suivant").textContent = n;
    clearInterval(minuterieSuivant);
    minuterieSuivant = setInterval(() => {
      n--; $("#compte-suivant").textContent = n;
      if (n <= 0) { clearInterval(minuterieSuivant); lancerSuivant(); }
    }, 1000);
  }

  video.addEventListener("timeupdate", () => {
    const d = video.duration || 0, t = video.currentTime;
    $("#temps").textContent = `${duree(t)} / ${duree(d)}`;
    const pc = d ? (t / d) * 100 : 0;
    $("#barre-lue").style.width = pc + "%"; $("#barre-curseur").style.left = pc + "%";
    if (video.buffered.length && d) $("#barre-charge").style.width = (video.buffered.end(video.buffered.length - 1) / d) * 100 + "%";
    sauver();
    if (enLecture && d && d - t < 25 && d > 120) proposerSuivant();
  });
  video.addEventListener("play", () => { $("#btn-play").textContent = "❚❚"; montrerControles(); });
  video.addEventListener("pause", () => { $("#btn-play").textContent = "▶"; lecteur.classList.add("controles"); sauver(true); });
  video.addEventListener("waiting", () => $("#lecteur-attente").classList.remove("cachee"));
  ["playing", "canplay", "seeked"].forEach(ev => video.addEventListener(ev, () => $("#lecteur-attente").classList.add("cachee")));
  video.addEventListener("ended", () => { sauver(true); if (suivantDe(enLecture.el, enLecture.ep)) lancerSuivant(); else fermerLecteur(); });
  video.addEventListener("error", () => {
    $("#lecteur-attente").classList.add("cachee");
    if (video.getAttribute("src")) toast("Cette vidéo ne passe pas (format non lu par le navigateur). Mets-la en .mp4.");
  });

  $("#btn-play").onclick = (e) => { e.stopPropagation(); video.paused ? video.play() : video.pause(); };
  $("#btn-recul").onclick = (e) => { e.stopPropagation(); video.currentTime -= 10; montrerControles(); };
  $("#btn-avance").onclick = (e) => { e.stopPropagation(); video.currentTime += 10; montrerControles(); };
  $("#btn-son").onclick = () => { video.muted = !video.muted; $("#btn-son").textContent = video.muted ? "🔇" : "🔊"; };
  $("#btn-plein-ecran").onclick = () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else (lecteur.requestFullscreen ? lecteur.requestFullscreen() : video.webkitEnterFullscreen && video.webkitEnterFullscreen());
  };
  $("#btn-episode-suivant").onclick = lancerSuivant;
  $("#suivant-maintenant").onclick = () => { clearInterval(minuterieSuivant); lancerSuivant(); };
  $("#suivant-annuler").onclick = () => { clearInterval(minuterieSuivant); $("#carte-suivant").classList.add("cachee"); };
  $("#lecteur-retour").onclick = fermerLecteur;
  lecteur.addEventListener("mousemove", montrerControles);
  video.addEventListener("click", () => {
    if (lecteur.classList.contains("controles") && matchMedia("(hover:hover)").matches) { video.paused ? video.play() : video.pause(); }
    montrerControles();
  });

  // Barre de progression (souris + doigt)
  const barre = $("#barre");
  function viser(e) {
    const r = barre.getBoundingClientRect();
    const x = Math.min(Math.max(0, e.clientX - r.left), r.width);
    if (video.duration) video.currentTime = (x / r.width) * video.duration;
  }
  barre.addEventListener("pointerdown", (e) => {
    barre.setPointerCapture(e.pointerId); viser(e);
    const bouger = (ev) => { viser(ev); montrerControles(); };
    barre.addEventListener("pointermove", bouger);
    barre.addEventListener("pointerup", () => barre.removeEventListener("pointermove", bouger), { once: true });
  });

  document.addEventListener("keydown", (e) => {
    if (lecteur.classList.contains("cachee")) {
      if (e.key === "Escape") fermerFiche();
      return;
    }
    if (e.key === " " || e.key === "k") { e.preventDefault(); video.paused ? video.play() : video.pause(); }
    if (e.key === "ArrowRight") video.currentTime += 10;
    if (e.key === "ArrowLeft") video.currentTime -= 10;
    if (e.key === "f") $("#btn-plein-ecran").click();
    if (e.key === "Escape" && !document.fullscreenElement) fermerLecteur();
    montrerControles();
  });

  // Bouton retour d'Android (dans l'APK) : ferme le lecteur ou la fiche au lieu de quitter
  window.addEventListener("popstate", () => {
    if (!lecteur.classList.contains("cachee")) fermerLecteur();
    else if (!$("#fiche").classList.contains("cachee")) fermerFiche();
    history.pushState(null, "", location.href);
  });
  history.pushState(null, "", location.href);
  window.addEventListener("pagehide", () => sauver(true));

  /* ---------- Divers ---------- */
  $("#fiche-fermer").onclick = fermerFiche;
  $(".fiche-fond", $("#fiche")).onclick = fermerFiche;
  $("#avatar-actuel").onclick = () => afficherProfils();
  $("#btn-reessayer").onclick = connecter;
  $("#recherche").addEventListener("input", afficherAccueil);
  $$("#entete nav .lien").forEach(b => b.onclick = () => {
    filtre = b.dataset.filtre; $$("#entete nav .lien").forEach(x => x.classList.toggle("actif", x === b));
    window.scrollTo(0, 0); afficherAccueil();
  });
  window.addEventListener("scroll", () => $("#entete").classList.toggle("plein", scrollY > 40), { passive: true });

  let demarre = false;
  function demarrer() {
    const liste = profils();
    if (!liste.length) { store.set("profils", [{ id: "moi", nom: "Moi", couleur: COULEURS[0] }]); }
    if (profil && profils().some(p => p.id === profil.id)) { afficherAccueil(); montrer("ecran-accueil"); }
    else afficherProfils();
    if (demarre) return;
    demarre = true;
    setInterval(rafraichir, 60000);
    MAJ.verifier(); setInterval(() => MAJ.verifier(), 5 * 60000);
  }

  if (Compte.actif()) Compte.brancher();
  if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
  window.addEventListener("online", () => rafraichir());
  window.addEventListener("beforeunload", (e) => { if (Object.keys(DL.enCours).length) { e.preventDefault(); e.returnValue = ""; } });

  connecter();
})();
