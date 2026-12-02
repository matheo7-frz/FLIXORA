package com.math0235.flixora;

import android.content.Context;
import android.net.Uri;
import android.view.SurfaceView;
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

    public XVideo(Context c) {
        super(c);
        setBackgroundColor(0xFF000000);
        surface = new SurfaceView(c);
        addView(surface, new FrameLayout.LayoutParams(-1, -1));
        create();
    }

    void create() {
        DefaultRenderersFactory rf = new DefaultRenderersFactory(getContext())
                // le décodeur FFmpeg (logiciel) passe en premier pour le son : il lit tout
                .setExtensionRendererMode(DefaultRenderersFactory.EXTENSION_RENDERER_MODE_PREFER)
                .setEnableDecoderFallback(true);
        player = new ExoPlayer.Builder(getContext(), rf).build();
        player.setVideoSurfaceView(surface);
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
                if (!legacyTried && lastUri != null) { useLegacy(); return; }
                if (events != null) events.onError(exoError);
            }

            @Override
            public void onVideoSizeChanged(VideoSize s) {
                if (s.width > 0 && s.height > 0) {
                    vw = s.width;
                    vh = s.height;
                    pixelRatio = s.pixelWidthHeightRatio > 0 ? s.pixelWidthHeightRatio : 1f;
                    requestLayout();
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
        if (player == null) create();
        preparedSent = false;
        DefaultHttpDataSource.Factory http = new DefaultHttpDataSource.Factory()
                .setAllowCrossProtocolRedirects(true)
                .setConnectTimeoutMs(15000)
                .setReadTimeoutMs(30000)
                .setDefaultRequestProperties(headers == null ? new HashMap<String, String>() : headers);
        DefaultDataSource.Factory ds = new DefaultDataSource.Factory(getContext(), http);
        player.setMediaSource(new DefaultMediaSourceFactory(ds).createMediaSource(MediaItem.fromUri(uri)));
        player.prepare();
        player.setPlayWhenReady(false);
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

    public void start() { if (legacy != null) legacy.start(); else if (player != null) player.play(); }
    public void pause() { if (legacy != null) legacy.pause(); else if (player != null) player.pause(); }
    public boolean isPlaying() { return legacy != null ? legacy.isPlaying() : player != null && player.isPlaying(); }

    public int getCurrentPosition() {
        if (legacy != null) return legacy.getCurrentPosition();
        return player == null ? 0 : (int) Math.max(0, player.getCurrentPosition());
    }

    public int getDuration() {
        if (legacy != null) return legacy.getDuration();
        if (player == null) return -1;
        long d = player.getDuration();
        return d == C.TIME_UNSET ? -1 : (int) d;
    }

    public void seekTo(int ms) { if (legacy != null) legacy.seekTo(Math.max(0, ms)); else if (player != null) player.seekTo(Math.max(0, ms)); }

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

    public boolean subtitlesOff() {
        return player == null || player.getTrackSelectionParameters().disabledTrackTypes.contains(C.TRACK_TYPE_TEXT);
    }

    // ---- l'image garde ses proportions (bandes noires), comme VideoView
    @Override
    protected void onMeasure(int wSpec, int hSpec) {
        super.onMeasure(wSpec, hSpec);
        int W = getMeasuredWidth(), H = getMeasuredHeight();
        float ar = getVideoWidth() / (float) Math.max(1, getVideoHeight());
        int w = W, h = Math.round(W / ar);
        if (h > H) { h = H; w = Math.round(H * ar); }
        surface.measure(MeasureSpec.makeMeasureSpec(w, MeasureSpec.EXACTLY), MeasureSpec.makeMeasureSpec(h, MeasureSpec.EXACTLY));
        if (legacy != null) legacy.measure(MeasureSpec.makeMeasureSpec(W, MeasureSpec.AT_MOST), MeasureSpec.makeMeasureSpec(H, MeasureSpec.AT_MOST));
    }

    @Override
    protected void onLayout(boolean changed, int l, int t, int r, int b) {
        if (legacy != null) {
            int W0 = r - l, H0 = b - t, lw = legacy.getMeasuredWidth(), lh = legacy.getMeasuredHeight();
            legacy.layout((W0 - lw) / 2, (H0 - lh) / 2, (W0 - lw) / 2 + lw, (H0 - lh) / 2 + lh);
        }
        int W = r - l, H = b - t, w = surface.getMeasuredWidth(), h = surface.getMeasuredHeight();
        int x = (W - w) / 2, y = (H - h) / 2;
        surface.layout(x, y, x + w, y + h);
    }

    @Override
    public void setVisibility(int v) { super.setVisibility(v); surface.setVisibility(v == View.VISIBLE ? View.VISIBLE : v); }
}
