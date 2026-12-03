package com.math0235.flixora;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.os.Build;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;

/** FLIXORA : installe la nouvelle version directement dans l'appli (pas de fichier, pas de navigateur). */
@CapacitorPlugin(name = "MiseAJour")
public class MiseAJourPlugin extends Plugin {

    private static volatile int progression = -1;

    @PluginMethod
    public void etat(PluginCall call) {
        JSObject r = new JSObject();
        r.put("progression", progression);
        call.resolve(r);
    }

    /** film : plein écran total (barres du téléphone cachées), comme Netflix */
    @PluginMethod
    public void ecran(PluginCall call) {
        MainActivity.pleinEcran(Boolean.TRUE.equals(call.getBoolean("plein", false)));
        call.resolve();
    }

    @PluginMethod
    public void installer(PluginCall call) {
        final String lien = call.getString("url");
        if (lien == null) { call.reject("url manquante"); return; }
        new Thread(() -> {
            try {
                Context c = getContext();
                PackageInstaller pi = c.getPackageManager().getPackageInstaller();
                PackageInstaller.SessionParams p = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
                p.setAppPackageName(c.getPackageName());
                if (Build.VERSION.SDK_INT >= 31) p.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED);
                int id = pi.createSession(p);
                try (PackageInstaller.Session s = pi.openSession(id)) {
                    URL url = new URL(lien);
                    HttpURLConnection con = null;
                    for (int i = 0; i < 6; i++) {           // GitHub redirige vers un autre serveur
                        con = (HttpURLConnection) url.openConnection();
                        con.setInstanceFollowRedirects(false);
                        con.setRequestProperty("User-Agent", "FLIXORA");
                        int code = con.getResponseCode();
                        if (code >= 300 && code < 400) { url = new URL(url, con.getHeaderField("Location")); con.disconnect(); continue; }
                        break;
                    }
                    long total = con.getContentLengthLong(), recu = 0;
                    progression = 0;
                    try (InputStream in = con.getInputStream(); OutputStream out = s.openWrite("flixora.apk", 0, total > 0 ? total : -1)) {
                        byte[] b = new byte[1 << 16];
                        int n;
                        while ((n = in.read(b)) > 0) {
                            out.write(b, 0, n);
                            recu += n;
                            if (total > 0) progression = (int) (recu * 100 / total);
                        }
                        s.fsync(out);
                    }
                    Intent retour = new Intent(c, MiseAJourRecepteur.class);
                    int f = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                    PendingIntent pend = PendingIntent.getBroadcast(c, id, retour, f);
                    progression = 100;
                    s.commit(pend.getIntentSender());
                }
                call.resolve();
            } catch (Exception e) {
                progression = -1;
                call.reject(e.toString());
            }
        }).start();
    }
}
