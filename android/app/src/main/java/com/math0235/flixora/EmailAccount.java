package com.math0235.flixora;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.net.Uri;
import android.util.Base64;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.security.MessageDigest;

/**
 * Compte FLIXORA avec une adresse e-mail (pour ceux qui n'ont pas Discord).
 * Le profil a le même format que celui de Discord (nom, photo, bannière) : tout le reste de l'appli marche pareil.
 * Le mot de passe ne quitte jamais le téléphone : seule une empreinte est envoyée au PC, qui la vérifie.
 */
final class EmailAccount {

    static String sha256(String s) throws Exception {
        byte[] d = MessageDigest.getInstance("SHA-256").digest(s.getBytes("UTF-8"));
        StringBuilder b = new StringBuilder();
        for (byte x : d) b.append(String.format("%02x", x));
        return b.toString();
    }

    /** identifiant en chiffres (comme Discord), toujours le même pour une adresse */
    static String idFor(String email) throws Exception {
        String h = sha256("flixora-mail:" + email);
        StringBuilder b = new StringBuilder("9");
        for (int i = 0; b.length() < 18; i++) b.append(Character.digit(h.charAt(i), 16) % 10);
        return b.toString();
    }

    /** connexion : renvoie le profil (JSON) ou lance une exception avec un message clair */
    static JSONObject login(Context c, String email, String name, String password) throws Exception {
        email = email.trim().toLowerCase(java.util.Locale.ROOT);
        name = name.trim();
        if (!email.matches("[^@\\s]+@[^@\\s]+\\.[^@\\s]+")) throw new Exception("Adresse e-mail pas valable");
        if (password.length() < 4) throw new Exception("Mot de passe : au moins 4 caractères");
        if (name.isEmpty()) name = email.substring(0, email.indexOf('@'));
        if (name.length() > 32) name = name.substring(0, 32);
        String id = idFor(email);
        // on garde la photo et la bannière si c'est le même compte qui revient
        JSONObject old = null;
        try { old = new JSONObject(Discord.info(c)); } catch (Exception ignored) { }
        JSONObject o = new JSONObject();
        o.put("id", id).put("name", name).put("user", email.substring(0, email.indexOf('@')))
                .put("email", email).put("kind", "email").put("color", "#e50914");
        if (old != null && id.equals(old.optString("id"))) {
            o.put("avatar", old.optString("avatar")).put("banner", old.optString("banner"));
        }
        Store.switchAccount(c, id, name);
        Store.prefs(c).edit().putString("acc_key", sha256(email + ":" + password))
                .putString("discord", o.toString()).apply();
        return o;
    }

    /** photo choisie dans la galerie → image recadrée (carrée pour la photo, large pour la bannière) */
    static String imageData(Context c, Uri uri, boolean banner) throws Exception {
        BitmapFactory.Options bo = new BitmapFactory.Options();
        bo.inJustDecodeBounds = true;
        InputStream in = c.getContentResolver().openInputStream(uri);
        BitmapFactory.decodeStream(in, null, bo);
        in.close();
        int tw = banner ? 960 : 320, th = banner ? 340 : 320;
        int s = 1;
        while (bo.outWidth / (s * 2) >= tw && bo.outHeight / (s * 2) >= th) s *= 2;
        BitmapFactory.Options o2 = new BitmapFactory.Options();
        o2.inSampleSize = s;
        in = c.getContentResolver().openInputStream(uri);
        Bitmap src = BitmapFactory.decodeStream(in, null, o2);
        in.close();
        if (src == null) throw new Exception("image illisible");
        // recadrage au centre
        float want = tw / (float) th, have = src.getWidth() / (float) src.getHeight();
        int cw = src.getWidth(), ch = src.getHeight();
        if (have > want) cw = Math.round(ch * want); else ch = Math.round(cw / want);
        int cx = (src.getWidth() - cw) / 2, cy = (src.getHeight() - ch) / 2;
        Bitmap out = Bitmap.createBitmap(tw, th, Bitmap.Config.ARGB_8888);
        new Canvas(out).drawBitmap(src, new Rect(cx, cy, cx + cw, cy + ch), new Rect(0, 0, tw, th), new Paint(Paint.FILTER_BITMAP_FLAG));
        ByteArrayOutputStream bs = new ByteArrayOutputStream();
        out.compress(Bitmap.CompressFormat.JPEG, 86, bs);
        return "data:image/jpeg;base64," + Base64.encodeToString(bs.toByteArray(), Base64.NO_WRAP);
    }

    /** enregistre la nouvelle photo ou bannière dans le profil */
    static String setImage(Context c, String field, String data) throws Exception {
        JSONObject o = new JSONObject(Discord.info(c));
        o.put(field, data);
        Store.prefs(c).edit().putString("discord", o.toString()).apply();
        return o.toString();
    }
}
