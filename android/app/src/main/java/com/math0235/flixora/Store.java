package com.math0235.flixora;

import android.content.Context;
import android.os.Build;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.ByteArrayOutputStream;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Tout ce qui est gardé sur le téléphone : réglages, catalogue, progression. */
public class Store {

    static volatile Context app;

    static SharedPreferences prefs(Context c) {
        if (app == null && c != null) app = c.getApplicationContext();
        return c.getSharedPreferences("flixora", Context.MODE_PRIVATE);
    }

    /** identifiant Discord du compte connecté sur ce téléphone ("" si personne) */
    /** adresse complète d'un PC : « 192.168.1.20:8787 » → http://… ; l'adresse Internet (https://….ts.net) telle quelle */
    static String url(String h) {
        if (h == null) return "";
        return h.startsWith("http://") || h.startsWith("https://") ? h.replaceAll("/+$", "") : "http://" + h;
    }

    static String account() {
        Context c = app;
        return c == null ? "" : c.getSharedPreferences("flixora", Context.MODE_PRIVATE).getString("acc_id", "");
    }

    static String accountKey() {
        Context c = app;
        return c == null ? "" : c.getSharedPreferences("flixora", Context.MODE_PRIVATE).getString("acc_key", "");
    }

    static String accountName() {
        Context c = app;
        return c == null ? "" : c.getSharedPreferences("flixora", Context.MODE_PRIVATE).getString("acc_name", "");
    }

    /** un autre compte Discord se connecte sur ce téléphone : on repart de zéro pour lui
     *  (sa progression, sa liste et ses tickets reviennent depuis le PC) */
    /** les téléphones déjà connectés à Discord avant les comptes : on garde tout */
    static void migrateAccount(Context c) {
        SharedPreferences p = prefs(c);
        if (!p.getString("acc_id", "").isEmpty()) return;
        try {
            JSONObject d = new JSONObject(p.getString("discord", "{}"));
            if (!d.optString("id").isEmpty()) p.edit().putString("acc_id", d.optString("id")).putString("acc_name", d.optString("name")).apply();
        } catch (Exception ignored) { }
    }

    static void switchAccount(Context c, String id, String name) {
        SharedPreferences p = prefs(c);
        String old = p.getString("acc_id", "");
        SharedPreferences.Editor e = p.edit().putString("acc_id", id).putString("acc_name", name).remove("acc_key");
        if (!old.isEmpty() && !old.equals(id)) {
            progressPrefs(c).edit().clear().apply();
            e.putString("myList", "[]").putString("fun", "{}").remove("tickets_cmd");
        }
        e.apply();
    }

    static SharedPreferences progressPrefs(Context c) {
        return c.getSharedPreferences("flixora_progress", Context.MODE_PRIVATE);
    }

    // ---------------------------------------------------------------- réglages
    static String host(Context c) { return prefs(c).getString("host", ""); }
    static String code(Context c) { return prefs(c).getString("code", ""); }
    /** copier tout seul les films sur le téléphone : NON par défaut (comme Netflix, on télécharge ce qu'on veut avec le bouton) */
    static boolean auto(Context c) { return prefs(c).getBoolean("auto_v2", false); }

    static void setServer(Context c, String host, String code) {
        prefs(c).edit().putString("host", host).putString("code", code).apply();
    }

    /** toutes les adresses connues du PC (Wi-Fi + Tailscale pour regarder de loin) */
    static List<String> hosts(Context c) {
        List<String> out = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(prefs(c).getString("hosts", "[]"));
            for (int i = 0; i < a.length(); i++) out.add(a.getString(i));
        } catch (Exception ignored) { }
        String h = host(c);
        if (!h.isEmpty() && !out.contains(h)) out.add(0, h);
        return out;
    }

    /** toutes les adresses à essayer, plus le nom Tailscale du PC deviné à partir de son nom Windows
     *  (marche même si FLIXORA n'a jamais appris l'adresse Tailscale à la maison) */
    static List<String> searchHosts(Context c) {
        List<String> out = hosts(c);
        String name = prefs(c).getString("pcName", "").toLowerCase(java.util.Locale.ROOT)
                .replaceAll("[^a-z0-9-]+", "-").replaceAll("^-+|-+$", "");
        if (!name.isEmpty() && vpnOn(c)) {
            String g = name + ":8787";
            if (!out.contains(g)) out.add(g);
        }
        // hors de la maison (4G/5G, autre Wi-Fi) : l'adresse Internet d'abord, sinon on perd du temps sur celle de la maison
        final boolean home = onWifi(c);
        final boolean vpn = vpnOn(c);
        java.util.Collections.sort(out, new java.util.Comparator<String>() {
            int rank(String h) {
                boolean web = h.startsWith("https://"), ts = h.startsWith("100.") || h.contains(".ts.net:");
                if (home) return web ? 1 : ts ? 2 : 0;         // maison : Wi-Fi, puis Internet, puis Tailscale
                if (web) return 0;                              // dehors : Internet en premier
                return ts ? (vpn ? 1 : 3) : 2;                  // puis Tailscale s'il est allumé, la maison en dernier
            }
            public int compare(String a, String b) { return rank(a) - rank(b); }
        });
        return out;
    }

    /** Tailscale (ou un autre VPN) est-il allumé sur le téléphone ? */
    static boolean vpnOn(Context c) {
        try {
            android.net.ConnectivityManager cm = (android.net.ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
            for (android.net.Network n : cm.getAllNetworks()) {
                android.net.NetworkCapabilities nc = cm.getNetworkCapabilities(n);
                if (nc != null && nc.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)) return true;
            }
        } catch (Exception ignored) { }
        return false;
    }

    /** message clair quand le PC est introuvable */
    static String notFoundMessage(Context c) {
        boolean web = false;
        for (String h : hosts(c)) if (h.startsWith("https://")) web = true;
        if (web) return "PC injoignable : il est peut-être éteint, ou FLIXORA Server est fermé. Tes téléchargements marchent quand même.";
        if (onWifi(c)) return "PC introuvable : FLIXORA PC est-il ouvert ? (même Wi-Fi, ou Tailscale allumé sur le téléphone)";
        if (!vpnOn(c)) return "Tu n'es pas chez toi : allume Tailscale sur ton téléphone pour joindre ton PC";
        return "PC introuvable de loin : FLIXORA PC doit être ouvert et Tailscale connecté sur le PC";
    }

    static boolean onWifi(Context c) {
        try {
            android.net.ConnectivityManager cm = (android.net.ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
            for (android.net.Network n : cm.getAllNetworks()) {
                android.net.NetworkCapabilities nc = cm.getNetworkCapabilities(n);
                if (nc != null && (nc.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)
                        || nc.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET))) return true;
            }
        } catch (Exception ignored) { }
        return false;
    }

    /** trouve une adresse du PC qui répond (dehors : l'adresse Internet du bot d'abord) et la garde. À appeler hors de l'écran (réseau). */
    static String findWorkingBase(Context c) {
        String code = code(c);
        java.util.List<String> order = searchHosts(c);
        String web = Net.cloudPc();
        if (!web.isEmpty()) { order.remove(web); order.add(onWifi(c) ? Math.min(1, order.size()) : 0, web); }
        for (String h : order) {
            try {
                boolean far = h.startsWith("https") || h.startsWith("100.") || h.contains(".ts.net");
                if (Net.getJson(url(h) + "/api/ping", code, far ? 7000 : 2500).optBoolean("ok")) {
                    setServer(c, h, code);
                    return baseUrl(c);
                }
            } catch (Exception ignored) { }
        }
        return "";
    }

    static void setHosts(Context c, JSONArray a) {
        if (a == null || a.length() == 0) return;
        prefs(c).edit().putString("hosts", a.toString()).apply();
    }

    static boolean hasRemote(Context c) {
        for (String h : hosts(c)) if (h.startsWith("100.") || h.startsWith("https://")) return true;
        return false;
    }

    static boolean metered(Context c) {
        try {
            android.net.ConnectivityManager cm = (android.net.ConnectivityManager) c.getSystemService(Context.CONNECTIVITY_SERVICE);
            return cm.isActiveNetworkMetered();
        } catch (Exception e) { return false; }
    }

    static void setAuto(Context c, boolean v) { prefs(c).edit().putBoolean("auto_v2", v).apply(); }

    static String baseUrl(Context c) {
        String h = host(c);
        if (h.isEmpty()) return "";
        if (!h.contains(":")) h = h + ":8787";
        return url(h);
    }

    /** éléments que l'utilisateur a supprimés du téléphone : on ne les re-télécharge pas tout seul */
    static Set<String> ignored(Context c) {
        return new HashSet<>(prefs(c).getStringSet("ignored", new HashSet<String>()));
    }

    static void setIgnored(Context c, String id, boolean ignore) {
        Set<String> s = ignored(c);
        if (ignore) s.add(id); else s.remove(id);
        prefs(c).edit().putStringSet("ignored", s).apply();
    }

    // ---------------------------------------------------------------- dossiers
    static File mediaDir(Context c) {
        File d = c.getExternalFilesDir("media");
        if (d == null) d = new File(c.getFilesDir(), "media");
        d.mkdirs();
        return d;
    }

    static File imgDir(Context c) {
        File d = new File(c.getFilesDir(), "img");
        d.mkdirs();
        return d;
    }

    static File mediaFile(Context c, String id, String ext) {
        return new File(mediaDir(c), id + "." + ext);
    }

    static File partFile(Context c, String id, String ext) {
        return new File(mediaDir(c), id + "." + ext + ".part");
    }

    /** supprime l'ancienne copie d'une vidéo dont le format a changé sur le PC ; true s'il y en avait une */
    static boolean dropOldVersions(Context c, String id) {
        boolean any = false;
        File[] fs = mediaDir(c).listFiles();
        if (fs == null) return false;
        for (File f : fs) {
            String n = f.getName();
            if (n.startsWith(id + ".") && !n.endsWith(".part")) { any |= f.delete(); }
        }
        return any;
    }

    static File localMedia(Context c, JSONObject entry) {
        File f = mediaFile(c, entry.optString("id"), entry.optString("ext", "mp4"));
        return f.exists() ? f : null;
    }

    static File imageFile(Context c, String id, String version) {
        String v = version.replaceAll("[^A-Za-z0-9]", "");
        return new File(imgDir(c), id + "_" + v + "t720.jpg");     // affiche réduite (720 px) : l'appli défile plus vite
    }

    // ---------------------------------------------------------------- catalogue
    static synchronized JSONObject catalog(Context c) {
        try {
            File f = new File(c.getFilesDir(), "catalog.json");
            if (!f.exists()) return new JSONObject().put("items", new JSONArray());
            return new JSONObject(readText(f));
        } catch (Exception e) {
            try { return new JSONObject().put("items", new JSONArray()); } catch (Exception x) { return new JSONObject(); }
        }
    }

    static synchronized void saveCatalog(Context c, JSONObject cat) {
        try {
            File tmp = new File(c.getFilesDir(), "catalog.json.tmp");
            FileOutputStream out = new FileOutputStream(tmp);
            out.write(cat.toString().getBytes("UTF-8"));
            out.close();
            tmp.renameTo(new File(c.getFilesDir(), "catalog.json"));
        } catch (Exception ignored) { }
    }

    static String readText(File f) throws Exception {
        FileInputStream in = new FileInputStream(f);
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        in.close();
        return bo.toString("UTF-8");
    }

    /**
     * Fusionne le catalogue du PC avec l'ancien : ce qui a été enlevé du PC
     * mais qui est encore sur le téléphone reste visible.
     */
    static JSONObject merge(Context c, JSONObject oldCat, JSONObject newCat) throws Exception {
        JSONArray newItems = newCat.optJSONArray("items");
        if (newItems == null) newItems = new JSONArray();
        Set<String> newIds = new HashSet<>();
        for (int i = 0; i < newItems.length(); i++) newIds.add(newItems.getJSONObject(i).optString("id"));

        JSONArray oldItems = oldCat.optJSONArray("items");
        if (oldItems == null) oldItems = new JSONArray();
        for (int i = 0; i < oldItems.length(); i++) {
            JSONObject old = oldItems.getJSONObject(i);
            String id = old.optString("id");
            if (newIds.contains(id)) {
                if ("serie".equals(old.optString("type"))) {
                    JSONObject fresh = findItem(newItems, id);
                    if (fresh != null) keepLocalEpisodes(c, old, fresh);
                }
                continue;
            }
            if ("film".equals(old.optString("type"))) {
                if (localMedia(c, old) != null) newItems.put(old);
            } else {
                JSONObject copy = new JSONObject(old.toString());
                copy.put("seasons", new JSONArray());
                keepLocalEpisodes(c, old, copy);
                if (copy.getJSONArray("seasons").length() > 0) newItems.put(copy);
            }
        }
        newCat.put("items", newItems);
        return newCat;
    }

    private static void keepLocalEpisodes(Context c, JSONObject oldSerie, JSONObject target) throws Exception {
        JSONArray oldSeasons = oldSerie.optJSONArray("seasons");
        if (oldSeasons == null) return;
        JSONArray seasons = target.optJSONArray("seasons");
        if (seasons == null) { seasons = new JSONArray(); target.put("seasons", seasons); }
        Set<String> present = new HashSet<>();
        for (int s = 0; s < seasons.length(); s++) {
            JSONArray eps = seasons.getJSONObject(s).optJSONArray("episodes");
            if (eps != null) for (int e = 0; e < eps.length(); e++) present.add(eps.getJSONObject(e).optString("id"));
        }
        for (int s = 0; s < oldSeasons.length(); s++) {
            JSONObject os = oldSeasons.getJSONObject(s);
            JSONArray eps = os.optJSONArray("episodes");
            if (eps == null) continue;
            for (int e = 0; e < eps.length(); e++) {
                JSONObject ep = eps.getJSONObject(e);
                if (present.contains(ep.optString("id")) || localMedia(c, ep) == null) continue;
                JSONObject season = null;
                for (int k = 0; k < seasons.length(); k++) {
                    if (seasons.getJSONObject(k).optInt("n") == os.optInt("n")) { season = seasons.getJSONObject(k); break; }
                }
                if (season == null) {
                    season = new JSONObject().put("n", os.optInt("n")).put("name", os.optString("name"))
                            .put("episodes", new JSONArray());
                    seasons.put(season);
                }
                season.getJSONArray("episodes").put(ep);
            }
        }
    }

    static JSONObject findItem(JSONArray items, String id) throws Exception {
        for (int i = 0; i < items.length(); i++) {
            JSONObject it = items.getJSONObject(i);
            if (id.equals(it.optString("id"))) return it;
        }
        return null;
    }

    /** Toutes les vidéos (films + épisodes) dans l'ordre. Chaque entrée : {entry, item} */
    static List<JSONObject[]> allVideos(JSONObject cat) {
        List<JSONObject[]> out = new ArrayList<>();
        JSONArray items = cat.optJSONArray("items");
        if (items == null) return out;
        for (int i = 0; i < items.length(); i++) {
            JSONObject it = items.optJSONObject(i);
            if (it == null) continue;
            if ("film".equals(it.optString("type"))) {
                out.add(new JSONObject[]{it, it});
            } else {
                JSONArray seasons = it.optJSONArray("seasons");
                if (seasons == null) continue;
                for (int s = 0; s < seasons.length(); s++) {
                    JSONArray eps = seasons.optJSONObject(s).optJSONArray("episodes");
                    if (eps == null) continue;
                    for (int e = 0; e < eps.length(); e++) out.add(new JSONObject[]{eps.optJSONObject(e), it});
                }
            }
        }
        return out;
    }

    /** {entry, item, saison} pour un id de film ou d'épisode */
    static JSONObject[] findVideo(JSONObject cat, String id) {
        JSONArray items = cat.optJSONArray("items");
        if (items == null) return null;
        for (int i = 0; i < items.length(); i++) {
            JSONObject it = items.optJSONObject(i);
            if (it == null) continue;
            if (id.equals(it.optString("id")) && "film".equals(it.optString("type"))) return new JSONObject[]{it, it, null};
            JSONArray seasons = it.optJSONArray("seasons");
            if (seasons == null) continue;
            for (int s = 0; s < seasons.length(); s++) {
                JSONObject season = seasons.optJSONObject(s);
                JSONArray eps = season.optJSONArray("episodes");
                if (eps == null) continue;
                for (int e = 0; e < eps.length(); e++) {
                    if (id.equals(eps.optJSONObject(e).optString("id"))) return new JSONObject[]{eps.optJSONObject(e), it, season};
                }
            }
        }
        return null;
    }

    /** épisode suivant dans la série (saison suivante comprise), ou null */
    static JSONObject nextEpisode(JSONObject cat, String id) {
        JSONObject[] found = findVideo(cat, id);
        if (found == null || found[2] == null) return null;
        JSONArray seasons = found[1].optJSONArray("seasons");
        boolean take = false;
        for (int s = 0; s < seasons.length(); s++) {
            JSONArray eps = seasons.optJSONObject(s).optJSONArray("episodes");
            if (eps == null) continue;
            for (int e = 0; e < eps.length(); e++) {
                JSONObject ep = eps.optJSONObject(e);
                if (take) return ep;
                if (id.equals(ep.optString("id"))) take = true;
            }
        }
        return null;
    }

    // ---------------------------------------------------------------- progression
    static void saveProgress(Context c, String id, String itemId, long pos, long dur) {
        try {
            boolean watched = dur > 0 && pos >= dur * 0.93;
            JSONObject o = new JSONObject();
            o.put("p", watched ? 0 : pos);
            o.put("d", dur);
            o.put("t", System.currentTimeMillis());
            o.put("w", watched);
            o.put("s", itemId);
            progressPrefs(c).edit().putString(id, o.toString()).apply();
        } catch (Exception ignored) { }
    }

    /** film déjà regardé jusqu'au bout ? */
    static boolean watched(Context c, String id) {
        try {
            String s = progressPrefs(c).getString(id, null);
            return s != null && new JSONObject(s).optBoolean("w");
        } catch (Exception e) { return false; }
    }

    static long savedPosition(Context c, String id) {
        try {
            String s = progressPrefs(c).getString(id, null);
            if (s == null) return 0;
            JSONObject o = new JSONObject(s);
            if (o.optBoolean("w")) return 0;
            return o.optLong("p");
        } catch (Exception e) { return 0; }
    }

    static JSONObject allProgress(Context c) {
        JSONObject out = new JSONObject();
        for (Map.Entry<String, ?> e : progressPrefs(c).getAll().entrySet()) {
            try { out.put(e.getKey(), new JSONObject(String.valueOf(e.getValue()))); } catch (Exception ignored) { }
        }
        return out;
    }

    /**
     * Fusionne la progression du téléphone et celle du PC (la plus récente gagne),
     * puis renvoie le résultat au PC. Pareil pour « Ma liste ».
     */
    static void syncWithPc(Context c, String base, String code) {
        upgradeKey(c, base, code);
        code = code(c);
        try {
            Object remote = Net.getAny(base + "/api/store/progress", code, 4000);
            JSONObject pc = remote instanceof JSONObject ? (JSONObject) remote : new JSONObject();
            JSONObject mine = allProgress(c);
            SharedPreferences.Editor ed = progressPrefs(c).edit();
            Iterator<String> it = pc.keys();
            while (it.hasNext()) {
                String k = it.next();
                JSONObject r = pc.optJSONObject(k);
                JSONObject l = mine.optJSONObject(k);
                if (r != null && (l == null || r.optLong("t") > l.optLong("t"))) {
                    ed.putString(k, r.toString());
                    mine.put(k, r);
                }
            }
            ed.apply();
            Net.postJson(base + "/api/store/progress", code, mine.toString(), 6000);
        } catch (Exception ignored) { }
        try {
            // tickets, achats de la boutique : sauvegardés sur le PC pour chaque compte
            String fun = prefs(c).getString("fun", "{}");
            if (fun.equals("{}") || fun.isEmpty()) {
                Object remote = Net.getAny(base + "/api/store/fun", code, 4000);
                if (remote instanceof JSONObject && ((JSONObject) remote).length() > 0)
                    prefs(c).edit().putString("fun", remote.toString()).apply();
            } else {
                Net.postJson(base + "/api/store/fun", code, fun, 6000);
            }
        } catch (Exception ignored) { }
        syncMyList(c, base, code);
    }

    /** téléphone relié avec l'ancien code à 4 chiffres : à la maison, le PC lui donne sa propre clé longue,
     *  la seule acceptée par Internet (pour regarder à l'école, chez un pote…) */
    static void upgradeKey(Context c, String base, String code) {
        if (code == null || code.length() > 8 || base.startsWith("https://")) return;
        try {
            java.net.HttpURLConnection con = Net.open(base + "/api/ping", code, 5000);
            con.setRequestProperty("X-Want-Key", "1");
            con.setRequestProperty("X-Phone", Build.MANUFACTURER + " " + Build.MODEL);
            java.io.InputStream in = con.getInputStream();
            java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
            byte[] buf = new byte[4096]; int n;
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            in.close();
            JSONObject o = new JSONObject(new String(bo.toByteArray(), "UTF-8"));
            String key = o.optString("key");
            if (o.optBoolean("ok") && key.length() > 16) prefs(c).edit().putString("code", key).apply();
        } catch (Exception ignored) { }
    }

    /** « Ma liste » : changée sur ce téléphone → on l'envoie ; sinon on prend celle du compte (téléphone, PC…) */
    static void syncMyList(Context c, String base, String code) {
        try {
            SharedPreferences p = prefs(c);
            boolean dirty = p.getBoolean("myList_dirty", false);
            if (!p.getBoolean("myList_synced", false)) {
                // 1re fois : on réunit les deux listes, sans rien perdre
                Object remote = Net.getAny(base + "/api/store/mylist", code, 4000);
                JSONArray pcList = remote instanceof JSONArray ? (JSONArray) remote : new JSONArray();
                JSONArray mine = new JSONArray(p.getString("myList", "[]"));
                Set<String> seen = new HashSet<>();
                JSONArray out = new JSONArray();
                for (int i = 0; i < mine.length(); i++) if (seen.add(mine.optString(i))) out.put(mine.optString(i));
                for (int i = 0; i < pcList.length(); i++) if (seen.add(pcList.optString(i))) out.put(pcList.optString(i));
                Net.postJson(base + "/api/store/mylist", code, out.toString(), 6000);
                p.edit().putString("myList", out.toString()).putBoolean("myList_synced", true).putBoolean("myList_dirty", false).apply();
            } else if (dirty) {
                Net.postJson(base + "/api/store/mylist", code, p.getString("myList", "[]"), 6000);
                p.edit().putBoolean("myList_dirty", false).apply();
            } else {
                Object remote = Net.getAny(base + "/api/store/mylist", code, 4000);
                if (remote instanceof JSONArray) p.edit().putString("myList", remote.toString()).apply();
            }
        } catch (Exception ignored) { }
    }

    /** au retour dans l'appli : ce qui a été regardé ailleurs avec le même compte (PC, autre téléphone) */
    static void pullFromPcAsync(final Context c, final Runnable done) {
        final String base = baseUrl(c), code = code(c);
        if (base.isEmpty() || account().isEmpty()) return;
        new Thread(new Runnable() { public void run() {
            boolean changed = false;
            try {
                Object remote = Net.getAny(base + "/api/store/progress", code, 3000);
                if (remote instanceof JSONObject) {
                    JSONObject pc = (JSONObject) remote, mine = allProgress(c);
                    SharedPreferences.Editor ed = progressPrefs(c).edit();
                    Iterator<String> it = pc.keys();
                    while (it.hasNext()) {
                        String k = it.next();
                        JSONObject r = pc.optJSONObject(k), l = mine.optJSONObject(k);
                        if (r != null && (l == null || r.optLong("t") > l.optLong("t"))) { ed.putString(k, r.toString()); mine.put(k, r); changed = true; }
                    }
                    ed.apply();
                    // et on envoie tout ce que ce téléphone a regardé (même hors ligne) : le PC l'a aussitôt
                    Net.postJson(base + "/api/store/progress", code, mine.toString(), 6000);
                }
                String before = prefs(c).getString("myList", "[]");
                syncMyList(c, base, code);
                if (!before.equals(prefs(c).getString("myList", "[]"))) changed = true;
            } catch (Exception ignored) { }
            if (changed && done != null) done.run();
        } }).start();
    }

    /** envoie vite la progression au PC (sans bloquer), si on le joint */
    static void pushProgressAsync(final Context c) {
        final String base = baseUrl(c), code = code(c);
        if (base.isEmpty()) return;
        new Thread(new Runnable() { public void run() {
            try {
                Object remote = Net.getAny(base + "/api/store/progress", code, 2500);
                JSONObject pc = remote instanceof JSONObject ? (JSONObject) remote : new JSONObject();
                JSONObject mine = allProgress(c);
                Iterator<String> it = mine.keys();
                while (it.hasNext()) {
                    String k = it.next();
                    JSONObject l = mine.optJSONObject(k), r = pc.optJSONObject(k);
                    if (r == null || l.optLong("t") >= r.optLong("t")) pc.put(k, l);
                }
                Net.postJson(base + "/api/store/progress", code, pc.toString(), 4000);
            } catch (Exception ignored) { }
        } }).start();
    }

    static void clearProgress(Context c, String id) {
        progressPrefs(c).edit().remove(id).apply();
    }

    static void deleteRecursive(File f) {
        if (f.isDirectory()) {
            File[] kids = f.listFiles();
            if (kids != null) for (File k : kids) deleteRecursive(k);
        }
        f.delete();
    }

    static long dirSize(File f) {
        if (f.isFile()) return f.length();
        long t = 0;
        File[] kids = f.listFiles();
        if (kids != null) for (File k : kids) t += dirSize(k);
        return t;
    }

    static Iterator<String> keys(JSONObject o) { return o.keys(); }
}
