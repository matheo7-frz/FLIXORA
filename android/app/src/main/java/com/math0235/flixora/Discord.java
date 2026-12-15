package com.math0235.flixora;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.net.Uri;
import android.util.Base64;
import android.webkit.CookieManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Connexion avec Discord (pseudo + photo). FLIXORA ne voit jamais ton mot de passe :
 * tu te connectes sur la page officielle de Discord, qui renvoie juste ton profil public.
 */
public class Discord {

    /** identifiant de l'application Discord de math_0235 (pas secret) */
    static final String CLIENT_ID = "1577735928166748383";
    static final String REDIRECT = "https://flixora.app/discord";

    public interface Done { void done(String json, String error); }

    /** jeton de la dernière connexion (sert à demander l'accès au bot FLIXORA, jamais gardé sur le disque) */
    static volatile String lastToken = "";

    static String info(Context c) { return Store.prefs(c).getString("discord", ""); }

    static void logout(Context c) { Store.prefs(c).edit().remove("discord").remove("dc_tok").remove("dc_prof_t").apply(); }

    /** remet à jour ta photo, ta bannière et ta déco Discord (toutes les 6 h, en arrière-plan) ; cb reçoit le profil */
    static void refresh(final Context c, final boolean force, final Done cb) {
        final String tok = Store.prefs(c).getString("dc_tok", "");
        if (tok.isEmpty() || info(c).isEmpty()) return;
        long last = Store.prefs(c).getLong("dc_prof_t", 0);
        if (!force && System.currentTimeMillis() - last < 6 * 3600 * 1000L) return;
        Store.prefs(c).edit().putLong("dc_prof_t", System.currentTimeMillis()).apply();
        new Thread(new Runnable() { public void run() {
            try {
                String old = new JSONObject(info(c)).optString("id");
                fetch(c, tok, new Done() { public void done(String json, String err) {
                    try { if (json != null && new JSONObject(json).optString("id").equals(old)) cb.done(json, null); } catch (Exception ignored) { }
                } });
            } catch (Exception ignored) { }
        } }).start();
    }

    static void login(final Activity a, final Done cb) {
        if (CLIENT_ID.isEmpty()) {
            cb.done(null, "Connexion Discord pas encore activée (il manque l'identifiant de l'appli Discord)");
            return;
        }
        final Dialog d = new Dialog(a, android.R.style.Theme_Black_NoTitleBar_Fullscreen);
        final WebView w = new WebView(a);
        w.setBackgroundColor(Color.BLACK);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        CookieManager.getInstance().setAcceptCookie(true);
        final boolean[] handled = {false};
        w.setWebViewClient(new WebViewClient() {
            boolean check(String url) {
                if (url == null || !url.startsWith(REDIRECT) || handled[0]) return false;
                handled[0] = true;
                d.dismiss();
                Uri u = Uri.parse(url.replace('#', '?'));
                final String token = u.getQueryParameter("access_token");
                if (token == null) { cb.done(null, "Connexion Discord annulée"); return true; }
                lastToken = token;
                // gardé dans le téléphone (accès « identify » seulement) : sert à remettre ton profil à jour tout seul
                Store.prefs(a).edit().putString("dc_tok", token).putLong("dc_tok_t", System.currentTimeMillis()).apply();
                new Thread(new Runnable() { public void run() { fetch(a, token, cb); } }).start();
                return true;
            }
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return check(r.getUrl().toString()); }
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, String url) { return check(url); }
            @Override
            public void onPageStarted(WebView v, String url, android.graphics.Bitmap f) { check(url); }
        });
        d.setContentView(w);
        d.setOnCancelListener(new android.content.DialogInterface.OnCancelListener() {
            public void onCancel(android.content.DialogInterface x) { if (!handled[0]) { handled[0] = true; cb.done(null, "Connexion Discord annulée"); } }
        });
        d.show();
        w.loadUrl("https://discord.com/oauth2/authorize?client_id=" + CLIENT_ID + "&response_type=token&scope=identify&prompt=none"
                + "&redirect_uri=" + Uri.encode(REDIRECT));
    }

    static byte[] get(String url, String token) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(10000);
        con.setReadTimeout(15000);
        con.setRequestProperty("User-Agent", "FLIXORA (fait par math_0235)");
        if (token != null) con.setRequestProperty("Authorization", "Bearer " + token);
        if (con.getResponseCode() != 200) { con.disconnect(); throw new Exception("Discord a refusé (" + con.getResponseCode() + ")"); }
        InputStream in = con.getInputStream();
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        in.close();
        con.disconnect();
        return bo.toByteArray();
    }

    static void fetch(Context c, String token, Done cb) {
        try {
            JSONObject u = new JSONObject(new String(get("https://discord.com/api/users/@me", token), "UTF-8"));
            String id = u.optString("id"), av = u.optString("avatar", "");
            String name = u.optString("global_name", "");
            if (name.isEmpty() || "null".equals(name)) name = u.optString("username");
            String data = "";
            if (!av.isEmpty() && !"null".equals(av)) {
                // la photo est gardée dans le téléphone : elle s'affiche aussi sans réseau
                boolean anim = av.startsWith("a_");          // photo animée (GIF)
                byte[] img = get("https://cdn.discordapp.com/avatars/" + id + "/" + av + (anim ? ".gif" : ".png") + "?size=256", null);
                data = "data:image/" + (anim ? "gif" : "png") + ";base64," + Base64.encodeToString(img, Base64.NO_WRAP);
            }
            // l'image de fond du profil (bannière) et sa couleur
            String banner = "";
            String bh = u.optString("banner", "");
            if (!bh.isEmpty() && !"null".equals(bh)) {
                try {
                    boolean anim = bh.startsWith("a_");
                    byte[] img = get("https://cdn.discordapp.com/banners/" + id + "/" + bh + (anim ? ".gif" : ".png") + "?size=600", null);
                    banner = "data:image/" + (anim ? "gif" : "png") + ";base64," + Base64.encodeToString(img, Base64.NO_WRAP);
                } catch (Exception ignored) { }
            }
            // décoration d'avatar Discord (le contour autour de la photo), animée
            String deco = "";
            JSONObject dd = u.optJSONObject("avatar_decoration_data");
            if (dd != null && !dd.optString("asset").isEmpty()) {
                try {
                    byte[] img = get("https://cdn.discordapp.com/avatar-decoration-presets/" + dd.optString("asset") + ".png?size=240&passthrough=true", null);
                    deco = "data:image/png;base64," + Base64.encodeToString(img, Base64.NO_WRAP);
                } catch (Exception ignored) { }
            }
            int accent = u.optInt("accent_color", u.optInt("banner_color", -1));
            String color = accent >= 0 ? String.format("#%06x", accent & 0xFFFFFF) : "";
            JSONObject o = new JSONObject().put("id", id).put("name", name).put("avatar", data)
                    .put("banner", banner).put("color", color).put("deco", deco).put("user", u.optString("username"));
            Store.switchAccount(c, id, name);
            Store.prefs(c).edit().putString("discord", o.toString()).apply();
            cb.done(o.toString(), null);
        } catch (Exception e) {
            cb.done(null, "Connexion Discord impossible : " + e.getMessage());
        }
    }
}
