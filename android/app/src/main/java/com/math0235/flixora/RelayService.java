package com.math0235.flixora;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.ServerSocket;
import java.net.Socket;

/**
 * Mode relais : un vieux téléphone reste à la maison sur le Wi-Fi.
 * Depuis l'extérieur (via Tailscale), ton téléphone lui demande d'allumer le PC,
 * et le relais envoie le signal de réveil (« paquet magique ») sur le réseau de la maison.
 */
public class RelayService extends Service {

    static final int PORT = 8790;
    static final String CHANNEL = "flixora_relay";
    static volatile boolean running = false;
    static volatile String last = "";
    ServerSocket server;
    WifiManager.WifiLock wifiLock;
    PowerManager.WakeLock wake;

    static void start(Context c) {
        Intent i = new Intent(c, RelayService.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }

    static void stop(Context c) {
        c.stopService(new Intent(c, RelayService.class));
    }

    @Override
    public IBinder onBind(Intent intent) { return null; }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            if (nm.getNotificationChannel(CHANNEL) == null)
                nm.createNotificationChannel(new NotificationChannel(CHANNEL, "Relais FLIXORA", NotificationManager.IMPORTANCE_MIN));
            b = new Notification.Builder(this, CHANNEL);
        } else b = new Notification.Builder(this);
        Notification n = b.setSmallIcon(R.drawable.ic_notif).setContentTitle("FLIXORA relais")
                .setContentText("Prêt à allumer ton PC à distance").setOngoing(true).build();
        if (Build.VERSION.SDK_INT >= 29) startForeground(44, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        else startForeground(44, n);
        if (!running) {
            running = true;
            try {
                wifiLock = ((WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE))
                        .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "flixora:relay");
                wifiLock.acquire();
                wake = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "flixora:relay");
                wake.acquire();
            } catch (Exception ignored) { }
            new Thread(new Runnable() { public void run() { serve(); } }, "flixora-relay").start();
        }
        return START_STICKY;
    }

    private void serve() {
        while (running) {
            try {
                server = new ServerSocket(PORT);
                while (running) {
                    final Socket s = server.accept();
                    new Thread(new Runnable() { public void run() { handle(s); } }).start();
                }
            } catch (Exception e) {
                try { Thread.sleep(3000); } catch (InterruptedException ignored) { }
            } finally {
                try { if (server != null) server.close(); } catch (Exception ignored) { }
            }
        }
    }

    private void handle(Socket s) {
        try {
            s.setSoTimeout(5000);
            BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), "UTF-8"));
            String line = in.readLine();
            String code = "";
            String l;
            while ((l = in.readLine()) != null && !l.isEmpty()) {
                if (l.toLowerCase().startsWith("x-code:")) code = l.substring(7).trim();
            }
            String path = line != null && line.split(" ").length > 1 ? line.split(" ")[1] : "/";
            int st = 200;
            String body;
            if (!code.equals(Store.code(this)) || code.isEmpty()) {
                st = 403;
                body = "{\"error\":\"code\"}";
            } else if (path.startsWith("/wake")) {
                boolean ok = Net.wakeOnLan(Store.prefs(this).getString("wakeMac", ""),
                        Store.prefs(this).getString("wakeBcast", "255.255.255.255"));
                last = "Réveil envoyé " + new java.text.SimpleDateFormat("HH:mm", java.util.Locale.FRANCE).format(new java.util.Date());
                body = "{\"ok\":" + ok + "}";
            } else {
                body = "{\"relay\":true}";
            }
            byte[] b = body.getBytes("UTF-8");
            OutputStream out = s.getOutputStream();
            out.write(("HTTP/1.1 " + st + " OK\r\nContent-Type: application/json\r\nContent-Length: " + b.length
                    + "\r\nConnection: close\r\n\r\n").getBytes("UTF-8"));
            out.write(b);
            out.flush();
        } catch (Exception ignored) {
        } finally {
            try { s.close(); } catch (Exception ignored) { }
        }
    }

    @Override
    public void onDestroy() {
        running = false;
        try { if (server != null) server.close(); } catch (Exception ignored) { }
        try { if (wifiLock != null && wifiLock.isHeld()) wifiLock.release(); } catch (Exception ignored) { }
        try { if (wake != null && wake.isHeld()) wake.release(); } catch (Exception ignored) { }
        super.onDestroy();
    }

    /** redémarre le relais quand le téléphone se rallume */
    public static class BootReceiver extends android.content.BroadcastReceiver {
        @Override
        public void onReceive(Context c, Intent i) {
            if (Store.prefs(c).getBoolean("relay", false)) {
                try { start(c); } catch (Exception ignored) { }
            }
        }
    }
}
