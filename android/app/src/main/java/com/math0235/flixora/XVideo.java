package com.math0235.flixora;

import android.content.Context;
import android.net.Uri;
import android.view.SurfaceView;
import android.os.Build;
import android.view.View;
import android.widget.FrameLayout;

import androidx.media3.common.C;
import androidx.media3.common.Format;
import androidx.media3.common.MediaItem;
import androidx.media3.common.PlaybackException;
import androidx.media3.common.Player;
import androidx.media3.common.TrackSelectionOverride;
import androidx.media3.common.Tracks;
import androidx.media3.common.VideoSize;
import androidx.media3.common.text.Cue;
import androidx.media3.common.text.CueGroup;
import androidx.media3.datasource.DefaultDataSource;
import androidx.media3.datasource.DefaultHttpDataSource;
import androidx.media3.exoplayer.DefaultRenderersFactory;
import androidx.media3.exoplayer.ExoPlayer;
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Lecteur vidéo de FLIXORA (remplace le VideoView d'Android).
 * Basé sur ExoPlayer + décodeur FFmpeg : il lit le son de TOUS les fichiers
 * (AAC, AC3, E-AC3, DTS, TrueHD, Opus…) et les .mkv / .avi, même si le téléphone
 * ne sait pas les décoder tout seul. Aucun besoin du PC pour le son.
 */
public class XVideo extends FrameLayout {

    public interface Events {
        void onPrepared();
        void onCompletion();
        void onError(String why);
        void onSubtitle(String text);
    }

    final SurfaceView surface;
    // si ExoPlayer n'y arrive pas, on essaie le lecteur d'Android (comme avant)
    android.widget.VideoView legacy;
    android.media.MediaPlayer legacyMp;
    boolean legacyTried = false;
    Uri lastUri;
    Map<String, String> lastHeaders;
    String exoError = "";
    ExoPlayer player;
    Events events;
    boolean preparedSent = false;
    int vw = 16, vh = 9;
    float pixelRatio = 1f;

    // ---- IA d'image (netteté pour les vidéos en basse qualité) et IA du son (voix plus audibles)
    static boolean fxBrokenSession = false;
    boolean fxOn = false, firstFrame = false;
    int fxH = 0;
    android.media.audiofx.LoudnessEnhancer voice;
    int voiceSession = 0;

    boolean fxAllowed() {
        return !fxBrokenSession && Store.prefs(getContext()).getInt("fx_fail", 0) < 3
                && Store.prefs(getContext()).getBoolean("fx_ai", true) && android.os.Build.VERSION.SDK_INT >= 26;
    }

    /** hauteur de l'image d'un fichier du téléphone (sans le lire) */
    static int fileHeight(Uri uri) {
        if (uri == null || !"file".equals(uri.getScheme())) return 0;
        android.media.MediaMetadataRetriever r = new android.media.MediaMetadataRetriever();
        try {
            r.setDataSource(uri.getPath());
            String h = r.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT);
            String w = r.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH);
            String rot = r.extractMetadata(android.media.MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION);
            int hh = h == null ? 0 : Integer.parseInt(h), ww = w == null ? 0 : Integer.parseInt(w);
            if (rot != null && (rot.equals("90") || rot.equals("270"))) return ww;
            return Math.min(hh, ww > 0 ? ww : hh);
        } catch (Throwable e) {
            return 0;
        } finally {
            try { r.release(); } catch (Throwable ignored) { }
        }
    }

    static boolean hdMode(Context c) { return Store.prefs(c).getBoolean("hd", true); }
    static void setHdMode(Context c, boolean on) { Store.prefs(c).edit().putBoolean("hd", on).putBoolean("fx_ai", true).putInt("fx_fail", 0).apply(); }

    /** hauteur annoncée par le PC (catalogue), pour améliorer aussi les vidéos lues sans être copiées */
    int heightHint = 0;
    public void setHeightHint(int h) { heightHint = h; }
    boolean fxActive() { return fxOn; }
    int sourceHeight() { return fxH; }

    void applyFx() {
        if (!fxOn || player == null) return;
        try {
            float scale = Math.min(2.25f, Math.max(1f, 1080f / fxH));
            float strength = fxH <= 480 ? 1f : 0.75f;
            java.util.ArrayList<androidx.media3.common.Effect> fx = new java.util.ArrayList<>();
            fx.add(new FxSharpen(scale, strength));
            player.setVideoEffects(fx);
            log(getContext(), "IA image : " + fxH + "p → " + Math.round(fxH * scale) + "p, netteté");
        } catch (Throwable e) {
            fxOn = false;
            log(getContext(), "IA image indisponible : " + e.getClass().getSimpleName());
        }
    }

    /** le mode HD a changé : on relance la vidéo au même endroit avec (ou sans) l'amélioration */
    public void reloadQuality() {
        if (lastUri == null || legacy != null) return;
        int at = Math.max(lastPos, player != null ? (int) Math.max(0, player.getCurrentPosition()) : 0);
        boolean was = player == null || player.getPlayWhenReady();
        if (player != null) { player.release(); player = null; }
        fxH = fileHeight(lastUri);
        if (fxH <= 0) fxH = heightHint;
        fxOn = fxAllowed() && hdMode(getContext()) && fxH > 0 && fxH < 1000;
        create();
        preparedSent = true;
        prepareSource(lastUri, lastHeaders);
        player.seekTo(at);
        player.setPlayWhenReady(was && !held);
    }

    /** l'IA d'image pose problème : on la coupe et on relance la vidéo au même endroit, sans elle */
    void fxFail(String why) {
        fxOn = false;
        fxBrokenSession = true;
        android.content.SharedPreferences pr = Store.prefs(getContext());
        pr.edit().putInt("fx_fail", pr.getInt("fx_fail", 0) + 1).apply();
        log(getContext(), "IA image coupée (" + why + ")");
        if (lastUri == null) return;
        int at = Math.max(lastPos, player != null ? (int) Math.max(0, player.getCurrentPosition()) : 0);
        boolean was = player == null || player.getPlayWhenReady();
        if (player != null) { player.release(); player = null; }
        create();
        preparedSent = true;
        prepareSource(lastUri, lastHeaders);
        player.seekTo(at);
        player.setPlayWhenReady(was && !held);
    }

    final Runnable fxWatch = new Runnable() {
        public void run() {
            if (fxOn && !firstFrame && player != null && player.getPlaybackState() == Player.STATE_READY && player.getPlayWhenReady())
                fxFail("pas d'image");
        }
    };

    void attachVoice() {
        // coupé par défaut : monter le son faisait grésiller les scènes fortes sur certains téléphones
        if (player == null || !Store.prefs(getContext()).getBoolean("voice_ai", false)) { releaseVoice(); return; }
        try {
            int sid = player.getAudioSessionId();
            if (sid == 0 || (voice != null && sid == voiceSession)) return;
            releaseVoice();
            voice = new android.media.audiofx.LoudnessEnhancer(sid);
            voice.setTargetGain(450);     // +4,5 dB : les voix basses ressortent, le limiteur évite la saturation
            voice.setEnabled(true);
            voiceSession = sid;
        } catch (Throwable e) {
            voice = null;
        }
    }

    void releaseVoice() {
        try { if (voice != null) voice.release(); } catch (Throwable ignored) { }
        voice = null;
        voiceSession = 0;
    }

    public XVideo(Context c) {
        super(c);
        setBackgroundColor(0xFF000000);
        surface = new SurfaceView(c);
        addView(surface, new FrameLayout.LayoutParams(-1, -1, android.view.Gravity.CENTER));
        create();
    }

    /** 0 = FFmpeg d'abord pour le son, 1 = décodeurs du téléphone d'abord (FFmpeg seulement si besoin) */
    int mode = 0;
    int retries = 0, targetPos = -1, lastPos = 0;
    long targetAt = 0;

    // ---- petit journal du lecteur (visible dans « Audio et sous-titres »)
    static final java.util.ArrayList<String> LOG = new java.util.ArrayList<>();
    static void log(Context c, String m) {
        String line = new java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.FRANCE).format(new java.util.Date()) + " " + m;
        synchronized (LOG) {
            if (LOG.isEmpty()) {
                String old = Store.prefs(c).getString("playerlog", "");
                if (!old.isEmpty()) for (String l : old.split("\n")) LOG.add(l);
            }
            LOG.add(line);
            while (LOG.size() > 40) LOG.remove(0);
            StringBuilder sb = new StringBuilder();
            for (String l : LOG) { if (sb.length() > 0) sb.append('\n'); sb.append(l); }
            Store.prefs(c).edit().putString("playerlog", sb.toString()).apply();
        }
    }
    static String lastLog(int n) {
        synchronized (LOG) {
            StringBuilder sb = new StringBuilder();
            for (int i = Math.max(0, LOG.size() - n); i < LOG.size(); i++) { if (sb.length() > 0) sb.append('\n'); sb.append(LOG.get(i)); }
            return sb.toString();
        }
    }

    /** gauche/droite pour n canaux (ordre Android : AvG, AvD, Centre, Basses, ArG, ArD, CôtéG, CôtéD) */
    static androidx.media3.common.audio.ChannelMixingMatrix stereoMix(int n) {
        final float F = .65f, C = .55f, S = .45f, LFE = .15f, BC = .32f;
        float[][] w;                                   // [gauche, droite] pour chaque canal
        switch (n) {
            case 1: w = new float[][]{{.7071f, .7071f}}; break;                                      // mono : au milieu
            case 2: w = new float[][]{{1f, 0f}, {0f, 1f}}; break;                                    // stéréo : inchangé
            case 3: w = new float[][]{{F, 0}, {0, F}, {C, C}}; break;                                // 3.0
            case 4: w = new float[][]{{F, 0}, {0, F}, {S, 0}, {0, S}}; break;                        // quadri
            case 5: w = new float[][]{{F, 0}, {0, F}, {C, C}, {S, 0}, {0, S}}; break;                // 5.0
            case 6: w = new float[][]{{F, 0}, {0, F}, {C, C}, {LFE, LFE}, {S, 0}, {0, S}}; break;     // 5.1
            case 7: w = new float[][]{{F, 0}, {0, F}, {C, C}, {LFE, LFE}, {BC, BC}, {S, 0}, {0, S}}; break;  // 6.1
            default: w = new float[][]{{F, 0}, {0, F}, {C, C}, {LFE, LFE}, {S, 0}, {0, S}, {S, 0}, {0, S}}; // 7.1
        }
        float[] k = new float[w.length * 2];
        for (int i = 0; i < w.length; i++) { k[i * 2] = w[i][0]; k[i * 2 + 1] = w[i][1]; }
        return new androidx.media3.common.audio.ChannelMixingMatrix(w.length, 2, k);
    }

    void create() {
        DefaultRenderersFactory rf = new DefaultRenderersFactory(getContext()) {
            // le son 5.1 / 7.1 est mélangé en stéréo : sur un téléphone, sinon les voix (canal central) disparaissent
            @Override
            protected androidx.media3.exoplayer.audio.AudioSink buildAudioSink(Context c, boolean enableFloatOutput, boolean enableParams) {
                androidx.media3.common.audio.ChannelMixingAudioProcessor mix = new androidx.media3.common.audio.ChannelMixingAudioProcessor();
                // notre propre mélange vers 2 oreilles (écouteurs) : voix au centre, côtés à volume égal
                for (int n = 1; n <= 8; n++) {
                    try { mix.putChannelMixingMatrix(stereoMix(n)); } catch (Throwable ignored) { }
                }
                return new androidx.media3.exoplayer.audio.DefaultAudioSink.Builder(c)
                        .setAudioProcessors(new androidx.media3.common.audio.AudioProcessor[]{mix})
                        .setEnableFloatOutput(false)
                        .build();
            }
        }
                .setExtensionRendererMode(mode == 0 ? DefaultRenderersFactory.EXTENSION_RENDERER_MODE_PREFER
                        : DefaultRenderersFactory.EXTENSION_RENDERER_MODE_ON)
                .setEnableDecoderFallback(true);
        // grande réserve : en 4G/5G le débit varie, le film continue sans s'arrêter pendant les creux
        androidx.media3.exoplayer.DefaultLoadControl lc = new androidx.media3.exoplayer.DefaultLoadControl.Builder()
                .setBufferDurationsMs(30000, 180000, 1000, 3000)   // démarre dès 1 s de vidéo
                .setPrioritizeTimeOverSizeThresholds(true)
                .setBackBuffer(30000, true)
                .build();
        player = new ExoPlayer.Builder(getContext(), rf).setLoadControl(lc).build();
        // un film avec une piste stéréo d'origine (faite pour les écouteurs) : on la préfère au 5.1
        try {
            player.setTrackSelectionParameters(player.getTrackSelectionParameters().buildUpon()
                    .setMaxAudioChannelCount(2).build());
        } catch (Throwable ignored) { }
        firstFrame = false;
        applyFx();
        player.setVideoSurfaceView(surface);
        attachVoice();
        player.addListener(new Player.Listener() {
            @Override
            public void onPlaybackStateChanged(int state) {
                if (state == Player.STATE_READY && !preparedSent) {
                    preparedSent = true;
                    if (events != null) events.onPrepared();
                } else if (state == Player.STATE_ENDED) {
                    if (events != null) events.onCompletion();
                }
            }

            @Override
            public void onPlayerError(PlaybackException e) {
                StringBuilder why = new StringBuilder(e.getErrorCodeName().replace("ERROR_CODE_", ""));
                Throwable t = e.getCause();
                for (int i = 0; t != null && i < 3; i++, t = t.getCause()) {
                    String m = t.getMessage();
                    why.append(" / ").append(t.getClass().getSimpleName());
                    if (m != null) why.append(": ").append(m.length() > 90 ? m.substring(0, 90) : m);
                }
                exoError = why.toString();
                log(getContext(), "Erreur (mode " + mode + ") : " + exoError);
                if (fxOn) { fxFail("erreur"); return; }
                if (retries < 3 && lastUri != null) {
                    // on relance un lecteur tout neuf à l'endroit voulu (un décodeur qui plante après un saut
                    // repart très bien à neuf) ; au 3e essai, décodeurs du téléphone en premier
                    retries++;
                    boolean recentSeek = targetPos >= 0 && System.currentTimeMillis() - targetAt < 8000;
                    int at = recentSeek ? targetPos : Math.max(lastPos, 0);
                    boolean was = player == null || player.getPlayWhenReady();
                    if (retries >= 3) mode = 1;
                    if (player != null) { player.release(); player = null; }
                    create();
                    preparedSent = true;           // pas de nouveau « prêt » : on reprend simplement
                    prepareSource(lastUri, lastHeaders);
                    player.seekTo(at);
                    player.setPlayWhenReady(was && !held);
                    log(getContext(), "Relance n°" + retries + " à " + (at / 1000) + " s (mode " + mode + ")");
                    return;
                }
                if (!legacyTried && lastUri != null) {
                    pendingSeek = Math.max(lastPos, targetPos);
                    log(getContext(), "Passage au lecteur Android (secours)");
                    useLegacy();
                    return;
                }
                if (events != null) events.onError(exoError);
            }

            @Override
            public void onRenderedFirstFrame() { firstFrame = true; }

            @Override
            public void onAudioSessionIdChanged(int id) { attachVoice(); }

            @Override
            public void onVideoSizeChanged(VideoSize s) {
                if (s.width > 0 && s.height > 0) {
                    vw = s.width;
                    vh = s.height;
                    pixelRatio = s.pixelWidthHeightRatio > 0 ? s.pixelWidthHeightRatio : 1f;
                    fit();
                }
            }

            @Override
            public void onCues(CueGroup g) {
                StringBuilder sb = new StringBuilder();
                for (Cue cue : g.cues) {
                    if (cue.text != null) {
                        if (sb.length() > 0) sb.append('\n');
                        sb.append(cue.text);
                    }
                }
                if (events != null) events.onSubtitle(sb.toString());
            }
        });
    }

    public void setEvents(Events e) { events = e; }

    // ---- même usage que VideoView
    public void setVideoURI(Uri uri) { setVideoURI(uri, null); }

    public void setVideoURI(Uri uri, Map<String, String> headers) {
        lastUri = uri;
        lastHeaders = headers;
        legacyTried = false;
        if (legacy != null) {
            try { legacy.stopPlayback(); } catch (Exception ignored) { }
            removeView(legacy);
            legacy = null;
            legacyMp = null;
            surface.setVisibility(View.VISIBLE);
        }
        fxH = fileHeight(uri);
        if (fxH <= 0) fxH = heightHint;          // lecture depuis le PC : le PC donne la hauteur dans le catalogue
        // « HD 1080p » : toute vidéo sous 1080p est agrandie et rendue plus nette (fichier ou lecture depuis le PC)
        boolean wantFx = fxAllowed() && hdMode(getContext()) && fxH > 0 && fxH < 1000;
        if ((mode != 0 || wantFx || fxOn) && player != null) { player.release(); player = null; }
        fxOn = wantFx;
        mode = 0;
        retries = 0; targetPos = -1; lastPos = 0;
        if (player == null) create();
        preparedSent = false;
        prepareSource(uri, headers);
        player.setPlayWhenReady(false);
        log(getContext(), "Ouverture " + (uri.getScheme() != null && uri.getScheme().startsWith("http") ? "depuis le PC" : "copie du téléphone"));
    }

    void prepareSource(Uri uri, Map<String, String> headers) {
        DefaultHttpDataSource.Factory http = new DefaultHttpDataSource.Factory()
                .setAllowCrossProtocolRedirects(true)
                .setConnectTimeoutMs(15000)
                .setReadTimeoutMs(30000)
                .setDefaultRequestProperties(headers == null ? new HashMap<String, String>() : headers);
        DefaultDataSource.Factory ds = new DefaultDataSource.Factory(getContext(), http);
        // avancer / reculer marche aussi dans les fichiers sans index (.ts, certains .mkv, .avi…)
        androidx.media3.extractor.DefaultExtractorsFactory ef = new androidx.media3.extractor.DefaultExtractorsFactory()
                .setConstantBitrateSeekingEnabled(true)
                .setConstantBitrateSeekingAlwaysEnabled(true);
        player.setMediaSource(new DefaultMediaSourceFactory(ds, ef).createMediaSource(MediaItem.fromUri(uri)));
        player.prepare();
    }

    /** plan B : le lecteur intégré d'Android */
    void useLegacy() {
        legacyTried = true;
        if (player != null) { player.release(); player = null; }
        surface.setVisibility(View.GONE);
        legacy = new android.widget.VideoView(getContext());
        addView(legacy, new FrameLayout.LayoutParams(-1, -1, android.view.Gravity.CENTER));
        legacy.setOnPreparedListener(new android.media.MediaPlayer.OnPreparedListener() {
            public void onPrepared(android.media.MediaPlayer m) {
                legacyMp = m;
                vw = Math.max(1, m.getVideoWidth());
                vh = Math.max(1, m.getVideoHeight());
                pixelRatio = 1f;
                if (events != null) events.onPrepared();
                if (pendingSeek > 0) { m.seekTo(pendingSeek); pendingSeek = -1; }
                if (events != null) events.onSubtitle("");
            }
        });
        legacy.setOnCompletionListener(new android.media.MediaPlayer.OnCompletionListener() {
            public void onCompletion(android.media.MediaPlayer m) { if (events != null) events.onCompletion(); }
        });
        legacy.setOnErrorListener(new android.media.MediaPlayer.OnErrorListener() {
            public boolean onError(android.media.MediaPlayer m, int what, int extra) {
                if (events != null) events.onError(exoError + " | Android " + what + "/" + extra);
                return true;
            }
        });
        if (lastHeaders != null) legacy.setVideoURI(lastUri, lastHeaders); else legacy.setVideoURI(lastUri);
    }

    /** l'appli n'est plus à l'écran : rien ne doit se mettre à jouer (son en fond) */
    public boolean held;

    public void start() {
        if (held) return;
        if (legacy != null) legacy.start();
        else if (player != null) {
            player.play();
            if (fxOn && !firstFrame) { removeCallbacks(fxWatch); postDelayed(fxWatch, 4500); }
        }
    }
    public void pause() { if (legacy != null) legacy.pause(); else if (player != null) player.pause(); }
    public boolean isPlaying() { return legacy != null ? legacy.isPlaying() : player != null && player.isPlaying(); }

    // ---- lecture « à partir de la minute demandée » : pour les fichiers sans index (durée inconnue),
    // le PC envoie le film à partir du bon moment à chaque fois qu'on avance ou recule
    String shiftBase;
    Map<String, String> shiftHeaders;
    int shiftOffset = 0, shiftDur = -1;
    public int shiftWant = -1;

    public boolean shifting() { return shiftBase != null; }
    public boolean remote() { return lastUri != null && lastUri.getScheme() != null && lastUri.getScheme().startsWith("http"); }

    public void enableShift(String base, int durMs, Map<String, String> headers) {
        shiftBase = base;
        shiftDur = durMs;
        shiftHeaders = headers;
    }

    public void clearShift() { shiftBase = null; shiftOffset = 0; shiftDur = -1; }

    /** nombre d'images vraiment affichées (-1 si inconnu) : sert à voir une image figée pendant que le son continue */
    public long renderedFrames() {
        try {
            if (player == null) return -1;
            androidx.media3.exoplayer.DecoderCounters dc = player.getVideoDecoderCounters();
            if (dc == null) return -1;
            dc.ensureUpdated();
            return dc.renderedOutputBufferCount;
        } catch (Throwable t) { return -1; }
    }

    public int getCurrentPosition() {
        int p;
        if (legacy != null) p = legacy.getCurrentPosition();
        else {
            p = player == null ? 0 : (int) Math.max(0, player.getCurrentPosition());
            if (p > 0 && player != null && player.getPlaybackState() == Player.STATE_READY) lastPos = p;
        }
        return shiftBase != null ? shiftOffset + p : p;
    }

    public int getDuration() {
        if (shiftBase != null && shiftDur > 0) return shiftDur;
        if (legacy != null) return legacy.getDuration();
        if (player == null) return -1;
        long d = player.getDuration();
        return d == C.TIME_UNSET ? -1 : (int) d;
    }

    int pendingSeek = -1;
    Runnable unseekable;

    public void seekTo(int ms) {
        ms = Math.max(0, ms);
        if (shiftBase != null) {
            if (shiftDur > 0) ms = Math.min(ms, Math.max(0, shiftDur - 1000));
            shiftOffset = ms;
            setVideoURI(Uri.parse(shiftBase + "&t=" + String.format(java.util.Locale.US, "%.1f", ms / 1000.0)), shiftHeaders);
            start();
            return;
        }
        if (legacy != null) { legacy.seekTo(ms); return; }
        if (player == null) return;
        targetPos = ms;
        targetAt = System.currentTimeMillis();
        if (!player.isCurrentMediaItemSeekable() && ms > 0) {
            // ce fichier n'a pas d'index : on ne change PAS de lecteur (l'autre perd le son) ;
            // l'écran demande au PC de l'envoyer à partir du bon moment
            shiftWant = ms;
            if (events != null) events.onSubtitle("");
            if (unseekable != null) unseekable.run();
            return;
        }
        player.seekTo(ms);
    }

    public void stopPlayback() {
        if (legacy != null) {
            try { legacy.stopPlayback(); } catch (Exception ignored) { }
            removeView(legacy);
            legacy = null;
            legacyMp = null;
            surface.setVisibility(View.VISIBLE);
        }
        if (player != null) {
            player.release();
            player = null;
        }
        releaseVoice();
        removeCallbacks(fxWatch);
    }

    public int getVideoWidth() { return Math.round(vw * pixelRatio); }
    public int getVideoHeight() { return vh; }

    public void setSpeed(float s) {
        if (legacyMp != null && android.os.Build.VERSION.SDK_INT >= 23) {
            try {
                boolean was = legacyMp.isPlaying();
                legacyMp.setPlaybackParams(legacyMp.getPlaybackParams().setSpeed(s));
                if (!was) legacyMp.pause();
            } catch (Exception ignored) { }
        } else if (player != null) player.setPlaybackSpeed(s);
    }

    // ---- pistes audio et sous-titres
    public static class Track {
        public final String label;
        public final boolean selected;
        final Tracks.Group group;
        final int index;
        Track(String label, boolean selected, Tracks.Group g, int i) { this.label = label; this.selected = selected; group = g; index = i; }
    }

    public List<Track> tracks(int type) {
        List<Track> out = new ArrayList<>();
        if (player == null) return out;
        int n = 0;
        for (Tracks.Group g : player.getCurrentTracks().getGroups()) {
            if (g.getType() != type) continue;
            for (int i = 0; i < g.length; i++) {
                if (!g.isTrackSupported(i)) continue;
                Format f = g.getTrackFormat(i);
                n++;
                String name = f.label != null ? f.label : PlayerActivity.langName(f.language,
                        (type == C.TRACK_TYPE_AUDIO ? "Piste audio " : "Sous-titres ") + n);
                if (type == C.TRACK_TYPE_AUDIO && f.channelCount > 2) name += " (" + (f.channelCount == 6 ? "5.1" : f.channelCount == 8 ? "7.1" : f.channelCount + " canaux") + ")";
                out.add(new Track(name, g.isTrackSelected(i), g, i));
            }
        }
        return out;
    }

    public void select(int type, Track t) {
        if (player == null) return;
        if (t == null) {
            player.setTrackSelectionParameters(player.getTrackSelectionParameters().buildUpon()
                    .setTrackTypeDisabled(type, true).build());
            return;
        }
        player.setTrackSelectionParameters(player.getTrackSelectionParameters().buildUpon()
                .setTrackTypeDisabled(type, false)
                .setOverrideForType(new TrackSelectionOverride(t.group.getMediaTrackGroup(), t.index))
                .build());
    }

    /** décodeur FFmpeg chargé ? */
    public static String ffmpegInfo() {
        try {
            Class<?> k = Class.forName("androidx.media3.decoder.ffmpeg.FfmpegLibrary");
            boolean ok = (Boolean) k.getMethod("isAvailable").invoke(null);
            String v = ok ? String.valueOf(k.getMethod("getVersion").invoke(null)) : "";
            return ok ? "FFmpeg " + v : "FFmpeg pas chargé";
        } catch (Throwable t) { return "FFmpeg absent (" + t.getClass().getSimpleName() + ")"; }
    }

    /** 0 = pas de piste son, 1 = son lisible, -1 = son présent mais illisible par ce téléphone */
    public int audioState() {
        if (legacy != null || player == null) return 1;
        boolean any = false;
        for (Tracks.Group g : player.getCurrentTracks().getGroups()) {
            if (g.getType() != C.TRACK_TYPE_AUDIO) continue;
            for (int i = 0; i < g.length; i++) {
                any = true;
                if (g.isTrackSupported(i)) return 1;
            }
        }
        return any ? -1 : 0;
    }

    /** codecs des pistes son, pour comprendre un problème */
    public String audioInfo() {
        StringBuilder sb = new StringBuilder();
        if (player != null) for (Tracks.Group g : player.getCurrentTracks().getGroups()) {
            if (g.getType() != C.TRACK_TYPE_AUDIO) continue;
            for (int i = 0; i < g.length; i++) {
                Format f = g.getTrackFormat(i);
                if (sb.length() > 0) sb.append(", ");
                sb.append(f.sampleMimeType).append(g.isTrackSupported(i) ? " ✓" : " ✗");
            }
        }
        String eng = legacy != null ? "lecteur Android (secours)" : mode == 0 ? "ExoPlayer + FFmpeg" : "ExoPlayer + décodeurs du téléphone";
        return (sb.length() == 0 ? (legacy != null ? "?" : "aucune piste son") : sb.toString()) + " · " + ffmpegInfo() + " · " + eng;
    }

    public boolean subtitlesOff() {
        return player == null || player.getTrackSelectionParameters().disabledTrackTypes.contains(C.TRACK_TYPE_TEXT);
    }

    /** taille de l'image à l'écran (sans zoom) */
    int shownW() { return surface.getLayoutParams().width > 0 ? surface.getLayoutParams().width : getWidth(); }
    int shownH() { return surface.getLayoutParams().height > 0 ? surface.getLayoutParams().height : getHeight(); }

    public interface Bars { void onBars(float top, float bottom, float left, float right); }

    /** mesure les bandes noires incrustées dans le film (part de l'image en haut, bas, gauche, droite) */
    public void detectBars(final Bars cb) {
        if (Build.VERSION.SDK_INT < 24 || surface.getWidth() <= 0 || surface.getHeight() <= 0) return;
        try {
            final int bw = 192, bh = Math.max(32, Math.round(192f * surface.getHeight() / surface.getWidth()));
            final android.graphics.Bitmap bmp = android.graphics.Bitmap.createBitmap(bw, bh, android.graphics.Bitmap.Config.ARGB_8888);
            android.view.PixelCopy.request(surface, bmp, new android.view.PixelCopy.OnPixelCopyFinishedListener() {
                public void onPixelCopyFinished(int res) {
                    if (res != android.view.PixelCopy.SUCCESS) return;
                    int[] px = new int[bw * bh];
                    bmp.getPixels(px, 0, bw, 0, 0, bw, bh);
                    int top = 0, bot = 0, lef = 0, rig = 0;
                    while (top < bh / 2 && dark(px, bw, bh, top, true)) top++;
                    while (bot < bh / 2 && dark(px, bw, bh, bh - 1 - bot, true)) bot++;
                    while (lef < bw / 2 && dark(px, bw, bh, lef, false)) lef++;
                    while (rig < bw / 2 && dark(px, bw, bh, bw - 1 - rig, false)) rig++;
                    if (top >= bh / 2 || lef >= bw / 2) return;          // image toute noire : on réessaiera
                    cb.onBars(top / (float) bh, bot / (float) bh, lef / (float) bw, rig / (float) bw);
                }
            }, new android.os.Handler(android.os.Looper.getMainLooper()));
        } catch (Throwable ignored) { }
    }

    static boolean dark(int[] px, int w, int h, int idx, boolean row) {
        int n = row ? w : h, bright = 0;
        for (int i = 0; i < n; i++) {
            int c = row ? px[idx * w + i] : px[i * w + idx];
            int l = (((c >> 16) & 255) * 3 + ((c >> 8) & 255) * 6 + (c & 255)) / 10;
            if (l > 28) bright++;
        }
        return bright <= n / 50;
    }

    // ---- l'image garde ses proportions (bandes noires) et prend toute la place possible
    void fit() {
        int W = getWidth(), H = getHeight();
        if (W <= 0 || H <= 0) return;
        float ar = getVideoWidth() / (float) Math.max(1, getVideoHeight());
        int w = W, h = Math.round(W / ar);
        if (h > H) { h = H; w = Math.round(H * ar); }
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) surface.getLayoutParams();
        if (lp.width != w || lp.height != h || lp.gravity != android.view.Gravity.CENTER) {
            surface.setLayoutParams(new FrameLayout.LayoutParams(w, h, android.view.Gravity.CENTER));
        }
    }

    @Override
    protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        post(new Runnable() { public void run() { fit(); } });
    }

    @Override
    public void setVisibility(int v) { super.setVisibility(v); surface.setVisibility(v == View.VISIBLE ? View.VISIBLE : v); }
}
