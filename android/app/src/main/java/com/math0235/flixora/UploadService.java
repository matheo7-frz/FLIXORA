package com.math0235.flixora;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** Envoie des vidéos du téléphone dans le dossier des films du PC. */
public class UploadService extends Service {

    static final String CHANNEL = "flixora_upload";
    static final int NOTIF_ID = 43;

    static volatile boolean running = false;
    static volatile boolean stopAsked = false;
    static volatile String title = "", message = "";
    static volatile long done = 0, total = 0;
    static volatile int index = 0, count = 0, ok = 0;
    static final JSONArray queue = new JSONArray();

    /** jobs : [{uri, name, folder, size}] */
    static void start(Context c, JSONArray jobs) {
        synchronized (queue) {
            for (int i = 0; i < jobs.length(); i++) queue.put(jobs.optJSONObject(i));
        }
        Intent i = new Intent(c, UploadService.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && "STOP".equals(intent.getAction())) { stopAsked = true; return START_NOT_STICKY; }
        foreground("Envoi vers le PC…", 0);
        if (!running) {
            running = true;
            stopAsked = false;
            index = 0; count = 0; ok = 0;
            new Thread(new Runnable() { public void run() { work(); } }, "flixora-upload").start();
        }
        return START_NOT_STICKY;
    }

    private Notification notif(String text, int pct) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            if (nm.getNotificationChannel(CHANNEL) == null)
                nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Envoi vers le PC", NotificationManager.IMPORTANCE_LOW));
            b = new Notification.Builder(this, CHANNEL);
        } else b = new Notification.Builder(this);
        b.setSmallIcon(R.drawable.ic_notif).setContentTitle("FLIXORA → PC").setContentText(text)
                .setOngoing(true).setOnlyAlertOnce(true);
        if (pct >= 0) b.setProgress(100, pct, false);
        return b.build();
    }

    private void foreground(String text, int pct) {
        if (Build.VERSION.SDK_INT >= 29) startForeground(NOTIF_ID, notif(text, pct), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        else startForeground(NOTIF_ID, notif(text, pct));
    }

    private void work() {
        WifiManager.WifiLock wl = null;
        PowerManager.WakeLock wk = null;
        try {
            wl = ((WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE))
                    .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "flixora:up");
            wl.acquire();
            wk = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "flixora:up");
            wk.acquire(6 * 60 * 60 * 1000L);
        } catch (Exception ignored) { }
        try {
            while (!stopAsked) {
                JSONObject job;
                synchronized (queue) {
                    if (queue.length() == 0) break;
                    job = queue.optJSONObject(0);
                    queue.remove(0);
                    count = index + 1 + queue.length();
                }
                index++;
                title = job.optString("name");
                message = "Envoi de « " + title + " »";
                try {
                    String id = send(job);
                    ok++;
                    // déjà sur le téléphone (galerie) : on ne la recopie pas toute seule
                    if (!id.isEmpty()) Store.setIgnored(this, id, true);
                } catch (Exception e) {
                    message = "Envoi raté : " + title + (e.getMessage() != null ? " (" + e.getMessage() + ")" : "");
                    try { Thread.sleep(2500); } catch (InterruptedException ignored) { }
                }
            }
            message = stopAsked ? "Envoi arrêté" : (ok == 1 ? "1 vidéo envoyée sur le PC" : ok + " vidéos envoyées sur le PC");
        } finally {
            running = false;
            synchronized (queue) { if (stopAsked) while (queue.length() > 0) queue.remove(0); }
            try { if (wl != null && wl.isHeld()) wl.release(); } catch (Exception ignored) { }
            try { if (wk != null && wk.isHeld()) wk.release(); } catch (Exception ignored) { }
            if (Build.VERSION.SDK_INT >= 24) stopForeground(STOP_FOREGROUND_REMOVE); else stopForeground(true);
            stopSelf();
            // le PC a relu son dossier : on met le catalogue à jour
            if (ok > 0) try { SyncService.start(this); } catch (Exception ignored) { }
        }
    }

    /** envoi par morceaux de 8 Mo vers ton PC ou ta clé USB : si le Wi-Fi coupe, il reprend où il en était */
    private String sendChunked(JSONObject job) throws Exception {
        Uri uri = Uri.parse(job.optString("uri"));
        long size = job.optLong("size", -1);
        if (size <= 0) throw new Exception("taille inconnue");
        String code = Store.code(this);
        String q = "dest=" + Uri.encode(job.optString("dest", "main")) + "&path=" + Uri.encode(job.optString("path"));
        String base = Store.baseUrl(this) + "/api/manage/up?" + q;
        total = size;
        long have = Net.getJson(base, code, 8000).optLong("have", 0);
        byte[] buf = new byte[8 * 1024 * 1024];
        int fails = 0;
        InputStream in = null;
        long pos = -1;
        try {
            while (have < size) {
                if (stopAsked) throw new Exception("arrêté");
                try {
                    if (in == null || pos != have) {             // (ré)ouvrir le fichier au bon endroit
                        if (in != null) in.close();
                        in = getContentResolver().openInputStream(uri);
                        if (in == null) throw new Exception("fichier illisible");
                        long left = have;
                        while (left > 0) { long k = in.skip(left); if (k <= 0) { if (in.read() < 0) break; k = 1; } left -= k; }
                        pos = have;
                    }
                    int len = 0;
                    while (len < buf.length && pos + len < size) {
                        int r = in.read(buf, len, (int) Math.min(buf.length - len, size - pos - len));
                        if (r < 0) break;
                        len += r;
                    }
                    if (len == 0) throw new Exception("fichier plus court que prévu");
                    HttpURLConnection con = Net.open(base + "&off=" + have + "&total=" + size, code, 8000, 120000);
                    con.setRequestMethod("POST");
                    con.setDoOutput(true);
                    con.setFixedLengthStreamingMode(len);
                    con.setRequestProperty("Content-Type", "application/octet-stream");
                    OutputStream out = con.getOutputStream();
                    out.write(buf, 0, len);
                    out.close();
                    int status = con.getResponseCode();
                    InputStream rs = status >= 400 ? con.getErrorStream() : con.getInputStream();
                    ByteArrayOutputStream bo = new ByteArrayOutputStream();
                    byte[] small = new byte[4096];
                    int n;
                    if (rs != null) { while ((n = rs.read(small)) > 0) bo.write(small, 0, n); rs.close(); }
                    con.disconnect();
                    JSONObject r = new JSONObject(bo.size() > 0 ? bo.toString("UTF-8") : "{}");
                    if (status == 409) { have = r.optLong("have", have); continue; }       // le PC dit où il en est
                    if (status == 403) throw new IllegalStateException("réservé au propriétaire (ton Discord)");
                    if (status >= 400) throw new IllegalStateException(r.optString("error", "erreur du PC"));
                    pos += len;
                    have = r.optLong("have", have + len);
                    done = have;
                    fails = 0;
                    int pct = (int) (have * 100 / size);
                    ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                            .notify(NOTIF_ID, notif(index + "/" + count + " · " + title + " · " + pct + "%", pct));
                    if (r.optBoolean("done")) return r.optString("id");
                } catch (IllegalStateException e) {
                    throw new Exception(e.getMessage());
                } catch (Exception e) {
                    if (stopAsked) throw e;
                    if (++fails > 30) throw new Exception("le PC ne répond plus");
                    message = "Connexion coupée : reprise dans quelques secondes…";
                    try { Thread.sleep(Math.min(30000, 2000L * fails)); } catch (InterruptedException ignored) { }
                    try { have = Net.getJson(base, code, 8000).optLong("have", have); } catch (Exception ignored) { }
                    pos = -1;
                }
            }
        } finally {
            if (in != null) try { in.close(); } catch (Exception ignored) { }
        }
        return "";
    }

    private String send(JSONObject job) throws Exception {
        if (job.has("dest")) return sendChunked(job);
        Uri uri = Uri.parse(job.optString("uri"));
        long size = job.optLong("size", -1);
        String url = Store.baseUrl(this) + "/api/upload?name=" + Uri.encode(job.optString("name"))
                + "&folder=" + Uri.encode(job.optString("folder"));
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setRequestMethod("POST");
        con.setDoOutput(true);
        con.setConnectTimeout(6000);
        con.setReadTimeout(120000);
        con.setRequestProperty("X-Code", Store.code(this));
        con.setRequestProperty("Content-Type", "application/octet-stream");
        if (size >= 0) con.setFixedLengthStreamingMode(size);
        else throw new Exception("taille inconnue");
        done = 0;
        total = size;
        InputStream in = getContentResolver().openInputStream(uri);
        if (in == null) throw new Exception("fichier illisible");
        OutputStream out = con.getOutputStream();
        byte[] buf = new byte[256 * 1024];
        int n;
        long last = 0;
        try {
            while ((n = in.read(buf)) > 0) {
                if (stopAsked) throw new Exception("arrêté");
                out.write(buf, 0, n);
                done += n;
                long now = System.currentTimeMillis();
                if (now - last > 1500) {
                    last = now;
                    int pct = size > 0 ? (int) (done * 100 / size) : 0;
                    ((NotificationManager) getSystemService(NOTIFICATION_SERVICE))
                            .notify(NOTIF_ID, notif(index + "/" + count + " · " + title + " · " + pct + "%", pct));
                }
            }
            out.close();
        } finally {
            in.close();
        }
        int status = con.getResponseCode();
        InputStream rs = status >= 400 ? con.getErrorStream() : con.getInputStream();
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        if (rs != null) { while ((n = rs.read(buf)) > 0) bo.write(buf, 0, n); rs.close(); }
        con.disconnect();
        if (status == 403) throw new Exception("le PC a refusé : relie-le à nouveau");
        if (status >= 400) throw new Exception("erreur du PC");
        return new JSONObject(bo.toString("UTF-8")).optString("id");
    }
}
