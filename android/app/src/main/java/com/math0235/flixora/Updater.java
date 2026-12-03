package com.math0235.flixora;

import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.os.Build;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * Mises à jour de FLIXORA depuis le GitHub de math_0235.
 * Android refuse toute mise à jour qui n'est pas signée avec la même clé secrète
 * que l'appli installée : personne d'autre ne peut se faire passer pour FLIXORA.
 */
public class Updater {

    static final String REPO = "matheo7-frz/FLIXORA";

    static volatile boolean downloading = false;
    static volatile long done = 0, total = 0;
    static volatile String error = "";

    static int currentBuild(Context c) {
        try {
            PackageInfo pi = c.getPackageManager().getPackageInfo(c.getPackageName(), 0);
            return Build.VERSION.SDK_INT >= 28 ? (int) pi.getLongVersionCode() : pi.versionCode;
        } catch (Exception e) { return 0; }
    }

    static HttpURLConnection open(String url) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(8000);
        con.setReadTimeout(30000);
        con.setRequestProperty("User-Agent", "FLIXORA-Android");
        con.setRequestProperty("Accept", "application/vnd.github+json");
        con.setInstanceFollowRedirects(true);
        return con;
    }

    /** {build, name, url, size, notes} si une version plus récente existe, sinon null */
    static String relCache = null;
    static long relAt = 0;

    static JSONObject check(Context c) throws Exception { return check(c, false); }

    /** GitHub limite les questions (60 par heure) : on garde la réponse 100 s, sauf avec le bouton */
    static JSONObject check(Context c, boolean force) throws Exception {
        String body;
        synchronized (Updater.class) {
            if (!force && relCache != null && System.currentTimeMillis() - relAt < 100000) body = relCache;
            else {
                HttpURLConnection con = open("https://api.github.com/repos/" + REPO + "/releases/latest");
                if (con.getResponseCode() != 200) { con.disconnect(); return null; }
                InputStream in = con.getInputStream();
                ByteArrayOutputStream bo = new ByteArrayOutputStream();
                byte[] buf = new byte[16384];
                int n;
                while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
                in.close();
                con.disconnect();
                body = bo.toString("UTF-8");
                relCache = body;
                relAt = System.currentTimeMillis();
            }
        }
        JSONObject rel = new JSONObject(body);
        String tag = rel.optString("tag_name");          // v1.0.12
        int build;
        try { build = Integer.parseInt(tag.substring(tag.lastIndexOf('.') + 1)); } catch (Exception e) { return null; }
        if (build <= currentBuild(c)) return null;
        JSONArray assets = rel.optJSONArray("assets");
        if (assets == null) return null;
        for (int i = 0; i < assets.length(); i++) {
            JSONObject a = assets.getJSONObject(i);
            if (a.optString("name").endsWith(".apk")) {
                return new JSONObject().put("build", build).put("name", "1.0." + build)
                        .put("url", a.optString("browser_download_url")).put("size", a.optLong("size"));
            }
        }
        return null;
    }

    /** true si Android laisse FLIXORA se mettre à jour toute seule, sans rien demander
     *  (Android 12+, et FLIXORA s'est déjà installée elle-même une fois) */
    static boolean silentOk(Context c) {
        if (Build.VERSION.SDK_INT < 31) return false;
        try {
            String inst = c.getPackageManager().getInstallSourceInfo(c.getPackageName()).getInstallingPackageName();
            return c.getPackageName().equals(inst);
        } catch (Exception e) { return false; }
    }

    static File readyFile(Context c, int build) { return new File(c.getCacheDir(), "flixora-maj-" + build + ".apk"); }

    /** télécharge la version o (si ce n'est pas déjà fait) et renvoie le fichier prêt, ou null */
    static File fetchNow(Context c, JSONObject o) throws Exception {
        File f = readyFile(c, o.optInt("build"));
        if (f.exists() && (o.optLong("size") <= 0 || f.length() == o.optLong("size"))) return f;
        File tmp = new File(f.getPath() + ".tmp");
        HttpURLConnection con = open(o.optString("url"));
        con.setRequestProperty("Accept", "application/octet-stream");
        if (con.getResponseCode() != 200) { con.disconnect(); throw new Exception("téléchargement impossible"); }
        done = 0;
        total = con.getContentLength();
        InputStream in = con.getInputStream();
        OutputStream out = new FileOutputStream(tmp);
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) { out.write(buf, 0, n); done += n; }
        out.close();
        in.close();
        con.disconnect();
        if (!tmp.renameTo(f)) throw new Exception("fichier");
        return f;
    }

    /** en arrière-plan : regarde s'il y a une nouvelle version, la télécharge,
     *  puis l'installe tout de suite si FLIXORA n'est pas à l'écran */
    static void prefetch(final Context c) {
        if (downloading) return;
        downloading = true;
        new Thread(new Runnable() { public void run() {
            try {
                JSONObject o = check(c);
                if (o == null) return;
                fetchNow(c, o);
            } catch (Exception ignored) {
            } finally {
                downloading = false;
            }
            if (!MainActivity.visible) installIfReady(c);
        } }).start();
    }

    /** bouton « Mise à jour » : cherche, télécharge et installe tout de suite.
     *  Réponses : cb.state("none"|"dl"|"inst"|"err", texte) */
    interface Cb { void state(String st, String txt); }
    static void updateNow(final Context c, final Cb cb) {
        new Thread(new Runnable() { public void run() {
            try {
                JSONObject o = check(c, true);
                if (o == null) { cb.state("none", "FLIXORA est à jour (1.0." + currentBuild(c) + ")"); return; }
                cb.state("dl", "Téléchargement de FLIXORA " + o.optString("name") + "…");
                while (downloading) Thread.sleep(300);      // un téléchargement en fond est déjà en cours
                downloading = true;
                File f;
                try { f = fetchNow(c, o); } finally { downloading = false; }
                cb.state("inst", silentOk(c) ? "Installation… FLIXORA va redémarrer" : "Installation… confirme sur l'écran d'Android");
                install(c, f);
            } catch (Exception e) {
                cb.state("err", "Mise à jour impossible : " + (e.getMessage() == null ? "pas de réseau ?" : e.getMessage()));
            }
        } }).start();
    }

    /** installe sans rien demander la version déjà téléchargée (quand FLIXORA n'est pas à l'écran) */
    static boolean installIfReady(Context c) {
        if (!silentOk(c) || PlayerActivity.open > 0 || SyncService.running) return false;
        File[] fs = c.getCacheDir().listFiles();
        if (fs == null) return false;
        int cur = currentBuild(c);
        for (File f : fs) {
            String n = f.getName();
            if (!n.startsWith("flixora-maj-") || !n.endsWith(".apk")) continue;
            try {
                int b = Integer.parseInt(n.substring(12, n.length() - 4));
                if (b > cur) { install(c, f); return true; }
                f.delete();
            } catch (Exception ignored) { }
        }
        return false;
    }

    /** télécharge puis demande à Android d'installer (Android vérifie la signature) */
    static void downloadAndInstall(final Context c, final String url) {
        if (downloading) return;
        downloading = true;
        error = "";
        done = 0;
        total = 0;
        new Thread(new Runnable() { public void run() {
            try {
                File f = new File(c.getCacheDir(), "flixora-maj.apk");
                HttpURLConnection con = open(url);
                con.setRequestProperty("Accept", "application/octet-stream");
                if (con.getResponseCode() != 200) throw new Exception("téléchargement impossible");
                total = con.getContentLength();
                InputStream in = con.getInputStream();
                OutputStream out = new FileOutputStream(f);
                byte[] buf = new byte[65536];
                int n;
                while ((n = in.read(buf)) > 0) { out.write(buf, 0, n); done += n; }
                out.close();
                in.close();
                con.disconnect();
                install(c, f);
            } catch (Exception e) {
                error = e.getMessage() == null ? "erreur" : e.getMessage();
            } finally {
                downloading = false;
            }
        } }).start();
    }

    static void install(Context c, File apk) throws Exception {
        PackageInstaller pi = c.getPackageManager().getPackageInstaller();
        PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
        params.setAppPackageName(c.getPackageName());
        if (Build.VERSION.SDK_INT >= 31) params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
        int id = pi.createSession(params);
        PackageInstaller.Session s = pi.openSession(id);
        OutputStream out = s.openWrite("flixora.apk", 0, apk.length());
        InputStream in = new FileInputStream(apk);
        byte[] buf = new byte[65536];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        in.close();
        s.fsync(out);
        out.close();
        Intent i = new Intent(c, InstallReceiver.class);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
        PendingIntent p = PendingIntent.getBroadcast(c, id, i, flags);
        s.commit(p.getIntentSender());
        s.close();
    }

    /** réponse d'Android pendant l'installation */
    public static class InstallReceiver extends BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent intent) {
            int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
            if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
                Intent confirm = intent.getParcelableExtra(Intent.EXTRA_INTENT);
                if (confirm != null) {
                    confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    c.startActivity(confirm);
                }
            } else if (status != PackageInstaller.STATUS_SUCCESS) {
                String msg = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
                error = "installation refusée" + (msg != null ? " (" + msg + ")" : "");
                Toast.makeText(c, "Mise à jour : " + error, Toast.LENGTH_LONG).show();
            }
        }
    }
}
