package com.math0235.flixora;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;
import android.os.StatFs;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Récupère le catalogue du PC et copie les films / épisodes sur le téléphone,
 * même si on quitte l'appli (notification visible pendant ce temps).
 */
public class SyncService extends Service {

    static final String CHANNEL = "flixora_sync";
    static final int NOTIF_ID = 42;

    // état lu par l'interface toutes les secondes
    static volatile boolean running = false;
    static volatile boolean stopAsked = false;
    static volatile String phase = "";       // "connexion", "images", "videos", "fini", "erreur"
    static volatile String message = "";
    static volatile String currentId = "";
    static volatile String currentTitle = "";
    static volatile long curDone = 0, curTotal = 0;
    static volatile int index = 0, count = 0;
    static volatile long lastSync = 0;
    static final Set<String> wanted = new HashSet<>(); // téléchargements demandés à la main

    public static void start(Context c) {
        Intent i = new Intent(c, SyncService.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && "STOP".equals(intent.getAction())) {
            stopAsked = true;
            return START_NOT_STICKY;
        }
        goForeground("Connexion au PC…", 0, 0);
        if (!running) {
            running = true;
            stopAsked = false;
            new Thread(new Runnable() { public void run() { work(); } }, "flixora-sync").start();
        }
        return START_NOT_STICKY;
    }

    /** « Bientôt sur FLIXORA » : une notification par nouvelle annonce publiée dans FLIXORA Server */
    static void notifyAnnounces(Context c, JSONArray ann) {
        if (ann == null || ann.length() == 0) return;
        try {
            java.util.Set<String> seen = new java.util.HashSet<>(Store.prefs(c).getStringSet("ann_seen", new java.util.HashSet<String>()));
            boolean first = !Store.prefs(c).getBoolean("ann_init", false);
            NotificationManager nm = (NotificationManager) c.getSystemService(NOTIFICATION_SERVICE);
            if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel("annonces") == null)
                nm.createNotificationChannel(new NotificationChannel("annonces", "Bientôt sur FLIXORA", NotificationManager.IMPORTANCE_DEFAULT));
            for (int i = 0; i < ann.length(); i++) {
                JSONObject a = ann.optJSONObject(i);
                if (a == null) continue;
                String id = a.optString("id");
                if (id.isEmpty() || seen.contains(id)) continue;
                seen.add(id);
                if (first && i > 2) continue;
                String when = a.optString("date");
                if (when.length() == 10) {
                    String[] p = when.split("-");
                    String[] mois = {"janvier","février","mars","avril","mai","juin","juillet","août","septembre","octobre","novembre","décembre"};
                    try { when = "le " + Integer.parseInt(p[2]) + " " + mois[Integer.parseInt(p[1]) - 1]; } catch (Exception e) { when = "bientôt"; }
                } else when = "bientôt";
                String text = a.optString("kind") + " " + when + (a.optString("msg").isEmpty() ? "" : " · " + a.optString("msg"));
                Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, "annonces") : new Notification.Builder(c);
                Intent open = new Intent(c, MainActivity.class).putExtra("tab", "new");
                PendingIntent pi = PendingIntent.getActivity(c, 10 + i, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
                b.setSmallIcon(R.drawable.ic_notif)
                        .setContentTitle("Bientôt sur FLIXORA : " + a.optString("title"))
                        .setContentText(text)
                        .setStyle(new Notification.BigTextStyle().bigText(text))
                        .setAutoCancel(true)
                        .setContentIntent(pi);
                try { nm.notify(("ann" + id).hashCode(), b.build()); } catch (Exception ignored) { }
            }
            Store.prefs(c).edit().putStringSet("ann_seen", seen).putBoolean("ann_init", true).apply();
        } catch (Exception ignored) { }
    }

    private Notification buildNotif(String text, int max, int progress) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            if (nm.getNotificationChannel(CHANNEL) == null) {
                NotificationChannel ch = new NotificationChannel(CHANNEL, "Copie des films", NotificationManager.IMPORTANCE_LOW);
                nm.createNotificationChannel(ch);
            }
            b = new Notification.Builder(this, CHANNEL);
        } else {
            b = new Notification.Builder(this);
        }
        Intent open = new Intent(this, MainActivity.class);
        PendingIntent pi = PendingIntent.getActivity(this, 0, open, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Intent stop = new Intent(this, SyncService.class).setAction("STOP");
        PendingIntent ps = PendingIntent.getService(this, 1, stop, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        b.setSmallIcon(R.drawable.ic_notif)
                .setContentTitle("FLIXORA")
                .setContentText(text)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setContentIntent(pi)
                .addAction(new Notification.Action.Builder(null, "Arrêter", ps).build());
        if (max > 0) b.setProgress(max, progress, false);
        return b.build();
    }

    private void goForeground(String text, int max, int progress) {
        Notification n = buildNotif(text, max, progress);
        if (Build.VERSION.SDK_INT >= 29) startForeground(NOTIF_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        else startForeground(NOTIF_ID, n);
    }

    private void updateNotif(String text, int max, int progress) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        nm.notify(NOTIF_ID, buildNotif(text, max, progress));
    }

    static volatile boolean retryLater = false;

    private void work() {
        int failed = 0;
        retryLater = false;
        WifiManager.WifiLock wifiLock = null;
        PowerManager.WakeLock wake = null;
        try {
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            wifiLock = wm.createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "flixora:wifi");
            wifiLock.acquire();
            PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
            wake = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "flixora:sync");
            wake.acquire(6 * 60 * 60 * 1000L);
        } catch (Exception ignored) { }

        Context c = this;
        try {
            String base = Store.baseUrl(c);
            String code = Store.code(c);
            if (base.isEmpty()) throw new Exception("Aucun PC relié");
            phase = "connexion";
            message = "Connexion au PC…";
            index = 0; count = 0; currentTitle = ""; currentId = "";
            // pas sur le Wi-Fi de la maison (4G/5G…) : directement l'adresse Internet du PC
            if (!Store.onWifi(c) && base.contains(".trycloudflare.com")) {
                // l'adresse Internet change à chaque démarrage du PC : on prend la dernière connue du bot
                String webNow = Net.cloudPc();
                if (!webNow.isEmpty() && !base.equals(webNow)) { Store.setServer(c, webNow, code); base = Store.baseUrl(c); }
            }
            if (!Store.onWifi(c) && !base.startsWith("https://")) {
                java.util.List<String> order = Store.searchHosts(c);
                if (!order.isEmpty() && order.get(0).startsWith("https://")) {
                    Store.setServer(c, order.get(0), code);
                    base = Store.baseUrl(c);
                }
            }
            JSONObject fresh;
            try {
                fresh = Net.getJson(base + "/api/catalog", code, base.startsWith("https://") ? 9000 : 4000, 45000);
            } catch (Exception e) {
                if ("CODE".equals(e.getMessage())) throw new Exception("Connecte-toi avec Discord : les anciennes clés ne marchent plus");
                // on essaie les autres adresses du PC (Tailscale = de loin), puis on le cherche sur le Wi-Fi
                message = "Recherche du PC…";
                String newHost = null;
                boolean wrongCode = false;
                java.util.List<String> tryHosts = Store.searchHosts(c);
                String webNow = Net.cloudPc();          // adresse Internet actuelle du PC, donnée par le bot Discord
                if (!webNow.isEmpty()) { tryHosts.remove(webNow); tryHosts.add(Store.onWifi(c) ? Math.min(1, tryHosts.size()) : 0, webNow); }
                for (String h : tryHosts) {
                    try {
                        JSONObject ping = Net.getJson(Store.url(h) + "/api/ping", code, h.startsWith("100.") || h.indexOf('.') < 0 || h.contains(".ts.net") || h.startsWith("https") ? 8000 : 4000);
                        if (ping.optBoolean("ok")) { newHost = h; break; }
                        wrongCode = true;          // le PC répond, mais il ne connaît plus ce code
                    } catch (Exception ignored) { }
                }
                String pcName = Store.prefs(c).getString("pcName", "");
                if (newHost == null) for (JSONObject pc : Net.discover(c)) {
                    if (pcName.isEmpty() || pcName.equals(pc.optString("name"))) { newHost = pc.optString("host"); break; }
                }
                if (newHost == null && wrongCode) throw new Exception("Connecte-toi avec Discord : les anciennes clés ne marchent plus");
                if (newHost == null) throw new Exception(Store.notFoundMessage(c));
                Store.setServer(c, newHost, code);
                base = Store.baseUrl(c);
                try {
                    fresh = Net.getJson(base + "/api/catalog?fast=1", code, 6000, 45000);
                } catch (Exception e2) {
                    if ("CODE".equals(e2.getMessage())) throw new Exception("Connecte-toi avec Discord : les anciennes clés ne marchent plus");
                    // le PC répond au ping mais la liste tarde : on réessaie une fois avant d'abandonner
                    try { fresh = Net.getJson(base + "/api/catalog?fast=1", code, 6000, 60000); }
                    catch (Exception e3) { throw new Exception(Store.notFoundMessage(c)); }
                }
            }
            Store.setHosts(c, fresh.optJSONArray("hosts"));
            JSONObject wk = fresh.optJSONObject("wake");
            if (wk != null) Store.prefs(c).edit().putString("wakeMac", wk.optString("mac"))
                    .putString("wakeBcast", wk.optString("bcast")).apply();
            if (fresh.has("relay")) Store.prefs(c).edit().putString("relayHost", fresh.optString("relay")).apply();
            if (Store.prefs(c).getBoolean("relay", false)) {
                String ts = Net.tailscaleIp();
                if (!ts.isEmpty()) {
                    try { Net.postJson(base + "/api/relay", code, "{\"host\":\"" + ts + ":" + RelayService.PORT + "\"}", 4000); }
                    catch (Exception ignored) { }
                }
            }
            // de retour à la maison : on repasse sur l'adresse Wi-Fi (plus rapide)
            if (Store.host(c).startsWith("100.")) {
                JSONArray hs = fresh.optJSONArray("hosts");
                String lan = hs != null && hs.length() > 0 ? hs.optString(0) : "";
                if (!lan.isEmpty() && !lan.startsWith("100.")) {
                    try {
                        if (Net.getJson(Store.url(lan) + "/api/ping", code, 1500).optBoolean("ok")) {
                            Store.setServer(c, lan, code);
                            base = Store.baseUrl(c);
                        }
                    } catch (Exception ignored) { }
                }
            }
            JSONObject merged = Store.merge(c, Store.catalog(c), fresh);
            merged.put("pcName", fresh.optString("name"));
            JSONArray ann = fresh.optJSONArray("announces");
            merged.put("announces", ann != null ? ann : new JSONArray());
            notifyAnnounces(c, ann);
            if (fresh.has("owner")) Store.prefs(c).edit().putBoolean("is_owner", fresh.optBoolean("owner")).apply();
            Store.saveCatalog(c, merged);
            // tickets choisis dans FLIXORA PC
            JSONObject tk = fresh.optJSONObject("tickets");
            if (tk != null && tk.optLong("id") != Store.prefs(c).getLong("tickets_cmd", 0)) {
                try {
                    JSONObject fun = new JSONObject(Store.prefs(c).getString("fun", "{}"));
                    fun.put("tickets", Math.max(0, tk.optInt("value")));
                    Store.prefs(c).edit().putString("fun", fun.toString()).putLong("tickets_cmd", tk.optLong("id"))
                            .putBoolean("tickets_new", true).apply();
                } catch (Exception ignored) { }
            }
            lastSync = System.currentTimeMillis();
            Store.prefs(c).edit().putLong("lastSync", lastSync).apply();

            // progression et Ma liste partagées avec l'appli PC
            message = "Synchronisation de ta progression…";
            Store.syncWithPc(c, base, code);

            // téléchargements intelligents : épisode fini -> supprimé, le suivant arrive
            if (Store.prefs(c).getBoolean("smart_v2", false)) smartDownloads(c, merged);

            // ------- images
            phase = "images";
            message = "Affiches…";
            downloadImages(merged, base, code);

            // ------- vidéos
            List<JSONObject[]> todo = new ArrayList<>();
            Set<String> ignored = Store.ignored(c);
            // en données mobiles, seuls les épisodes réparés par le PC se recopient (le reste attend le Wi-Fi)
            boolean auto = Store.auto(c) && !Store.metered(c);
            Set<String> freshIds = new HashSet<>();
            for (JSONObject[] v : Store.allVideos(fresh)) freshIds.add(v[0].optString("id"));
            for (JSONObject[] v : Store.allVideos(merged)) {
                String id = v[0].optString("id");
                if (!freshIds.contains(id)) continue; // plus sur le PC
                File lf = Store.localMedia(c, v[0]);
                boolean replaced = false;
                if (lf == null) replaced = Store.dropOldVersions(c, id);       // ex : .mkv devenu .mp4 (son réparé)
                else {
                    long sz = v[0].optLong("size");
                    if (sz <= 0 || lf.length() == sz) continue;
                    // nouvelle version sur le PC : on la copie à côté, l'ancienne reste lisible
                    // jusqu'à ce que la nouvelle soit complète (puis elle la remplace d'un coup)
                    replaced = true;
                }
                boolean want;
                // un épisode retiré à la main ne revient pas tout seul, même si la série entière avait été demandée
                synchronized (wanted) { want = replaced || wanted.contains(id) || (wanted.contains(v[1].optString("id")) && !ignored.contains(id)); }
                if (want || (auto && !ignored.contains(id) && !ignored.contains(v[1].optString("id")))) todo.add(v);
            }
            prioritize(c, merged, todo);
            phase = "videos";
            count = todo.size();
            for (int i = 0; i < todo.size() && !stopAsked; i++) {
                JSONObject entry = todo.get(i)[0];
                JSONObject item = todo.get(i)[1];
                index = i + 1;
                currentId = entry.optString("id");
                currentTitle = labelFor(entry, item);
                long size = entry.optLong("size");
                File dir = Store.mediaDir(c);
                long free = new StatFs(dir.getPath()).getAvailableBytes();
                File part = Store.partFile(c, currentId, entry.optString("ext", "mp4"));
                long need = size - (part.exists() ? part.length() : 0);
                if (need > free - 200L * 1024 * 1024) {
                    message = "Plus assez de place sur le téléphone pour « " + currentTitle + " »";
                    continue;
                }
                message = "Copie de « " + currentTitle + " »";
                curDone = part.exists() ? part.length() : 0;
                curTotal = size;
                final String label = currentTitle;
                final int fi = i;
                final int fcount = todo.size();
                boolean ok = false;
                // coupure de réseau, PC qui change d'adresse… : jusqu'à 6 essais, de plus en plus espacés,
                // et le fichier reprend là où il s'était arrêté (jamais depuis le début)
                for (int attempt = 0; attempt < 6 && !ok && !stopAsked; attempt++) {
                    if (attempt == 2 || attempt == 4) {
                        try {
                            String webNow = Net.cloudPc();
                            if (!Store.onWifi(c) && !webNow.isEmpty() && !webNow.equals(base)) { Store.setServer(c, webNow, code); base = Store.baseUrl(c); }
                            else for (String h : Store.searchHosts(c)) {
                                try { if (Net.getJson(Store.url(h) + "/api/ping", code, 4000).optBoolean("ok")) { Store.setServer(c, h, code); base = Store.baseUrl(c); break; } }
                                catch (Exception ignored3) { }
                            }
                        } catch (Exception ignored4) { }
                        message = "Reconnexion au PC… (« " + currentTitle + " »)";
                    }
                    try {
                        ok = Net.download(base + "/media/" + currentId, code, part,
                                Store.mediaFile(c, currentId, entry.optString("ext", "mp4")),
                                new Net.Progress() {
                                    long lastN = 0;
                                    public boolean onProgress(long done, long total) {
                                        curDone = done;
                                        curTotal = total;
                                        long now = System.currentTimeMillis();
                                        if (now - lastN > 1500) {
                                            lastN = now;
                                            int pct = total > 0 ? (int) (done * 100 / total) : 0;
                                            updateNotif((fi + 1) + "/" + fcount + " · " + label + " · " + pct + "%", 100, pct);
                                        }
                                        return !stopAsked;
                                    }
                                }, size);
                    } catch (Exception e) {
                        try { Thread.sleep(Math.min(20000, 2000L << attempt)); } catch (InterruptedException ignored2) { }
                    }
                }
                if (ok) synchronized (wanted) { wanted.remove(currentId); }
                else if (!stopAsked) failed++;
            }
            // la série entière est sur le téléphone : on l'oublie de la liste des demandes
            synchronized (wanted) {
                for (JSONObject[] v : Store.allVideos(merged)) {
                    String itemId = v[1].optString("id");
                    if (!wanted.contains(itemId)) continue;
                    boolean all = true;
                    for (JSONObject[] w : Store.allVideos(merged))
                        if (itemId.equals(w[1].optString("id")) && Store.localMedia(c, w[0]) == null && !ignored.contains(w[0].optString("id"))) { all = false; break; }
                    if (all) wanted.remove(itemId);
                }
            }
            phase = "fini";
            currentId = "";
            if (stopAsked) message = "Copie arrêtée";
            retryLater = !stopAsked && failed > 0;
            else if (failed > 0) message = failed + " copie" + (failed > 1 ? "s" : "") + " pas finie" + (failed > 1 ? "s" : "") + " (réseau coupé) : nouvel essai dans 1 minute";
            else if (count == 0) message = Store.metered(c) && Store.auto(c) ? "À jour (les épisodes réparés se copient partout, les nouveautés attendent le Wi-Fi)" : "Tout est à jour";
            else message = "Copie terminée";
        } catch (Exception e) {
            phase = "erreur";
            message = e.getMessage() == null ? "Erreur" : e.getMessage();
        } finally {
            running = false;
            currentId = "";
            try { if (wifiLock != null && wifiLock.isHeld()) wifiLock.release(); } catch (Exception ignored) { }
            try { if (wake != null && wake.isHeld()) wake.release(); } catch (Exception ignored) { }
            if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE); else stopForeground(true);
            stopSelf();
            // des copies n'ont pas pu finir (réseau coupé) : on réessaie tout seul une minute après
            if (retryLater) {
                final Context app = getApplicationContext();
                new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(new Runnable() { public void run() {
                    if (!running) { try { start(app); } catch (Exception ignored) { } }
                } }, 60000);
            }
        }
    }

    private void smartDownloads(Context c, JSONObject cat) {
        JSONObject prog = Store.allProgress(c);
        for (JSONObject[] v : Store.allVideos(cat)) {
            JSONObject e = v[0], it = v[1];
            if (!"serie".equals(it.optString("type"))) continue;
            JSONObject p = prog.optJSONObject(e.optString("id"));
            if (p == null || !p.optBoolean("w")) continue;
            File f = Store.localMedia(c, e);
            if (f == null) continue;
            JSONObject next = Store.nextEpisode(cat, e.optString("id"));
            f.delete();
            Store.setIgnored(c, e.optString("id"), true);
            if (next != null) {
                Store.setIgnored(c, next.optString("id"), false);
                synchronized (wanted) { wanted.add(next.optString("id")); }
            }
        }
    }

    static String labelFor(JSONObject entry, JSONObject item) {
        if ("film".equals(item.optString("type"))) return item.optString("title");
        return item.optString("title") + " · É" + entry.optInt("n") + " " + entry.optString("title");
    }

    private void downloadImages(JSONObject cat, String base, String code) {
        JSONArray items = cat.optJSONArray("items");
        if (items == null) return;
        List<String[]> imgs = new ArrayList<>();
        for (int i = 0; i < items.length(); i++) {
            JSONObject it = items.optJSONObject(i);
            if (it.optString("img").length() > 0) imgs.add(new String[]{it.optString("id"), it.optString("img")});
            JSONArray seasons = it.optJSONArray("seasons");
            if (seasons == null) continue;
            for (int s = 0; s < seasons.length(); s++) {
                JSONObject so = seasons.optJSONObject(s);
                if (so.optString("iid").length() > 0 && so.optString("img").length() > 0)
                    imgs.add(new String[]{so.optString("iid"), so.optString("img")});      // affiche de la saison
                JSONArray eps = so.optJSONArray("episodes");
                if (eps == null) continue;
                for (int e = 0; e < eps.length(); e++) {
                    JSONObject ep = eps.optJSONObject(e);
                    if (ep.optString("img").length() > 0) imgs.add(new String[]{ep.optString("id"), ep.optString("img")});
                }
            }
        }
        for (String[] im : imgs) {
            if (stopAsked) return;
            File f = Store.imageFile(this, im[0], im[1]);
            if (f.exists()) continue;
            try {
                Net.downloadSmall(base + "/img/" + im[0] + "?w=720", code, f);   // réduite par le PC : plus léger, plus rapide
                // supprime les anciennes versions de cette image
                File[] old = Store.imgDir(this).listFiles();
                if (old != null) for (File o : old) {
                    if (o.getName().startsWith(im[0] + "_") && !o.getName().equals(f.getName())) o.delete();
                }
            } catch (Exception ignored) { }
        }
    }

    /** IA des copies : d'abord les prochains épisodes de ce que tu regardes (la série la plus récente en premier),
     *  puis les films commencés, puis le reste dans l'ordre habituel */
    static void prioritize(Context c, JSONObject cat, List<JSONObject[]> todo) {
        try {
            JSONObject prog = Store.allProgress(c);
            final java.util.HashMap<String, Double> score = new java.util.HashMap<>();
            List<JSONObject[]> all = Store.allVideos(cat);
            // pour chaque série : dernier épisode regardé et quand
            java.util.HashMap<String, Integer> lastIdx = new java.util.HashMap<>();
            java.util.HashMap<String, Long> lastT = new java.util.HashMap<>();
            java.util.HashMap<String, Integer> pos = new java.util.HashMap<>();
            java.util.HashMap<String, Integer> counter = new java.util.HashMap<>();
            for (JSONObject[] v : all) {
                String itemId = v[1].optString("id"), id = v[0].optString("id");
                Integer k = counter.get(itemId);
                k = k == null ? 0 : k + 1;
                counter.put(itemId, k);
                pos.put(id, k);
                JSONObject p = prog.optJSONObject(id);
                if (p == null) continue;
                long t = p.optLong("t");
                Long old = lastT.get(itemId);
                if (old == null || t > old) { lastT.put(itemId, t); lastIdx.put(itemId, k); }
            }
            for (JSONObject[] v : todo) {
                String itemId = v[1].optString("id"), id = v[0].optString("id");
                Long t = lastT.get(itemId);
                if (t == null) continue;
                Integer k = pos.get(id), last = lastIdx.get(itemId);
                if (k == null || last == null) continue;
                if ("film".equals(v[1].optString("type"))) { score.put(id, (double) t); continue; }
                int d = k - last;
                if (d >= 0 && d <= 6) score.put(id, t + 1e13 - d * 1e3);   // les 6 prochains épisodes d'abord
                else if (d > 6) score.put(id, (double) t / 1e3);
            }
            if (score.isEmpty()) return;
            java.util.Collections.sort(todo, new java.util.Comparator<JSONObject[]>() {
                public int compare(JSONObject[] a, JSONObject[] b) {
                    Double x = score.get(a[0].optString("id")), y = score.get(b[0].optString("id"));
                    double xa = x == null ? 0 : x, yb = y == null ? 0 : y;
                    return Double.compare(yb, xa);
                }
            });
        } catch (Exception ignored) { }
    }
}
