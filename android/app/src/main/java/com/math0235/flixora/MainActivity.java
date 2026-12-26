package com.math0235.flixora;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.Context;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.view.View;
import android.view.Window;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.InputStream;
import java.util.List;

public class MainActivity extends Activity {

    WebView web;
    final Handler ui = new Handler(Looper.getMainLooper());
    boolean firstResume = true;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        // tout se copie sur le téléphone dès que ça arrive sur le PC
        if (!Store.prefs(this).getBoolean("tout_copier_v1", false)) {
            Store.prefs(this).edit().putBoolean("tout_copier_v1", true).putBoolean("auto", true)
                    .putBoolean("smart", false).remove("ignored").apply();
        }
        SyncJob.schedule(this);
        Store.migrateAccount(this);
        Updater.prefetch(this);          // la nouvelle version se télécharge toute seule
        Window w = getWindow();
        w.setStatusBarColor(Color.BLACK);
        w.setNavigationBarColor(Color.BLACK);

        web = new WebView(this);
        web.setBackgroundColor(Color.BLACK);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        web.setWebViewClient(new WebViewClient() {
            // les affiches sont servies par l'appli elle-même (https://flixora.local/img/...)
            @Override
            public android.webkit.WebResourceResponse shouldInterceptRequest(WebView view, android.webkit.WebResourceRequest req) {
                android.net.Uri u = req.getUrl();
                if ("flixora.local".equals(u.getHost()) && u.getPath() != null && u.getPath().startsWith("/img/")) {
                    try {
                        File f = new File(Store.imgDir(MainActivity.this), u.getLastPathSegment());
                        if (f.getParentFile().equals(Store.imgDir(MainActivity.this)) && f.isFile()) {
                            String type = "image/jpeg";
                            byte[] head = new byte[4];
                            java.io.FileInputStream probe = new java.io.FileInputStream(f);
                            probe.read(head);
                            probe.close();
                            if (head[0] == (byte) 0x89 && head[1] == 'P') type = "image/png";
                            else if (head[0] == 'R' && head[1] == 'I') type = "image/webp";
                            return new android.webkit.WebResourceResponse(type, null, new java.io.FileInputStream(f));
                        }
                    } catch (Exception ignored) { }
                    return new android.webkit.WebResourceResponse("text/plain", null, 404, "Not found",
                            null, new java.io.ByteArrayInputStream(new byte[0]));
                }
                return null;
            }
        });
        web.setWebChromeClient(new WebChromeClient());
        web.addJavascriptInterface(new Bridge(), "App");
        String startTab = getIntent().getStringExtra("tab");
        if (startTab != null && startTab.matches("[a-z]+")) pendingTab = startTab;
        pendingOpen = linkId(getIntent());
        web.loadUrl("file:///android_asset/web/index.html");
        setContentView(web);

        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
        }
        if (Store.prefs(this).getBoolean("relay", false) && !RelayService.running) {
            try { RelayService.start(this); } catch (Exception ignored) { }
        }
        // copie automatique des nouveautés à l'ouverture
        if (!Store.host(this).isEmpty() && !SyncService.running) {
            try { SyncService.start(this); } catch (Exception ignored) { }
        }
    }

    static final int PICK_VIDEOS = 7, PICK_AVATAR = 8, PICK_BANNER = 9, PICK_POSTER = 10, PICK_VOICE = 11;

    void say(final String msg) {
        runOnUiThread(new Runnable() { public void run() { Toast.makeText(MainActivity.this, msg, Toast.LENGTH_SHORT).show(); } });
    }
    String posterFor = "";
    boolean pickForFun = false;
    /** profil Discord remis à jour (photo, bannière, déco) : la page se redessine sans rien dire */
    final Discord.Done profileDone = new Discord.Done() { public void done(String json, String err) {
        if (json != null) js("window.onDiscordSilent && onDiscordSilent(" + JSONObject.quote(json) + ");window.applyLook && applyLook();window.render && render();window.refreshSheet && refreshSheet()");
    } };

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == PICK_VOICE) {        // recherche à la voix : on met ce qui a été dit dans la recherche
            if (resultCode != RESULT_OK || data == null) return;
            java.util.ArrayList<String> r = data.getStringArrayListExtra(android.speech.RecognizerIntent.EXTRA_RESULTS);
            if (r != null && !r.isEmpty()) js("window.onVoice && onVoice(" + JSONObject.quote(r.get(0)) + ")");
            return;
        }
        if (requestCode == PICK_AVATAR || requestCode == PICK_BANNER) {
            if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
            final boolean banner = requestCode == PICK_BANNER;
            final android.net.Uri u = data.getData();
            final boolean forFun = pickForFun; pickForFun = false;
            new Thread(new Runnable() { public void run() {
                try {
                    if (forFun) {      // compte Discord : la photo choisie va dans « Personnaliser »
                        String img = EmailAccount.imageData(MainActivity.this, u, banner);
                        js("window.onPickedImage && onPickedImage('" + (banner ? "banner" : "avatar") + "'," + JSONObject.quote(img) + ")");
                        return;
                    }
                    String info = EmailAccount.setImage(MainActivity.this, banner ? "banner" : "avatar",
                            EmailAccount.imageData(MainActivity.this, u, banner));
                    js("window.onProfile && onProfile(" + JSONObject.quote(info) + ")");
                } catch (Exception e) {
                    runOnUiThread(new Runnable() { public void run() {
                        Toast.makeText(MainActivity.this, "Image impossible à utiliser", Toast.LENGTH_SHORT).show();
                    } });
                }
            } }).start();
            return;
        }
        if (requestCode == PICK_POSTER) {
            if (resultCode != RESULT_OK || data == null || data.getData() == null) return;
            final Uri img = data.getData();
            final String iid = posterFor;
            new Thread(new Runnable() { public void run() {
                try {
                    InputStream in = getContentResolver().openInputStream(img);
                    java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                    byte[] b = new byte[65536];
                    int n;
                    while ((n = in.read(b)) > 0) { bo.write(b, 0, n); if (bo.size() > 20 * 1024 * 1024) break; }
                    in.close();
                    java.net.HttpURLConnection con = Net.open(Store.baseUrl(MainActivity.this) + "/api/manage/image?id=" + Uri.encode(iid),
                            Store.code(MainActivity.this), 8000, 60000);
                    con.setRequestMethod("POST");
                    con.setDoOutput(true);
                    con.setFixedLengthStreamingMode(bo.size());
                    java.io.OutputStream out = con.getOutputStream();
                    out.write(bo.toByteArray());
                    out.close();
                    int st = con.getResponseCode();
                    con.disconnect();
                    say(st < 400 ? "Image changée sur le PC" : "Le PC a refusé l'image");
                    if (st < 400) SyncService.start(MainActivity.this);
                } catch (Exception e) { say("PC injoignable"); }
            } }).start();
            return;
        }
        if (requestCode != PICK_VIDEOS) return;
        JSONArray picked = new JSONArray();
        if (resultCode == RESULT_OK && data != null) {
            java.util.List<android.net.Uri> uris = new java.util.ArrayList<>();
            if (data.getClipData() != null) {
                for (int i = 0; i < data.getClipData().getItemCount(); i++) uris.add(data.getClipData().getItemAt(i).getUri());
            } else if (data.getData() != null) uris.add(data.getData());
            for (android.net.Uri u : uris) {
                try {
                    try { getContentResolver().takePersistableUriPermission(u, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) { }
                    String name = "video.mp4";
                    long size = -1;
                    android.database.Cursor cur = getContentResolver().query(u, null, null, null, null);
                    if (cur != null) {
                        if (cur.moveToFirst()) {
                            int ni = cur.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME);
                            int si = cur.getColumnIndex(android.provider.OpenableColumns.SIZE);
                            if (ni >= 0 && !cur.isNull(ni)) name = cur.getString(ni);
                            if (si >= 0 && !cur.isNull(si)) size = cur.getLong(si);
                        }
                        cur.close();
                    }
                    picked.put(new JSONObject().put("uri", u.toString()).put("name", name).put("size", size));
                } catch (Exception ignored) { }
            }
        }
        js("onPicked(" + picked.toString() + ")");
    }

    static volatile boolean visible = false;

    @Override
    protected void onStart() {
        super.onStart();
        visible = true;
    }

    @Override
    protected void onStop() {
        super.onStop();
        visible = false;
        // FLIXORA n'est plus à l'écran : on installe la mise à jour sans rien demander (si Android le permet)
        if (!isChangingConfigurations()) Updater.installIfReady(this);
    }

    @Override
    protected void onPause() {
        super.onPause();
        syncH.removeCallbacks(autoSync);
        syncH.removeCallbacks(updCheck);
        web.onPause();   // coupe les bandes-annonces quand on quitte l'écran
    }

    @Override
    protected void onResume() {
        super.onResume();
        web.onResume();
        if (!firstResume) js("window.onAppResume && onAppResume()");
        firstResume = false;
        Discord.refresh(this, false, profileDone);
        // même compte sur le PC ou un autre téléphone : « Reprendre » et « Ma liste » à jour tout de suite
        Store.pullFromPcAsync(this, new Runnable() { public void run() { js("window.onAppResume && onAppResume()"); } });
        autoSync.run();
        syncH.postDelayed(updCheck, 20000);
    }

    // mises à jour : on regarde toutes les 2 minutes ; la nouvelle version se télécharge en fond
    // et le bouton « Mise à jour » s'allume (elle s'installe toute seule dès que tu quittes l'appli)
    final Runnable updCheck = new Runnable() {
        public void run() {
            syncH.removeCallbacks(this);
            Updater.prefetch(MainActivity.this);
            js("window.checkUpd && checkUpd(false)");
            syncH.postDelayed(this, 2 * 60 * 1000L);
        }
    };

    // tant que l'appli est ouverte : on regarde les nouveautés du PC toutes les 5 min
    final android.os.Handler syncH = new android.os.Handler(android.os.Looper.getMainLooper());
    final Runnable autoSync = new Runnable() {
        public void run() {
            syncH.removeCallbacks(this);
            if (!Store.host(MainActivity.this).isEmpty() && !SyncService.running) {
                try { SyncService.start(MainActivity.this); } catch (Exception ignored) { }
            }
            syncH.postDelayed(this, 5 * 60 * 1000L);
        }
    };


    @Override
    public void onBackPressed() {
        web.evaluateJavascript("window.goBack ? goBack() : false", new ValueCallback<String>() {
            public void onReceiveValue(String v) {
                if (!"true".equals(v)) finish();
            }
        });
    }

    String pendingTab = "";
    String pendingOpen = "";

    /** lien du bot Discord : flixora://open?id=… */
    static String linkId(Intent in) {
        try {
            android.net.Uri u = in == null ? null : in.getData();
            String id = u == null ? null : u.getQueryParameter("id");
            return id != null && id.matches("[A-Za-z0-9_.-]{1,80}") ? id : "";
        } catch (Exception e) { return ""; }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        String t = intent.getStringExtra("tab");
        if (t != null && t.matches("[a-z]+")) js("window.setTab && setTab('" + t + "')");
        String oid = linkId(intent);
        if (!oid.isEmpty()) js("window.openFromLink && openFromLink('" + oid + "')");
    }

    void js(final String code) {
        ui.post(new Runnable() { public void run() { web.evaluateJavascript(code, null); } });
    }

    static String q(String s) { return JSONObject.quote(s); }

    /** Fonctions appelées par l'interface (index.html) */
    class Bridge {
        @JavascriptInterface
        public boolean canVoice() {
            try {
                return !getPackageManager().queryIntentActivities(new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH), 0).isEmpty();
            } catch (Exception e) { return false; }
        }
        @JavascriptInterface
        public void voiceSearch() {
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(android.speech.RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                i.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE_MODEL, android.speech.RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                i.putExtra(android.speech.RecognizerIntent.EXTRA_LANGUAGE, "fr-FR");
                i.putExtra(android.speech.RecognizerIntent.EXTRA_PROMPT, "Dis le titre d'un film ou d'une série");
                i.putExtra(android.speech.RecognizerIntent.EXTRA_MAX_RESULTS, 1);
                try { startActivityForResult(i, PICK_VOICE); }
                catch (Exception e) { js("window.toast && toast('La recherche à la voix n\\'est pas disponible sur ce téléphone')"); }
            } });
        }
        @JavascriptInterface
        public String startOpen() { String o = pendingOpen; pendingOpen = ""; return o; }

        /** petite requête vers le PC (avis, notes…) : la réponse revient dans window[cb] */
        @JavascriptInterface
        public void apiAsync(final String path, final String body, final String cb) {
            if (cb == null || !cb.matches("[A-Za-z_][A-Za-z0-9_]*") || path == null || !path.startsWith("/api/")) return;
            new Thread(new Runnable() { public void run() {
                String out = "null";
                try {
                    String base = Store.baseUrl(MainActivity.this), code = Store.code(MainActivity.this);
                    if (!base.isEmpty()) {
                        String url = base + path + (path.contains("?") ? "&" : "?") + "c=" + Uri.encode(code);
                        Object r = (body == null || body.isEmpty()) ? Net.getAny(url, code, 6000) : Net.postForJson(url, code, body, 6000);
                        out = r.toString();
                    }
                } catch (Exception ignored) { }
                js("window." + cb + " && window." + cb + "(" + out + ")");
            } }).start();
        }

        /** adresse du PC et code : pour lire les bandes-annonces gardées sur le PC */
        @JavascriptInterface
        public String srvBase() { return Store.baseUrl(MainActivity.this) + "|" + Store.code(MainActivity.this); }

        @JavascriptInterface
        public String discordInfo() { return Discord.info(MainActivity.this); }

        @JavascriptInterface
        public void emailLogin(final String email, final String name, final String password) {
            try {
                JSONObject o = EmailAccount.login(MainActivity.this, email, name, password);
                js("onDiscord(" + JSONObject.quote(o.toString()) + ",'')");
            } catch (Exception e) {
                js("onDiscord(null," + JSONObject.quote(e.getMessage() == null ? "Connexion impossible" : e.getMessage()) + ")");
            }
        }

        /** « Actualiser depuis Discord » : reprend tout de suite ta photo, ta bannière et ta déco */
        @JavascriptInterface
        public void refreshDiscord() { Discord.refresh(MainActivity.this, true, profileDone); }

        /** Personnaliser : photo de profil ou bannière perso (à la place de celles de Discord) */
        @JavascriptInterface
        public void pickImage(final String which) { pickForFun = true; pickProfile(which); }

        /** choisir sa photo de profil ou sa bannière dans la galerie */
        @JavascriptInterface
        public void pickProfile(final String which) {
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(Intent.ACTION_GET_CONTENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);
                try { startActivityForResult(Intent.createChooser(i, "banner".equals(which) ? "Choisis ta bannière" : "Choisis ta photo"),
                        "banner".equals(which) ? PICK_BANNER : PICK_AVATAR); }
                catch (Exception e) { toast("Impossible d'ouvrir ta galerie"); }
            } });
        }

        @JavascriptInterface
        public void discordLogout() { Discord.logout(MainActivity.this); }

        /** premier lancement : « Se connecter avec Discord » ; le bot FLIXORA vérifie l'accès et donne l'adresse du PC */
        @JavascriptInterface
        public void discordConnect() {
            ui.post(new Runnable() { public void run() {
                Discord.login(MainActivity.this, new Discord.Done() {
                    public void done(final String json, String err) {
                        if (err != null || json == null) { js("onConnect(false," + q(err == null ? "Connexion Discord annulée" : err) + ")"); return; }
                        try { JSONObject d0 = new JSONObject(json); Store.switchAccount(MainActivity.this, d0.optString("id"), d0.optString("name")); } catch (Exception ignored) { }
                        js("window.onDiscordSilent && onDiscordSilent(" + JSONObject.quote(json) + ")");
                        new Thread(new Runnable() { public void run() {
                            try {
                                JSONObject cl = new JSONObject(new String(Discord.get("https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/cloud.json?t=" + System.currentTimeMillis(), null), "UTF-8"));
                                String bot = cl.optString("bot");
                                if (bot.isEmpty()) throw new Exception("Le bot FLIXORA n'est pas encore en ligne. Demande un code d'invitation.");
                                java.net.HttpURLConnection con = (java.net.HttpURLConnection) new java.net.URL(bot.replaceAll("/+$", "") + "/api/connect").openConnection();
                                con.setConnectTimeout(10000); con.setReadTimeout(15000);
                                con.setRequestMethod("POST"); con.setDoOutput(true);
                                con.setRequestProperty("Content-Type", "application/json");
                                con.getOutputStream().write(new JSONObject().put("token", Discord.lastToken).toString().getBytes("UTF-8"));
                                int rc = con.getResponseCode();
                                java.io.InputStream in = rc < 400 ? con.getInputStream() : con.getErrorStream();
                                java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                                byte[] buf = new byte[8192]; int n;
                                while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
                                JSONObject r = new JSONObject(bo.toString("UTF-8"));
                                if (r.has("error")) throw new Exception(r.optString("error"));
                                JSONObject inv = new JSONObject().put("c", r.optString("code")).put("h", r.optJSONArray("hosts")).put("n", r.optString("name"));
                                String b64 = android.util.Base64.encodeToString(inv.toString().getBytes("UTF-8"),
                                        android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP);
                                joinInvite("FLIXORA-" + b64);
                            } catch (Exception e) {
                                String m = e.getMessage();
                                js("onConnect(false," + q(m == null || m.isEmpty() ? "Le bot FLIXORA ne répond pas, réessaie." : m) + ")");
                            }
                        } }).start();
                    }
                });
            } });
        }

        /** connexion avec un e-mail et un mot de passe (sans Discord) : le PC vérifie, le propriétaire accepte les nouveaux comptes */
        @JavascriptInterface
        public void mailConnect(final String mode, final String email, final String pass, final String name) {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject cl = new JSONObject(new String(Discord.get("https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/cloud.json?t=" + System.currentTimeMillis(), null), "UTF-8"));
                    String bot = cl.optString("bot").replaceAll("/+$", "");
                    java.util.ArrayList<String> list = new java.util.ArrayList<>();
                    try {
                        JSONObject w = new JSONObject(new String(Discord.get(bot + "/api/where?t=" + System.currentTimeMillis(), null), "UTF-8"));
                        if (!w.optString("pc").isEmpty()) list.add(w.optString("pc"));
                        org.json.JSONArray all = w.optJSONArray("all");
                        for (int i = 0; all != null && i < all.length(); i++) if (!list.contains(all.optString(i))) list.add(all.optString(i));
                    } catch (Exception ignored) { }
                    String b0 = Store.baseUrl(MainActivity.this);
                    if (b0 != null && !b0.isEmpty() && !list.contains(b0)) list.add(b0);
                    if (list.isEmpty()) throw new Exception("Le PC FLIXORA est éteint pour le moment. Réessaie plus tard.");
                    String body = new JSONObject().put("email", email).put("pass", pass).put("name", name).toString();
                    JSONObject r = null;
                    String okUrl = "";
                    for (String u : list) {
                        try {
                            java.net.HttpURLConnection con = (java.net.HttpURLConnection) new java.net.URL(u.replaceAll("/+$", "") + "/api/mail/" + ("reg".equals(mode) ? "register" : "login")).openConnection();
                            con.setConnectTimeout(8000); con.setReadTimeout(15000);
                            con.setRequestMethod("POST"); con.setDoOutput(true);
                            con.setRequestProperty("Content-Type", "application/json");
                            con.getOutputStream().write(body.getBytes("UTF-8"));
                            int rc = con.getResponseCode();
                            java.io.InputStream in = rc < 400 ? con.getInputStream() : con.getErrorStream();
                            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                            byte[] buf = new byte[8192]; int k;
                            while (in != null && (k = in.read(buf)) > 0) bo.write(buf, 0, k);
                            r = new JSONObject(bo.toString("UTF-8"));
                            okUrl = u.replaceAll("/+$", "");
                            break;
                        } catch (Exception ignored) { }
                    }
                    if (r == null) throw new Exception("Le PC FLIXORA est éteint pour le moment. Réessaie plus tard.");
                    if (r.has("error")) throw new Exception(r.optString("error"));
                    if (r.optBoolean("wait")) { js("onMailDone(true," + q("Compte créé ! Le propriétaire de FLIXORA doit maintenant l'accepter. Reviens te connecter un peu plus tard.") + ")"); return; }
                    JSONObject prof = EmailAccount.login(MainActivity.this, email, r.optString("name", name), pass);
                    js("window.onDiscordSilent && onDiscordSilent(" + JSONObject.quote(prof.toString()) + ")");
                    // l'adresse qui vient de répondre d'abord, puis les autres adresses du PC
                    org.json.JSONArray hs = new org.json.JSONArray();
                    if (!okUrl.isEmpty()) hs.put(okUrl);
                    org.json.JSONArray rh = r.optJSONArray("hosts");
                    for (int k2 = 0; rh != null && k2 < rh.length(); k2++) if (!rh.optString(k2).equals(okUrl)) hs.put(rh.optString(k2));
                    js("onMailDone(null," + q("Connecté ! Chargement des films…") + ")");
                    JSONObject inv = new JSONObject().put("c", r.optString("code")).put("h", hs).put("n", r.optString("srv"));
                    String b64 = android.util.Base64.encodeToString(inv.toString().getBytes("UTF-8"),
                            android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP);
                    joinInvite("FLIXORA-" + b64);
                } catch (Exception e) {
                    String m = e.getMessage();
                    js("onConnect(false," + q(m == null || m.isEmpty() ? "Connexion impossible, réessaie." : m) + ")");
                }
            } }).start();
        }

        /** « Se connecter avec Discord » partout : profil ET accès aux films (plus jamais d'ancienne clé) */
        @JavascriptInterface
        public void discordLogin() { discordConnect(); }

        /** ce téléphone utilise encore une ancienne clé (refusée par le PC) : il faut se reconnecter avec Discord */
        @JavascriptInterface
        public boolean needsDiscordAccess() {
            String c = Store.code(MainActivity.this);
            return c != null && !c.isEmpty() && !c.startsWith("dc:") && !c.startsWith("ml:");
        }


        @JavascriptInterface
        public String getState() {
            try {
                JSONObject cat = Store.catalog(MainActivity.this);
                JSONObject local = new JSONObject();
                JSONObject imgs = new JSONObject();
                File imgDir = Store.imgDir(MainActivity.this);
                File[] imgFiles = imgDir.listFiles();
                if (imgFiles != null) for (File f : imgFiles) {
                    String n = f.getName();
                    int u = n.indexOf('_');
                    if (u > 0 && n.endsWith(".jpg") && f.length() > 0) imgs.put(n.substring(0, u), "https://flixora.local/img/" + n);
                }
                for (JSONObject[] v : Store.allVideos(cat)) {
                    JSONObject e = v[0];
                    String id = e.optString("id");
                    if (Store.localMedia(MainActivity.this, e) != null) local.put(id, 1);
                    else if (Store.partFile(MainActivity.this, id, e.optString("ext", "mp4")).exists()) {
                        long size = e.optLong("size", 1);
                        long have = Store.partFile(MainActivity.this, id, e.optString("ext", "mp4")).length();
                        local.put(id, size > 0 ? Math.min(0.99, (double) have / size) : 0);
                    }
                }
                JSONObject st = new JSONObject();
                st.put("items", cat.optJSONArray("items"));
                st.put("pcName", cat.optString("pcName"));
                st.put("announces", cat.optJSONArray("announces") != null ? cat.optJSONArray("announces") : new JSONArray());
                st.put("local", local);
                st.put("imgs", imgs);
                st.put("progress", Store.allProgress(MainActivity.this));
                st.put("ignored", new JSONArray(Store.ignored(MainActivity.this)));
                st.put("host", Store.host(MainActivity.this));
                st.put("code", Store.code(MainActivity.this));
                st.put("auto", Store.auto(MainActivity.this));
                st.put("remote", Store.hasRemote(MainActivity.this));
                st.put("away", Store.host(MainActivity.this).startsWith("100."));
                st.put("metered", Store.metered(MainActivity.this));
                st.put("lastSync", Store.prefs(MainActivity.this).getLong("lastSync", 0));
                return st.toString();
            } catch (Exception e) {
                return "{\"items\":[]}";
            }
        }

        @JavascriptInterface
        public String syncStatus() {
            try {
                JSONObject o = new JSONObject();
                o.put("running", SyncService.running);
                o.put("phase", SyncService.phase);
                o.put("message", SyncService.message);
                o.put("id", SyncService.currentId);
                o.put("title", SyncService.currentTitle);
                o.put("done", SyncService.curDone);
                o.put("total", SyncService.curTotal);
                o.put("index", SyncService.index);
                o.put("count", SyncService.count);
                return o.toString();
            } catch (Exception e) { return "{}"; }
        }

        @JavascriptInterface
        public void sync() {
            ui.post(new Runnable() { public void run() {
                if (Store.host(MainActivity.this).isEmpty()) return;
                SyncService.start(MainActivity.this);
            } });
        }

        @JavascriptInterface
        public void stopSync() {
            SyncService.stopAsked = true;
        }

        /** télécharger un film, un épisode ou une série entière */
        @JavascriptInterface
        public void download(String id) {
            Store.setIgnored(MainActivity.this, id, false);
            synchronized (SyncService.wanted) { SyncService.wanted.add(id); }
            if (SyncService.running) {
                toast("Ajouté à la file d'attente");
                // relance un tour après la copie en cours
                new Thread(new Runnable() { public void run() {
                    while (SyncService.running) { try { Thread.sleep(1500); } catch (InterruptedException e) { return; } }
                    sync();
                } }).start();
            } else {
                sync();
            }
        }

        /** profils façon Netflix : le compte actuel (numéro) */
        @JavascriptInterface
        public String currentAccount() { return Store.account(); }

        /** profils façon Netflix : passe sur un autre profil (sa progression, sa liste et sa boutique viennent du PC) */
        @JavascriptInterface
        public void switchProfile(final String id, final String name) {
            if (id == null || !id.matches("[0-9]{5,24}")) return;
            Store.switchAccount(MainActivity.this, id, name == null ? "" : name);
            new Thread(new Runnable() { public void run() {
                try { Store.syncWithPc(MainActivity.this, Store.baseUrl(MainActivity.this), Store.code(MainActivity.this)); } catch (Exception ignored) { }
                js("window.onProfileReady && onProfileReady()");
            } }).start();
        }

        /** télécharger plusieurs épisodes d'un coup (une saison entière) */
        @JavascriptInterface
        public void downloadMany(String json) {
            try {
                org.json.JSONArray a = new org.json.JSONArray(json);
                for (int i = 0; i < a.length(); i++) {
                    Store.setIgnored(MainActivity.this, a.optString(i), false);
                    synchronized (SyncService.wanted) { SyncService.wanted.add(a.optString(i)); }
                }
            } catch (Exception ignored) { }
            download("");
        }

        /** retirer plusieurs épisodes du téléphone d'un coup (une saison entière) */
        @JavascriptInterface
        public void deleteMany(String json) {
            try {
                org.json.JSONArray a = new org.json.JSONArray(json);
                for (int i = 0; i < a.length(); i++) deleteLocal(a.optString(i));
            } catch (Exception ignored) { }
        }

        /** supprime du téléphone (film, épisode ou série entière) */
        @JavascriptInterface
        public void deleteLocal(String id) {
            JSONObject cat = Store.catalog(MainActivity.this);
            Store.setIgnored(MainActivity.this, id, true);
            for (JSONObject[] v : Store.allVideos(cat)) {
                JSONObject e = v[0];
                if (id.equals(e.optString("id")) || id.equals(v[1].optString("id"))) {
                    Store.mediaFile(MainActivity.this, e.optString("id"), e.optString("ext", "mp4")).delete();
                    Store.partFile(MainActivity.this, e.optString("id"), e.optString("ext", "mp4")).delete();
                }
            }
        }

        @JavascriptInterface
        public void play(final String id) {
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(MainActivity.this, PlayerActivity.class);
                i.putExtra("id", id);
                startActivity(i);
            } });
        }

        @JavascriptInterface
        public void playTrailer(final String url, final String title) {
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(MainActivity.this, PlayerActivity.class);
                i.putExtra("url", url);
                i.putExtra("title", title);
                startActivity(i);
            } });
        }

        /** pas de bande-annonce trouvée : on la cherche sur YouTube */
        @JavascriptInterface
        public void youtubeTrailer(final String title) {
            ui.post(new Runnable() { public void run() {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(
                            "https://www.youtube.com/results?search_query=" + android.net.Uri.encode(title + " bande annonce"))));
                } catch (Exception e) { toast("YouTube introuvable"); }
            } });
        }

        @JavascriptInterface
        public void restart(String id) {
            Store.clearProgress(MainActivity.this, id);
            play(id);
        }

        @JavascriptInterface
        public void markWatched(String id, boolean watched) {
            if (watched) Store.saveProgress(MainActivity.this, id, "", 1, 1);
            else Store.clearProgress(MainActivity.this, id);
        }

        @JavascriptInterface
        public boolean getSmart() { return Store.prefs(MainActivity.this).getBoolean("smart_v2", false); }

        @JavascriptInterface
        public void setSmart(boolean v) { Store.prefs(MainActivity.this).edit().putBoolean("smart_v2", v).apply(); }

        @JavascriptInterface
        public void setAuto(boolean v) {
            Store.setAuto(MainActivity.this, v);
            if (v) sync();
        }

        /** cherche le PC sur le Wi-Fi, répond à onDiscover([...]) */
        @JavascriptInterface
        public void discover() {
            new Thread(new Runnable() { public void run() {
                List<JSONObject> list = Net.discover(MainActivity.this);
                js("onDiscover(" + new JSONArray(list).toString() + ")");
            } }).start();
        }

        /**
         * Relie le téléphone sans code : le PC affiche « Accepter ? ».
         * Répond à onPair(etat, message) : "wait", "ok" ou "no".
         */
        @JavascriptInterface
        public void pair(final String host) {
            new Thread(new Runnable() { public void run() {
                String h = host.trim();
                if (!h.contains(":")) h = h + ":8787";
                String phone = (Build.MANUFACTURER + " " + Build.MODEL).trim();
                try {
                    JSONObject r = Net.getJson(Store.url(h) + "/api/pair?name=" + android.net.Uri.encode(phone), "", 4000);
                    String req = r.optString("req");
                    js("onPair('wait'," + q("Clique sur « Accepter » sur ton PC…") + ")");
                    long end = System.currentTimeMillis() + 90000;
                    while (System.currentTimeMillis() < end) {
                        Thread.sleep(1000);
                        JSONObject st = Net.getJson(Store.url(h) + "/api/pair/status?req=" + req, "", 4000);
                        String state = st.optString("state");
                        if ("ok".equals(state)) {
                            Store.setServer(MainActivity.this, h, st.optString("code"));
                            Store.setHosts(MainActivity.this, st.optJSONArray("hosts"));
                            Store.prefs(MainActivity.this).edit().putString("pcName", st.optString("name")).apply();
                            js("onPair('ok'," + q("Relié à " + st.optString("name") + " ! Copie des films…") + ")");
                            sync();
                            return;
                        }
                        if ("no".equals(state)) {
                            js("onPair('no'," + q("Refusé sur le PC.") + ")");
                            return;
                        }
                    }
                    js("onPair('no'," + q("Pas de réponse du PC. Réessaie.") + ")");
                } catch (Exception e) {
                    js("onPair('no'," + q("PC introuvable. Vérifie que FLIXORA PC est ouvert et que tu es sur le même Wi-Fi.") + ")");
                }
            } }).start();
        }

        /** onglet à ouvrir au démarrage (ex : une notification d'annonce ouvre « Nouveautés ») */
        @JavascriptInterface
        public String startTab() { String t = pendingTab; pendingTab = ""; return t == null ? "" : t; }

        @JavascriptInterface
        public boolean isOwner() { return Store.prefs(MainActivity.this).getBoolean("is_owner", false); }

        /** le propriétaire invite quelqu'un : le PC crée une clé rien que pour cette personne → message prêt à envoyer */
        @JavascriptInterface
        public void shareInvite(final String who) {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject r = Net.postForJson(Store.baseUrl(MainActivity.this) + "/api/invite", Store.code(MainActivity.this),
                            new JSONObject().put("who", who == null ? "" : who).toString(), 8000);
                    final String code = r.getString("code");
                    final String msg = "Rejoins mon FLIXORA 🎬\n\n"
                            + "Téléphone : installe FLIXORA (https://github.com/matheo7-frz/FLIXORA/releases/latest/download/FLIXORA.apk), "
                            + "ouvre-le puis « J'ai un code d'invitation » et colle le code.\n"
                            + "PC : lance FLIXORA.exe (https://github.com/matheo7-frz/FLIXORA/releases/latest/download/FLIXORA.exe) et colle le code.\n"
                            + (r.optBoolean("internet") ? "Marche de partout, avec du réseau.\n\n" : "Pas chez moi ? Installe Tailscale et accepte mon partage.\n\n") + code;
                    js("window.onInvites && onInvites()");
                    ui.post(new Runnable() { public void run() {
                        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, msg);
                        startActivity(Intent.createChooser(i, "Envoyer l'invitation"));
                    } });
                } catch (Exception e) {
                    toast("owner".equals(e.getMessage()) ? "Seul le propriétaire du PC peut inviter" : "PC injoignable : invitation impossible");
                }
            } }).start();
        }

        /** liste des invités → onInviteList(json) */
        @JavascriptInterface
        public void listInvites() {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject r = Net.getJson(Store.baseUrl(MainActivity.this) + "/api/invites", Store.code(MainActivity.this), 6000);
                    js("window.onInviteList && onInviteList(" + q(r.toString()) + ")");
                } catch (Exception e) {
                    js("window.onInviteList && onInviteList(null)");
                }
            } }).start();
        }

        @JavascriptInterface
        public void revokeInvite(final String id) {
            new Thread(new Runnable() { public void run() {
                try {
                    Net.postForJson(Store.baseUrl(MainActivity.this) + "/api/invite/revoke", Store.code(MainActivity.this),
                            new JSONObject().put("id", id).toString(), 6000);
                    toast("Accès retiré");
                } catch (Exception e) { toast("PC injoignable"); }
                listInvites();
            } }).start();
        }

        /** demandes « Relier » en attente (propriétaire) → onPairs(json) */
        @JavascriptInterface
        public void pendingPairs() {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject r = Net.getJson(Store.baseUrl(MainActivity.this) + "/api/pairs", Store.code(MainActivity.this), 5000);
                    js("window.onPairs && onPairs(" + q(r.toString()) + ")");
                } catch (Exception ignored) { }
            } }).start();
        }

        @JavascriptInterface
        public void answerPair(final String req, final boolean ok) {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject r = Net.postForJson(Store.baseUrl(MainActivity.this) + "/api/pair/answer", Store.code(MainActivity.this),
                            new JSONObject().put("req", req).put("ok", ok).toString(), 6000);
                    toast(r.optBoolean("ok") ? (ok ? "Accepté : il est connecté" : "Demande refusée") : "Déjà traitée sur le PC");
                } catch (Exception e) { toast("PC injoignable"); }
            } }).start();
        }

        /** code d'invitation envoyé par FLIXORA PC (pour relier de loin, par Tailscale) → onConnect(ok, message) */
        @JavascriptInterface
        public void joinInvite(final String text) {
            new Thread(new Runnable() { public void run() {
                JSONObject inv;
                try {
                    String t = text.trim();
                    int i = t.indexOf("FLIXORA-");
                    if (i < 0) throw new Exception();
                    String b = t.substring(i + 8).replaceAll("[^A-Za-z0-9_-].*$", "");
                    inv = new JSONObject(new String(android.util.Base64.decode(b, android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP), "UTF-8"));
                } catch (Exception e) {
                    js("onConnect(false," + q("Ce n'est pas un code d'invitation FLIXORA. Copie tout le code (il commence par FLIXORA-).") + ")");
                    return;
                }
                String code = inv.optString("c");
                org.json.JSONArray hs = inv.optJSONArray("h");
                if (hs == null || hs.length() == 0) {
                    js("onConnect(false," + q("L'invitation n'a pas d'adresse : Tailscale doit être connecté sur le PC quand on crée le code.") + ")");
                    return;
                }
                for (int k = 0; k < hs.length(); k++) {
                    String h = hs.optString(k);
                    try {
                        JSONObject o = Net.getJson(Store.url(h) + "/api/ping", code, 7000);
                        if (!o.optBoolean("ok")) continue;
                        Store.setServer(MainActivity.this, h, code);
                        Store.setHosts(MainActivity.this, o.optJSONArray("hosts"));
                        Store.prefs(MainActivity.this).edit().putString("pcName", o.optString("name")).apply();
                        js("onConnect(true," + q("Relié à " + o.optString("name") + " ! Les films arrivent…") + ")");
                        sync();
                        return;
                    } catch (Exception ignored) { }
                }
                js("onConnect(false," + q("Le PC FLIXORA ne répond pas pour le moment. Vérifie qu'il est allumé avec FLIXORA Server ouvert, puis réessaie.") + ")");
            } }).start();
        }

        /** teste et enregistre le PC, répond à onConnect(ok, message) */
        @JavascriptInterface
        public void connect(final String host, final String code) {
            new Thread(new Runnable() { public void run() {
                String h = host.trim();
                if (!h.contains(":")) h = h + ":8787";
                try {
                    JSONObject o = Net.getJson(Store.url(h) + "/api/ping", code.trim(), 4000);
                    if (!o.optBoolean("ok")) {
                        js("onConnect(false," + q("Mauvais code. Regarde le code affiché sur le PC.") + ")");
                        return;
                    }
                    Store.setServer(MainActivity.this, h, code.trim());
                    Store.setHosts(MainActivity.this, o.optJSONArray("hosts"));
                    Store.prefs(MainActivity.this).edit().putString("pcName", o.optString("name")).apply();
                    js("onConnect(true," + q("Relié à " + o.optString("name")) + ")");
                    sync();
                } catch (Exception e) {
                    js("onConnect(false," + q("PC introuvable. Vérifie que le programme FLIXORA est ouvert sur le PC et que tu es sur le même Wi-Fi.") + ")");
                }
            } }).start();
        }

        // ------------------------------------------------ envoyer vers le PC
        @JavascriptInterface
        public void pickVideos() {
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("video/*");
                i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
                try { startActivityForResult(i, PICK_VIDEOS); }
                catch (Exception e) { toast("Impossible d'ouvrir tes fichiers"); }
            } });
        }

        // ------------------------------------------------ gérer la bibliothèque (seulement le propriétaire)
        /** destinations : ton PC, tes clés USB → onDests(json) */
        @JavascriptInterface
        public void manageDests() {
            new Thread(new Runnable() { public void run() {
                try {
                    JSONObject r = Net.getJson(Store.baseUrl(MainActivity.this) + "/api/manage/dests", Store.code(MainActivity.this), 6000);
                    js("window.onDests && onDests(" + q(r.toString()) + ")");
                } catch (Exception e) { js("window.onDests && onDests(null)"); }
            } }).start();
        }

        /** créer un dossier, renommer… → onManage(id, réponse) */
        @JavascriptInterface
        public void managePost(final String what, final String json, final String id) {
            new Thread(new Runnable() { public void run() {
                String res;
                try {
                    java.net.HttpURLConnection con = Net.open(Store.baseUrl(MainActivity.this) + "/api/manage/" + what,
                            Store.code(MainActivity.this), 8000, 60000);
                    byte[] b = json.getBytes("UTF-8");
                    con.setRequestMethod("POST");
                    con.setDoOutput(true);
                    con.setRequestProperty("Content-Type", "application/json");
                    con.setFixedLengthStreamingMode(b.length);
                    con.getOutputStream().write(b);
                    int st = con.getResponseCode();
                    InputStream rs = st >= 400 ? con.getErrorStream() : con.getInputStream();
                    java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
                    byte[] buf = new byte[4096];
                    int n;
                    if (rs != null) { while ((n = rs.read(buf)) > 0) bo.write(buf, 0, n); rs.close(); }
                    res = bo.size() > 0 ? bo.toString("UTF-8") : "{}";
                    if (st < 400) SyncService.start(MainActivity.this);
                } catch (Exception e) { res = "{\"error\":\"PC injoignable\"}"; }
                js("window.onManage && onManage(" + q(id) + "," + q(res) + ")");
            } }).start();
        }

        /** choisir une image sur le téléphone : elle devient l'affiche du film ou de la série sur le PC */
        @JavascriptInterface
        public void pickPoster(final String itemId) {
            posterFor = itemId;
            ui.post(new Runnable() { public void run() {
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("image/*");
                try { startActivityForResult(Intent.createChooser(i, "Choisir l'image"), PICK_POSTER); }
                catch (Exception e) { toast("Impossible d'ouvrir tes images"); }
            } });
        }

        /** jobs : [{uri, name, folder, size}] */
        @JavascriptInterface
        public void upload(String jobs) {
            try { UploadService.start(MainActivity.this, new JSONArray(jobs)); }
            catch (Exception e) { toast("Envoi impossible"); }
        }

        @JavascriptInterface
        public void stopUpload() { UploadService.stopAsked = true; }

        @JavascriptInterface
        public String uploadStatus() {
            try {
                return new JSONObject().put("running", UploadService.running).put("title", UploadService.title)
                        .put("message", UploadService.message).put("done", UploadService.done)
                        .put("total", UploadService.total).put("index", UploadService.index)
                        .put("count", UploadService.count).toString();
            } catch (Exception e) { return "{}"; }
        }

        // ------------------------------------------------ mises à jour
        @JavascriptInterface
        public String appVersion() { return "1.0." + Updater.currentBuild(MainActivity.this); }

        /** répond à onUpdate(info ou null) */
        @JavascriptInterface
        public boolean updateSilent() { return Updater.silentOk(MainActivity.this); }

        @JavascriptInterface
        public void checkUpdate() {
            new Thread(new Runnable() { public void run() {
                String r = "null";
                try { JSONObject o = Updater.check(MainActivity.this); if (o != null) r = o.toString(); } catch (Exception ignored) { }
                js("onUpdate(" + r + ")");
            } }).start();
        }

        @JavascriptInterface
        public void installUpdate(final String url) {
            ui.post(new Runnable() { public void run() {
                if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                    toast("Autorise FLIXORA à installer des applis, puis reviens et réappuie sur « Mettre à jour »");
                    startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                            android.net.Uri.parse("package:" + getPackageName())));
                    return;
                }
                Updater.downloadAndInstall(MainActivity.this, url);
            } });
        }

        @JavascriptInterface
        public void updateNow() {
            if (Build.VERSION.SDK_INT >= 26 && !Updater.silentOk(MainActivity.this) && !getPackageManager().canRequestPackageInstalls()) {
                ui.post(new Runnable() { public void run() {
                    toast("Autorise FLIXORA à installer des applis, puis reviens et réappuie sur « Mise à jour »");
                    startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                            android.net.Uri.parse("package:" + getPackageName())));
                } });
                return;
            }
            Updater.updateNow(MainActivity.this, new Updater.Cb() {
                public void state(String st, String txt) { js("onUpdNow(" + q(st) + "," + q(txt) + ")"); }
            });
        }

        @JavascriptInterface
        public String updateStatus() {
            try {
                return new JSONObject().put("downloading", Updater.downloading).put("done", Updater.done)
                        .put("total", Updater.total).put("error", Updater.error).toString();
            } catch (Exception e) { return "{}"; }
        }

        // ------------------------------------------------ tickets, calendrier, boutique
        @JavascriptInterface
        public String getData() { return Store.prefs(MainActivity.this).getString("fun", "{}"); }

        /** true une seule fois après que FLIXORA PC a changé le nombre de tickets */
        @JavascriptInterface
        public boolean ticketsChanged() {
            boolean b = Store.prefs(MainActivity.this).getBoolean("tickets_new", false);
            if (b) Store.prefs(MainActivity.this).edit().putBoolean("tickets_new", false).apply();
            return b;
        }

        @JavascriptInterface
        public void setData(String json) { Store.prefs(MainActivity.this).edit().putString("fun", json).apply(); }

        // ------------------------------------------------ Tailscale (regarder hors de chez soi)
        @JavascriptInterface
        public boolean hasTailscale() {
            try { getPackageManager().getPackageInfo("com.tailscale.ipn", 0); return true; }
            catch (Exception e) { return false; }
        }

        @JavascriptInterface
        public void openTailscale() {
            ui.post(new Runnable() { public void run() {
                Intent launch = getPackageManager().getLaunchIntentForPackage("com.tailscale.ipn");
                try {
                    if (launch != null) startActivity(launch);
                    else startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("market://details?id=com.tailscale.ipn")));
                } catch (Exception e) {
                    startActivity(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://play.google.com/store/apps/details?id=com.tailscale.ipn")));
                }
            } });
        }

        // ------------------------------------------------ allumer le PC à distance
        @JavascriptInterface
        public boolean canWake() { return !Store.prefs(MainActivity.this).getString("wakeMac", "").isEmpty(); }

        @JavascriptInterface
        public boolean isRelay() { return Store.prefs(MainActivity.this).getBoolean("relay", false); }

        @JavascriptInterface
        public String relayInfo() {
            try {
                return new JSONObject().put("on", isRelay()).put("running", RelayService.running)
                        .put("ip", Net.tailscaleIp()).put("last", RelayService.last)
                        .put("known", Store.prefs(MainActivity.this).getString("relayHost", "")).toString();
            } catch (Exception e) { return "{}"; }
        }

        @JavascriptInterface
        public void setRelay(boolean on) {
            Store.prefs(MainActivity.this).edit().putBoolean("relay", on).apply();
            if (on) { RelayService.start(MainActivity.this); sync(); }
            else RelayService.stop(MainActivity.this);
        }

        /** répond à onWake(état, message) : "send", "wait", "ok", "fail" */
        @JavascriptInterface
        public void wakePc() {
            new Thread(new Runnable() { public void run() {
                Context c = MainActivity.this;
                String mac = Store.prefs(c).getString("wakeMac", ""), bc = Store.prefs(c).getString("wakeBcast", "");
                String relay = Store.prefs(c).getString("relayHost", ""), code = Store.code(c);
                js("onWake('send'," + q("Envoi du signal de réveil…") + ")");
                Net.wakeOnLan(mac, bc);                       // si on est à la maison
                boolean viaRelay = false;
                if (!relay.isEmpty()) {
                    try { Net.getJson("http://" + relay + "/wake", code, 6000); viaRelay = true; } catch (Exception ignored) { }
                }
                js("onWake('wait'," + q(viaRelay ? "Le téléphone relais a allumé ton PC. Démarrage…" : "Signal envoyé. Démarrage du PC…") + ")");
                long end = System.currentTimeMillis() + 180000;
                while (System.currentTimeMillis() < end) {
                    for (String h : Store.hosts(c)) {
                        try {
                            if (Net.getJson(Store.url(h) + "/api/ping", code, 2500).optBoolean("ok")) {
                                Store.setServer(c, h, code);
                                js("onWake('ok'," + q("Ton PC est allumé !") + ")");
                                sync();
                                return;
                            }
                        } catch (Exception ignored) { }
                    }
                    try { Thread.sleep(4000); } catch (InterruptedException e) { return; }
                }
                js("onWake('fail'," + q(relay.isEmpty() && !viaRelay
                        ? "Le PC ne répond pas. Depuis l'extérieur, il faut le téléphone relais à la maison."
                        : "Le PC ne s'est pas allumé. Vérifie le réglage « Wake on LAN » dans le BIOS.") + ")");
            } }).start();
        }

        // ------------------------------------------------ ma liste
        @JavascriptInterface
        public String getMyList() { return Store.prefs(MainActivity.this).getString("myList", "[]"); }

        @JavascriptInterface
        public void setMyList(String json) {
            Store.prefs(MainActivity.this).edit().putString("myList", json).putBoolean("myList_dirty", true).apply();
            // envoyée tout de suite au compte : elle apparaît aussi sur le PC
            new Thread(new Runnable() { public void run() {
                String base = Store.baseUrl(MainActivity.this);
                if (!base.isEmpty()) Store.syncMyList(MainActivity.this, base, Store.code(MainActivity.this));
            } }).start();
        }

        @JavascriptInterface
        public boolean isMetered() { return Store.metered(MainActivity.this); }

        @JavascriptInterface
        public String storage() {
            try {
                File dir = Store.mediaDir(MainActivity.this);
                StatFs fs = new StatFs(dir.getPath());
                JSONObject o = new JSONObject();
                o.put("used", Store.dirSize(dir));
                o.put("free", fs.getAvailableBytes());
                return o.toString();
            } catch (Exception e) { return "{}"; }
        }

        @JavascriptInterface
        public void deleteAll() {
            Store.deleteRecursive(Store.mediaDir(MainActivity.this));
            JSONObject cat = Store.catalog(MainActivity.this);
            try {
                JSONArray items = cat.optJSONArray("items");
                if (items != null) for (int i = 0; i < items.length(); i++)
                    Store.setIgnored(MainActivity.this, items.getJSONObject(i).optString("id"), true);
            } catch (Exception ignored) { }
        }

        @JavascriptInterface
        public void toast(final String msg) {
            ui.post(new Runnable() { public void run() {
                Toast.makeText(MainActivity.this, msg, Toast.LENGTH_SHORT).show();
            } });
        }
    }
}
