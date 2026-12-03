/* FLIXORA — comptes : Discord, Google (Gmail), Microsoft (Hotmail/Outlook) ou e-mail.
   Chaque compte garde sa liste, sa progression et ses réglages sur tous ses appareils. */
(function(){
  var SUPA_URL = 'https://ckhvjcbizhrkhoauqxwp.supabase.co';
  var SUPA_CLE = 'sb_publishable_2KhR2SI2Jm17svomY-3WRg_orP9uN2b';
  var CLES = ['fx:progress', 'fx:mylist', 'fx:fun'];
  if (!window.supabase) return;
  var sb = window.supabase.createClient(SUPA_URL, SUPA_CLE, {
    auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true, flowType: 'pkce' }
  });
  var C = { user: null, minuterie: null, creation: false };
  window.FXCOMPTE = C;

  function lire(k){ try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch(e) { return null; } }
  function ecrire(k, v){ try { localStorage.setItem(k, JSON.stringify(v)); } catch(e) {} }
  function infos(u){
    var m = u.user_metadata || {}, p = (u.app_metadata || {}).provider || 'email';
    return { name: m.full_name || m.name || m.user_name || m.preferred_username || (u.email || '').split('@')[0] || 'Moi',
             avatar: m.avatar_url || m.picture || '', email: u.email || '', kind: p === 'email' ? 'email' : 'web', provider: p };
  }

  /* ---------- synchro avec le compte ---------- */
  C.envoyer = function(){
    if (!C.user) return;
    var d = {}; CLES.forEach(function(k){ d[k] = lire(k); });
    ecrire('fx:compte-maj', Date.now());
    sb.from('flixora_comptes').upsert({ user_id: C.user.id, donnees: d, maj: new Date().toISOString() }).then(function(){}, function(){});
  };
  C.planifier = function(){ if (!C.user) return; clearTimeout(C.minuterie); C.minuterie = setTimeout(C.envoyer, 2500); };
  function charger(){
    return sb.from('flixora_comptes').select('donnees, maj').eq('user_id', C.user.id).maybeSingle().then(function(r){
      var meme = lire('fx:compte-id') === C.user.id;
      if (r.data) {
        var distant = new Date(r.data.maj).getTime(), local = lire('fx:compte-maj') || 0;
        if (!meme || distant > local + 2000) {
          CLES.forEach(function(k){ ecrire(k, (r.data.donnees || {})[k] || null); });
          ecrire('fx:compte-maj', distant); ecrire('fx:compte-id', C.user.id);
          return true;   // il faut recharger pour afficher les données du compte
        }
      } else {
        if (!meme) CLES.forEach(function(k){ localStorage.removeItem(k); });
        ecrire('fx:compte-id', C.user.id); C.envoyer();
        return !meme;
      }
      ecrire('fx:compte-id', C.user.id);
      return false;
    }, function(){ return false; });
  }

  /* ---------- écran de connexion ---------- */
  var css = document.createElement('style');
  css.textContent =
    '#fxlogin{position:fixed;inset:0;z-index:100000;background:radial-gradient(circle at 50% -10%,#4a0508,#000 60%);display:flex;align-items:center;justify-content:center;padding:20px;overflow:auto;font-family:inherit}' +
    '#fxlogin .bx{width:min(400px,100%);display:flex;flex-direction:column;gap:12px;text-align:center}' +
    '#fxlogin img.lg{width:92px;height:92px;border-radius:50%;margin:0 auto}' +
    '#fxlogin h1{color:#e50914;font-size:42px;font-weight:900;letter-spacing:1px;margin:4px 0 0}' +
    '#fxlogin h2{color:#fff;font-size:20px;margin:2px 0 8px}' +
    '#fxlogin .pv{position:relative;display:flex;align-items:center;justify-content:center;background:#fff;color:#1f1f1f;border:0;border-radius:8px;padding:14px 16px 14px 52px;font:600 15px inherit;cursor:pointer}' +
    '#fxlogin .pv:active{transform:scale(.98)} #fxlogin .pv img{position:absolute;left:16px;width:22px;height:22px}' +
    '#fxlogin .sep{display:flex;align-items:center;gap:10px;color:#888;font-size:13px;margin:4px 0}' +
    '#fxlogin .sep:before,#fxlogin .sep:after{content:"";flex:1;height:1px;background:#333}' +
    '#fxlogin input{background:#222;border:1px solid #333;color:#fff;border-radius:8px;padding:14px;font-size:16px;outline:0}' +
    '#fxlogin input:focus{border-color:#e50914}' +
    '#fxlogin .go{background:#e50914;color:#fff;border:0;border-radius:8px;padding:14px;font-weight:800;font-size:16px;cursor:pointer}' +
    '#fxlogin .bas{color:#999;font-size:14px} #fxlogin .bas b{color:#fff;cursor:pointer}' +
    '#fxlogin .msg{color:#ffb020;font-size:14px;min-height:18px}';
  document.head.appendChild(css);

  C.ecran = function(){
    if (document.getElementById('fxlogin')) return;
    var g = document.getElementById('dgate'); if (g) g.remove();
    var el = document.createElement('div'); el.id = 'fxlogin';
    el.innerHTML = '<div class="bx"><img class="lg" src="logo.png" alt=""><h1>FLIXORA</h1><h2 id="fxT">Se connecter</h2>' +
      '<button class="pv" data-p="discord"><img src="icons/discord.svg" alt="">Continuer avec Discord</button>' +
      '<button class="pv" data-p="google"><img src="icons/google.svg" alt="">Continuer avec Gmail</button>' +
      '<button class="pv" data-p="azure"><img src="icons/microsoft.svg" alt="">Continuer avec Hotmail / Outlook</button>' +
      '<div class="sep">ou avec ton e-mail</div>' +
      '<form id="fxF" style="display:flex;flex-direction:column;gap:10px"><input id="fxE" type="email" placeholder="Adresse e-mail" autocomplete="email" required>' +
      '<input id="fxM" type="password" placeholder="Mot de passe (6 caractères minimum)" minlength="6" autocomplete="current-password" required>' +
      '<button class="go" id="fxGo" type="submit">Se connecter</button></form>' +
      '<div class="bas"><span id="fxQ">Nouveau sur FLIXORA ?</span> <b id="fxB">Créer un compte</b></div><div class="msg" id="fxMsg"></div></div>';
    document.body.appendChild(el);
    var msg = function(t){ document.getElementById('fxMsg').textContent = t || ''; };
    [].forEach.call(el.querySelectorAll('.pv'), function(b){
      b.onclick = function(){
        msg('Ouverture…');
        var p = b.getAttribute('data-p');
        sb.auth.signInWithOAuth({ provider: p, options: { redirectTo: location.origin + '/', scopes: p === 'azure' ? 'email openid profile' : undefined } })
          .then(function(r){ if (r.error) msg(traduire(r.error)); });
      };
    });
    document.getElementById('fxB').onclick = function(){
      C.creation = !C.creation;
      document.getElementById('fxT').textContent = C.creation ? 'Créer un compte' : 'Se connecter';
      document.getElementById('fxGo').textContent = C.creation ? 'Créer mon compte' : 'Se connecter';
      document.getElementById('fxQ').textContent = C.creation ? 'Déjà un compte ?' : 'Nouveau sur FLIXORA ?';
      document.getElementById('fxB').textContent = C.creation ? 'Se connecter' : 'Créer un compte';
      msg('');
    };
    document.getElementById('fxF').onsubmit = function(e){
      e.preventDefault();
      var email = document.getElementById('fxE').value.trim(), mdp = document.getElementById('fxM').value;
      msg(C.creation ? 'Création du compte…' : 'Connexion…');
      var p = C.creation ? sb.auth.signUp({ email: email, password: mdp, options: { emailRedirectTo: location.origin + '/' } })
                         : sb.auth.signInWithPassword({ email: email, password: mdp });
      p.then(function(r){
        if (r.error) return msg(traduire(r.error));
        if (!r.data.session) return msg('Presque fini : clique sur le lien reçu par e-mail pour confirmer ton compte.');
        apresConnexion(r.data.session.user, true);
      });
    };
  };
  function traduire(e){
    var m = String((e && e.message) || e);
    if (/Invalid login/i.test(m)) return 'E-mail ou mot de passe incorrect.';
    if (/already registered/i.test(m)) return 'Ce compte existe déjà : connecte-toi.';
    if (/not confirmed/i.test(m)) return 'Confirme d\'abord ton e-mail (regarde ta boîte mail).';
    if (/provider is not enabled|Unsupported provider/i.test(m)) return 'Cette connexion n\'est pas encore activée.';
    if (/Password should be/i.test(m)) return 'Le mot de passe doit faire au moins 6 caractères.';
    if (/rate limit/i.test(m)) return 'Trop d\'essais, réessaie dans quelques minutes.';
    return 'Erreur : ' + m;
  }
  function apresConnexion(u, recharger){
    C.user = u;
    ecrire('fx:compte', infos(u));
    charger().then(function(change){
      if (recharger || change) location.replace(location.origin + '/');
    });
  }
  C.deconnecter = function(){
    C.envoyer();
    sb.auth.signOut().then(function(){}, function(){}).then(function(){
      ['fx:compte', 'fx:compte-id', 'fx:compte-maj'].concat(CLES).forEach(function(k){ localStorage.removeItem(k); });
      location.replace(location.origin + '/');
    });
  };

  /* ---------- démarrage ---------- */
  window.discordGate = function(){ if (!C.user) C.ecran(); };
  sb.auth.getSession().then(function(r){
    var s = r.data && r.data.session;
    if (!s) {
      if (window.FX_OFF && !navigator.onLine && lire('fx:compte')) return;   // sans réseau : on garde l'accès aux téléchargements
      localStorage.removeItem('fx:compte');
      return C.ecran();
    }
    var dejaAffiche = !!lire('fx:compte');
    C.user = s.user;
    ecrire('fx:compte', infos(s.user));
    charger().then(function(change){
      if (change || !dejaAffiche) location.replace(location.origin + '/');
    });
  }, function(){ if (!lire('fx:compte')) C.ecran(); });
})();
