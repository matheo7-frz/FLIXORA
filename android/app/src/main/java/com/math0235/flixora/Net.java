package com.math0235.flixora;

import android.content.Context;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.InterfaceAddress;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Communication avec le programme FLIXORA du PC. */
public class Net {

    public interface Progress {
        /** renvoie false pour arrêter */
        boolean onProgress(long done, long total);
    }

    static HttpURLConnection open(String url, String code, int timeout) throws Exception {
        return open(url, code, timeout, Math.max(timeout, 15000));
    }

    static HttpURLConnection open(String url, String code, int timeout, int readTimeout) throws Exception {
        HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
        con.setConnectTimeout(timeout);
        con.setReadTimeout(readTimeout);
        con.setRequestProperty("X-Code", code);
        String acc = Store.account();
        if (!acc.isEmpty()) {
            con.setRequestProperty("X-Account", acc);
            con.setRequestProperty("X-Account-Name", android.net.Uri.encode(Store.accountName()));
            String key = Store.accountKey();
            if (!key.isEmpty()) con.setRequestProperty("X-Account-Key", key);   // compte e-mail : empreinte du mot de passe
        }
        // le nom du téléphone : FLIXORA PC affiche la liste de tes téléphones reliés
        con.setRequestProperty("X-Phone", (android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL).trim().replaceAll("[^\\x20-\\x7e]", ""));
        return con;
    }

    static JSONObject getJson(String url, String code, int timeout) throws Exception {
        return getJson(url, code, timeout, Math.max(timeout, 15000));
    }

    /** readTimeout : temps laissé au PC pour répondre une fois relié (la liste des films peut être longue) */
    static JSONObject getJson(String url, String code, int timeout, int readTimeout) throws Exception {
        HttpURLConnection con = open(url, code, timeout, readTimeout);
        int status = con.getResponseCode();
        InputStream in = status >= 400 ? con.getErrorStream() : con.getInputStream();
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        if (in != null) {
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            in.close();
        }
        con.disconnect();
        if (status == 403) throw new Exception("CODE");
        if (status == 423) throw new Exception("Ce compte n'a pas accès à ce PC (mauvais mot de passe, ou bloqué dans FLIXORA PC)");
        if (status >= 400) throw new Exception("HTTP " + status);
        return new JSONObject(bo.toString("UTF-8"));
    }

    /** télécharge dans part puis renomme en dest ; reprend là où ça s'était arrêté */
    static boolean download(String url, String code, File part, File dest, Progress cb) throws Exception {
        return download(url, code, part, dest, cb, -1);
    }

    /** expected : taille annoncée par le PC ; si le fichier a changé sur le PC, on recommence à zéro */
    static boolean download(String url, String code, File part, File dest, Progress cb, long expected) throws Exception {
        long have = part.exists() ? part.length() : 0;
        if (expected > 0 && have > expected) { part.delete(); have = 0; }
        HttpURLConnection con = open(url, code, 6000);
        if (have > 0) con.setRequestProperty("Range", "bytes=" + have + "-");
        int status = con.getResponseCode();
        if (status == 416) { // déjà complet
            con.disconnect();
            return part.renameTo(dest);
        }
        if (status >= 400) { con.disconnect(); throw new Exception("HTTP " + status); }
        long total;
        if (status == 206) {
            String cr = con.getHeaderField("Content-Range");
            total = cr != null && cr.contains("/") ? Long.parseLong(cr.substring(cr.indexOf('/') + 1).trim()) : have + con.getContentLength();
            if (expected > 0 && total != expected) {
                // la vidéo a été remplacée sur le PC (ex : améliorée en 1080p) : on repart de zéro
                con.disconnect();
                part.delete();
                return download(url, code, part, dest, cb, -1);
            }
        } else {
            have = 0;
            total = con.getContentLength();
            try { String cl = con.getHeaderField("Content-Length"); if (cl != null) total = Long.parseLong(cl); } catch (Exception ignored) { }
        }
        RandomAccessFile out = new RandomAccessFile(part, "rw");
        out.setLength(have);
        out.seek(have);
        InputStream in = con.getInputStream();
        byte[] buf = new byte[256 * 1024];
        int n;
        long done = have;
        long lastCb = 0;
        boolean ok = true;
        try {
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                done += n;
                long now = System.currentTimeMillis();
                if (now - lastCb > 400) {
                    lastCb = now;
                    if (cb != null && !cb.onProgress(done, total)) { ok = false; break; }
                }
            }
        } finally {
            out.close();
            in.close();
            con.disconnect();
        }
        if (!ok) return false;
        if (total > 0 && done < total) throw new Exception("coupé");
        if (dest.exists()) dest.delete();
        return part.renameTo(dest);
    }

    static void postJson(String url, String code, String body, int timeout) throws Exception {
        HttpURLConnection con = open(url, code, timeout);
        con.setRequestMethod("POST");
        con.setDoOutput(true);
        con.setRequestProperty("Content-Type", "application/json");
        byte[] b = body.getBytes("UTF-8");
        con.setFixedLengthStreamingMode(b.length);
        con.getOutputStream().write(b);
        con.getOutputStream().close();
        int st = con.getResponseCode();
        con.disconnect();
        if (st >= 400) throw new Exception("HTTP " + st);
    }

    /** envoie du JSON et renvoie la réponse JSON du PC */
    static JSONObject postForJson(String url, String code, String body, int timeout) throws Exception {
        HttpURLConnection con = open(url, code, timeout);
        con.setRequestMethod("POST");
        con.setDoOutput(true);
        con.setRequestProperty("Content-Type", "application/json");
        byte[] b = body.getBytes("UTF-8");
        con.setFixedLengthStreamingMode(b.length);
        con.getOutputStream().write(b);
        con.getOutputStream().close();
        int st = con.getResponseCode();
        java.io.InputStream in = st >= 400 ? con.getErrorStream() : con.getInputStream();
        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
        if (in != null) { byte[] buf = new byte[8192]; int n; while ((n = in.read(buf)) > 0) bo.write(buf, 0, n); in.close(); }
        con.disconnect();
        if (st >= 400) throw new Exception(st == 403 ? "owner" : "HTTP " + st);
        return new JSONObject(new String(bo.toByteArray(), "UTF-8"));
    }

    static Object getAny(String url, String code, int timeout) throws Exception {
        HttpURLConnection con = open(url, code, timeout);
        if (con.getResponseCode() != 200) { con.disconnect(); throw new Exception("HTTP"); }
        InputStream in = con.getInputStream();
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
        in.close();
        con.disconnect();
        return new org.json.JSONTokener(bo.toString("UTF-8")).nextValue();
    }

    static void downloadSmall(String url, String code, File dest) throws Exception {
        HttpURLConnection con = open(url, code, 5000);
        if (con.getResponseCode() != 200) { con.disconnect(); throw new Exception("HTTP"); }
        File tmp = new File(dest.getPath() + ".tmp");
        InputStream in = con.getInputStream();
        FileOutputStream out = new FileOutputStream(tmp);
        byte[] buf = new byte[32768];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        out.close();
        in.close();
        con.disconnect();
        tmp.renameTo(dest);
    }

    /** envoie le « paquet magique » qui allume le PC (sur le réseau de la maison) */
    static boolean wakeOnLan(String mac, String bcast) {
        try {
            String hex = mac.replaceAll("[^0-9A-Fa-f]", "");
            if (hex.length() != 12) return false;
            byte[] m = new byte[6];
            for (int i = 0; i < 6; i++) m[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            byte[] pkt = new byte[6 + 16 * 6];
            for (int i = 0; i < 6; i++) pkt[i] = (byte) 0xFF;
            for (int i = 6; i < pkt.length; i += 6) System.arraycopy(m, 0, pkt, i, 6);
            DatagramSocket sock = new DatagramSocket();
            sock.setBroadcast(true);
            String[] targets = {bcast == null || bcast.isEmpty() ? "255.255.255.255" : bcast, "255.255.255.255"};
            for (int round = 0; round < 3; round++) {
                for (String t : targets) for (int port : new int[]{9, 7}) {
                    try { sock.send(new DatagramPacket(pkt, pkt.length, InetAddress.getByName(t), port)); } catch (Exception ignored) { }
                }
                Thread.sleep(150);
            }
            sock.close();
            return true;
        } catch (Exception e) { return false; }
    }

    /** adresse Tailscale de ce téléphone (100.x.x.x), ou "" */
    static String tailscaleIp() {
        try {
            Enumeration<NetworkInterface> ifs = NetworkInterface.getNetworkInterfaces();
            while (ifs != null && ifs.hasMoreElements()) {
                NetworkInterface ni = ifs.nextElement();
                for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    String a = ia.getAddress().getHostAddress();
                    String[] p = a.split("\\.");
                    if (p.length == 4 && p[0].equals("100")) {
                        int b = Integer.parseInt(p[1]);
                        if (b >= 64 && b <= 127) return a;
                    }
                }
            }
        } catch (Exception ignored) { }
        return "";
    }

    /** cherche le PC FLIXORA sur le Wi-Fi. Renvoie une liste de {host, name} */
    static List<JSONObject> discover(Context c) {
        List<JSONObject> found = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        DatagramSocket sock = null;
        try {
            sock = new DatagramSocket();
            sock.setBroadcast(true);
            sock.setSoTimeout(700);
            byte[] msg = "FLIXORA?".getBytes("UTF-8");
            List<InetAddress> targets = new ArrayList<>();
            targets.add(InetAddress.getByName("255.255.255.255"));
            Enumeration<NetworkInterface> ifs = NetworkInterface.getNetworkInterfaces();
            while (ifs != null && ifs.hasMoreElements()) {
                NetworkInterface ni = ifs.nextElement();
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    if (ia.getBroadcast() != null) targets.add(ia.getBroadcast());
                }
            }
            long end = System.currentTimeMillis() + 2500;
            int round = 0;
            while (System.currentTimeMillis() < end) {
                if (round++ < 3) {
                    for (InetAddress t : targets) {
                        try { sock.send(new DatagramPacket(msg, msg.length, t, 8788)); } catch (Exception ignored) { }
                    }
                }
                try {
                    byte[] buf = new byte[1024];
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    sock.receive(p);
                    JSONObject o = new JSONObject(new String(p.getData(), 0, p.getLength(), "UTF-8"));
                    String host = p.getAddress().getHostAddress() + ":" + o.optInt("port", 8787);
                    if (seen.add(host)) found.add(new JSONObject().put("host", host).put("name", o.optString("name")));
                } catch (SocketTimeoutException ignored) {
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (sock != null) sock.close();
        }
        return found;
    }

    /** adresse Internet actuelle du PC (tunnel Cloudflare), demandée au bot Discord ; "" si inconnue */
    static String cloudPc() {
        try {
            JSONObject o = getJson("https://flixora-bot-discord.vercel.app/api/where", "", 8000);
            String pc = o.optString("pc", "");
            return pc.startsWith("https://") ? pc : "";
        } catch (Exception e) { return ""; }
    }
}
