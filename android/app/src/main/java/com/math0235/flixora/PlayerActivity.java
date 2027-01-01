package com.math0235.flixora;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.MediaPlayer;
import android.media.TimedText;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.StyleSpan;
import android.util.TypedValue;
import android.view.GestureDetector;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Lecteur plein écran façon Netflix :
 * barre de progression + temps restant, puis en bas
 * [pause] [-10] [+10] [son]  —  TITRE É1 Nom de l'épisode  —  [suivant] [épisodes] [sous-titres] [vitesse] [plein écran]
 */
public class PlayerActivity extends Activity {

    static final int RED = 0xFFFFFFFF;   // noir et blanc, comme le logo

    FrameLayout root, panelBox;
    XVideo video;
    XVideo mp;
    View controls;
    LinearLayout bottom;
    TextView titleView, remainView, centerMsg, seekHint, countdown, subText;
    IconView playBtn;
    View speedBtn, hdBtn, fitBtn, nextBtn, epBtn, subsBtn, lockOverlay, nextCard, nextFill;
    TextView speedText, sleepText;
    long sleepAt = 0; boolean sleepEndEp = false;
    boolean locked = false, nextShown = false, creditsChosen = false;
    long nextStart = 0;
    android.view.ScaleGestureDetector pinch;
    SeekBar seek;
    final Handler h = new Handler(Looper.getMainLooper());

    JSONObject catalog;
    String id, itemId;
    JSONObject entry, item, nextEp;
    android.widget.ImageView cover;
    JSONObject[] found;
    boolean prepared = false, dragging = false, controlsShown = true, ended = false;
    boolean trailerMode = false, zoomed = false;
    // bandes noires incrustées dans le fichier (mesurées pendant la lecture) : on les enlève sans couper l'image
    float barT = 0, barB = 0, barL = 0, barR = 0;
    int barChecks = 0;
    boolean barsFromPc = false;
    float candT, candL;
    long lastPush = 0;
    final Runnable barCheck = new Runnable() { public void run() { checkBars(); } };
    float speed = 1f;
    long lastSave = 0;
    int countdownLeft = 0;

    static volatile int open = 0;
    static final java.util.HashSet<String> askedFix = new java.util.HashSet<>();      // un film est à l'écran : jamais de mise à jour à ce moment-là

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        open++;
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(lp);
        }
        buildUi();
        catalog = Store.catalog(this);
        String url = getIntent().getStringExtra("url");
        if (url != null) loadTrailer(url, getIntent().getStringExtra("title"));
        else load(getIntent().getStringExtra("id"));
    }

    int dp(float v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    TextView label(String t, float sp, boolean bold) {
        TextView v = new TextView(this);
        v.setText(t);
        v.setTextColor(Color.WHITE);
        v.setTextSize(sp);
        if (bold) v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setShadowLayer(6, 0, 1, 0xAA000000);
        return v;
    }

    IconView icon(int type, int sizeDp, View.OnClickListener l) {
        IconView v = new IconView(this, type);
        v.setOnClickListener(l);
        int pad = dp(8);
        v.setPadding(pad, pad, pad, pad);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(sizeDp), dp(sizeDp));
        lp.setMargins(dp(6), 0, dp(6), 0);
        v.setLayoutParams(lp);
        return v;
    }

    View textButton(int type, String text, View.OnClickListener l) {
        LinearLayout b = new LinearLayout(this);
        b.setGravity(Gravity.CENTER_VERTICAL);
        b.setPadding(dp(12), dp(4), dp(12), dp(4));
        IconView ic = new IconView(this, type);
        b.addView(ic, new LinearLayout.LayoutParams(dp(24), dp(24)));
        TextView t = label(text, 13, true);
        t.setPadding(dp(7), 0, 0, 0);
        b.addView(t);
        if (type == IconView.SPEED) speedText = t;
        if (type == IconView.TIMER) sleepText = t;
        if (type == IconView.HD) hdText = t;
        b.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, dp(44));
        lp.setMargins(dp(4), 0, dp(4), 0);
        b.setLayoutParams(lp);
        return b;
    }

    void setLocked(boolean on) {
        locked = on;
        if (on) { showControls(false); lockOverlay.setVisibility(View.VISIBLE); h.postDelayed(hideLock, 3000); }
        else { lockOverlay.setVisibility(View.GONE); showControls(true); }
    }

    final Runnable hideLock = new Runnable() { public void run() { if (locked) lockOverlay.setAlpha(0.15f); } };

    void buildLockAndNext() {
        // écran verrouillé : seul le cadenas reste
        LinearLayout lk = new LinearLayout(this);
        lk.setOrientation(LinearLayout.VERTICAL);
        lk.setGravity(Gravity.CENTER);
        IconView li = new IconView(this, IconView.UNLOCK);
        GradientDrawable lb = new GradientDrawable();
        lb.setShape(GradientDrawable.OVAL);
        lb.setStroke(dp(2), 0xFFFFFFFF);
        lb.setColor(0x55000000);
        li.setBackground(lb);
        li.setPadding(dp(14), dp(14), dp(14), dp(14));
        lk.addView(li, new LinearLayout.LayoutParams(dp(60), dp(60)));
        TextView lt = label("Écran verrouillé", 14, true);
        lt.setPadding(0, dp(8), 0, 0);
        lk.addView(lt);
        TextView ls = label("Touche le cadenas pour déverrouiller", 12, false);
        ls.setTextColor(0xFFCCCCCC);
        lk.addView(ls);
        li.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { setLocked(false); } });
        lk.setOnClickListener(new View.OnClickListener() { public void onClick(View v) {
            lockOverlay.setAlpha(1f); h.removeCallbacks(hideLock); h.postDelayed(hideLock, 3000); } });
        lk.setVisibility(View.GONE);
        lockOverlay = lk;
        FrameLayout.LayoutParams llp = new FrameLayout.LayoutParams(-1, -1);
        root.addView(lk, llp);

        // « Épisode suivant » qui se remplit (31 s avant la fin)
        LinearLayout box = new LinearLayout(this);
        box.setGravity(Gravity.CENTER_VERTICAL);
        TextView credits = label("Regarder le générique", 14, true);
        credits.setPadding(dp(16), dp(12), dp(16), dp(12));
        GradientDrawable cb = new GradientDrawable();
        cb.setColor(0x99000000);
        cb.setStroke(dp(1), 0x99FFFFFF);
        cb.setCornerRadius(dp(4));
        credits.setBackground(cb);
        credits.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { creditsChosen = true; hideNextCard(); } });
        credits.setGravity(Gravity.CENTER);
        credits.setPadding(dp(16), 0, dp(16), 0);
        box.addView(credits, new LinearLayout.LayoutParams(-2, dp(48)));
        FrameLayout card = new FrameLayout(this);
        GradientDrawable kb = new GradientDrawable();
        kb.setColor(0xFF6D6D6D);
        kb.setCornerRadius(dp(4));
        card.setBackground(kb);
        card.setClipToOutline(true);
        View fillv = new View(this);
        fillv.setBackgroundColor(0xFFFFFFFF);
        fillv.setPivotX(0);
        fillv.setScaleX(0f);
        card.addView(fillv, new FrameLayout.LayoutParams(-1, -1));
        LinearLayout inner = new LinearLayout(this);
        inner.setGravity(Gravity.CENTER_VERTICAL);
        inner.setPadding(dp(4), 0, dp(4), 0);
        IconView pi = new IconView(this, IconView.PLAY);
        pi.shadow = false;
        pi.setColor(0xFF000000);
        inner.addView(pi, new LinearLayout.LayoutParams(dp(20), dp(20)));
        TextView nt = label("Épisode suivant", 15, true);
        nt.setTextColor(0xFF000000);
        nt.setShadowLayer(0, 0, 0, 0);
        nt.setPadding(dp(8), 0, 0, 0);
        inner.addView(nt);
        card.addView(inner, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        card.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playNext(); } });
        LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(dp(200), dp(48));
        cl.setMargins(dp(10), 0, 0, 0);
        box.addView(card, cl);
        box.setVisibility(View.GONE);
        nextCard = box;
        nextFill = fillv;
        FrameLayout.LayoutParams nlp = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.END);
        nlp.setMargins(0, 0, dp(30), dp(120));
        root.addView(box, nlp);
    }

    boolean skipAutoDone = false;

    /** réglages de Paramètres → Lecture (les mêmes que sur le site) */
    boolean funOn(String k, boolean def) {
        try { JSONObject f = new JSONObject(Store.prefs(this).getString("fun", "{}")); return f.has(k) ? f.optBoolean(k, def) : def; }
        catch (Exception e) { return def; }
    }

    boolean online() {
        try {
            android.net.ConnectivityManager cm = (android.net.ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            android.net.NetworkInfo ni = cm.getActiveNetworkInfo();
            return ni != null && ni.isConnected();
        } catch (Exception e) { return true; }
    }

    void showNextCard() {
        if (nextShown || creditsChosen || nextEp == null || trailerMode) return;
        nextShown = true;
        nextCard.setVisibility(View.VISIBLE);
        nextFill.setScaleX(0f);
        if (!funOn("autoNext", true)) return;             // « Épisode suivant automatique » coupé : on attend qu'on appuie
        nextFill.animate().scaleX(1f).setDuration(6000).setInterpolator(new android.view.animation.LinearInterpolator())
                .withEndAction(new Runnable() { public void run() { if (nextShown && !creditsChosen) playNext(); } }).start();
    }

    void hideNextCard() {
        nextShown = false;
        nextFill.animate().cancel();
        nextCard.setVisibility(View.GONE);
    }

    void buildUi() {
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);

        video = new XVideo(this);
        root.addView(video, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        // musique : la pochette s'affiche à la place de l'image
        cover = new android.widget.ImageView(this);
        cover.setScaleType(android.widget.ImageView.ScaleType.FIT_CENTER);
        cover.setVisibility(View.GONE);
        root.addView(cover, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));

        // sous-titres
        subText = label("", 18, false);
        subText.setGravity(Gravity.CENTER);
        subText.setShadowLayer(8, 0, 2, 0xFF000000);
        FrameLayout.LayoutParams slp = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM);
        slp.setMargins(dp(60), 0, dp(60), dp(34));
        root.addView(subText, slp);

        FrameLayout ctl = new FrameLayout(this);
        ctl.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0xAA000000, 0x00000000, 0x00000000, 0x00000000, 0xEE000000}));
        controls = ctl;

        // ---- haut : retour + titre au milieu (comme Netflix sur téléphone)
        LinearLayout top = new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.setPadding(dp(14), dp(10), dp(14), 0);
        top.addView(icon(IconView.BACK, 48, new View.OnClickListener() { public void onClick(View v) { finish(); } }));
        titleView = label("", 15, false);
        titleView.setGravity(Gravity.CENTER);
        titleView.setSingleLine(true);
        titleView.setEllipsize(android.text.TextUtils.TruncateAt.END);
        top.addView(titleView, new LinearLayout.LayoutParams(0, -2, 1));
        View spacer = new View(this);
        top.addView(spacer, new LinearLayout.LayoutParams(dp(60), 1));
        ctl.addView(top, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));

        // ---- milieu : -10  lecture  +10
        LinearLayout mid = new LinearLayout(this);
        mid.setGravity(Gravity.CENTER);
        IconView r10 = icon(IconView.BACK10, 64, new View.OnClickListener() { public void onClick(View v) { seekBy(-10000); } });
        playBtn = icon(IconView.PAUSE, 80, new View.OnClickListener() { public void onClick(View v) { togglePlay(); } });
        IconView f10 = icon(IconView.FWD10, 64, new View.OnClickListener() { public void onClick(View v) { seekBy(10000); } });
        ((LinearLayout.LayoutParams) r10.getLayoutParams()).setMargins(0, 0, dp(70), 0);
        ((LinearLayout.LayoutParams) f10.getLayoutParams()).setMargins(dp(70), 0, 0, 0);
        mid.addView(r10);
        mid.addView(playBtn);
        mid.addView(f10);
        ctl.addView(mid, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));

        // ---- bas : barre + temps restant, puis les boutons avec texte
        bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.VERTICAL);
        bottom.setPadding(dp(22), 0, dp(22), dp(8));

        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        seek = new SeekBar(this);
        seek.setMax(1000);
        styleSeek(seek);
        remainView = label("0:00", 13, false);
        bar.addView(seek, new LinearLayout.LayoutParams(0, -2, 1));
        bar.addView(remainView);
        bottom.addView(bar);

        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        android.widget.HorizontalScrollView rowScroll = new android.widget.HorizontalScrollView(this);
        rowScroll.setHorizontalScrollBarEnabled(false);
        rowScroll.setFillViewport(true);
        rowScroll.addView(row, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        speedBtn = textButton(IconView.SPEED, "Vitesse (1x)", new View.OnClickListener() { public void onClick(View v) { showSpeed(); } });
        row.addView(speedBtn);
        hdBtn = textButton(IconView.HD, "Qualité", new View.OnClickListener() { public void onClick(View v) { showQuality(); } });
        row.addView(hdBtn);
        fitBtn = textButton(IconView.ASPECT, "Taille", new View.OnClickListener() { public void onClick(View v) { showFit(); } });
        row.addView(fitBtn);
        row.addView(textButton(IconView.LOCK, "Verrouiller", new View.OnClickListener() { public void onClick(View v) { setLocked(true); } }));
        epBtn = textButton(IconView.EPISODES, "Épisodes", new View.OnClickListener() { public void onClick(View v) { showEpisodes(); } });
        row.addView(epBtn);
        subsBtn = textButton(IconView.SUBS, "Audio et sous-titres", new View.OnClickListener() { public void onClick(View v) { showTracks(); } });
        row.addView(subsBtn);
        nextBtn = textButton(IconView.NEXT, "Ép. suivant", new View.OnClickListener() { public void onClick(View v) { playNext(); } });
        row.addView(nextBtn);
        row.addView(textButton(IconView.TIMER, "Minuterie", new View.OnClickListener() { public void onClick(View v) { showSleep(); } }));
        bottom.addView(rowScroll);
        ctl.addView(bottom, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));

        root.addView(ctl, new FrameLayout.LayoutParams(-1, -1));

        seekHint = label("", 22, true);
        seekHint.setVisibility(View.GONE);
        root.addView(seekHint, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));

        centerMsg = label("", 16, false);
        centerMsg.setGravity(Gravity.CENTER);
        centerMsg.setPadding(dp(40), 0, dp(40), 0);
        centerMsg.setVisibility(View.GONE);
        root.addView(centerMsg, new FrameLayout.LayoutParams(-1, -2, Gravity.CENTER));

        countdown = label("", 15, true);
        countdown.setGravity(Gravity.CENTER);
        countdown.setPadding(dp(18), dp(10), dp(18), dp(10));
        GradientDrawable cd = new GradientDrawable();
        cd.setColor(0xF2FFFFFF);
        cd.setCornerRadius(dp(4));
        countdown.setBackground(cd);
        countdown.setTextColor(Color.BLACK);
        countdown.setShadowLayer(0, 0, 0, 0);
        countdown.setVisibility(View.GONE);
        countdown.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playNext(); } });
        FrameLayout.LayoutParams clp = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.END);
        clp.setMargins(0, 0, dp(28), dp(110));
        root.addView(countdown, clp);

        // panneau latéral (épisodes, langues, vitesse)
        panelBox = new FrameLayout(this);
        panelBox.setBackgroundColor(0xCC000000);
        panelBox.setVisibility(View.GONE);
        panelBox.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { closePanel(); } });
        root.addView(panelBox, new FrameLayout.LayoutParams(-1, -1));
        buildLockAndNext();

        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int p, boolean fromUser) {
                if (fromUser && prepared) remainView.setText(fmt((long) video.getDuration() * (1000 - p) / 1000));
            }
            public void onStartTrackingTouch(SeekBar s) { dragging = true; h.removeCallbacks(hideControls); }
            public void onStopTrackingTouch(SeekBar s) {
                dragging = false;
                int d = video.getDuration();
                if (prepared && d > 0) video.seekTo((int) ((long) d * s.getProgress() / 1000));
                scheduleHide();
            }
        });

        final GestureDetector gd = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            public boolean onDown(MotionEvent e) { return true; }
            public boolean onSingleTapConfirmed(MotionEvent e) { showControls(!controlsShown); return true; }
            public boolean onScroll(MotionEvent a, MotionEvent b, float dx, float dy) {
                if (a == null || Math.abs(dy) < Math.abs(dx) * 1.5f) return false;
                float h0 = root.getHeight();
                if (a.getY() < h0 * 0.12f || a.getY() > h0 * 0.85f) return false; // pas sur les barres
                float delta = dy / (h0 * 0.8f);
                if (a.getX() < root.getWidth() / 2f) changeBrightness(delta);
                else changeVolume(delta);
                return true;
            }
            public boolean onDoubleTap(MotionEvent e) {
                seekBy(e.getX() > root.getWidth() / 2f ? 10000 : -10000);
                return true;
            }
        });
        // l'écran tourne ou change de taille : on recalcule le cadrage
        root.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            public void onLayoutChange(View v, int l, int t, int r, int b, int ol, int ot, int or, int ob) {
                if (r - l != or - ol || b - t != ob - ot) h.post(new Runnable() { public void run() { applyZoom(); } });
            }
        });
        pinch = new android.view.ScaleGestureDetector(this, new android.view.ScaleGestureDetector.SimpleOnScaleGestureListener() {
            @Override
            public void onScaleEnd(android.view.ScaleGestureDetector d) { }
            @Override
            public boolean onScale(android.view.ScaleGestureDetector d) {
                if (d.getScaleFactor() > 1.08f && !zoomed) { zoomed = true; applyZoom(); toastHint("Zoom : plein écran"); }
                else if (d.getScaleFactor() < 0.92f && zoomed) { zoomed = false; applyZoom(); toastHint("Zoom : image entière"); }
                return false;
            }
        });
        ctl.setOnTouchListener(new View.OnTouchListener() { public boolean onTouch(View v, MotionEvent e) {
            if (locked) { lockOverlay.setAlpha(1f); return true; }
            pinch.onTouchEvent(e);
            if (e.getPointerCount() > 1) return true;
            return gd.onTouchEvent(e);
        } });

        video.unseekable = new Runnable() { public void run() {
            if (video.remote()) { startShift(video.shiftWant); return; }     // lecture depuis le PC : on avance quand même
            toastHint("Ce fichier ne permet pas d'avancer : FLIXORA PC le convertit, il sera recopié à la maison");
            // on demande juste au PC de le convertir (sans changer la lecture en cours)
            final String base = Store.baseUrl(PlayerActivity.this);
            final String vid = id;
            if (!base.isEmpty() && vid != null && !askedFix.contains(vid)) {
                askedFix.add(vid);
                new Thread(new Runnable() { public void run() {
                    try { Net.getJson(base + "/api/fix/" + vid + "?c=" + Uri.encode(Store.code(PlayerActivity.this)), Store.code(PlayerActivity.this), 10000); }
                    catch (Exception ignored) { }
                } }).start();
            }
        } };
        video.setEvents(new XVideo.Events() {
            public void onPrepared() {
                mp = video;
                prepared = true;
                centerMsg.setVisibility(View.GONE);
                applySpeed();
                updateHdLabel();
                long pos = trailerMode ? 0 : Store.savedPosition(PlayerActivity.this, id);
                if (resumeAt > 0) { pos = resumeAt; resumeAt = -1; }
                int dur = video.getDuration();
                if (video.shifting()) pos = 0;               // déjà au bon moment (envoyé par le PC)
                if (pos > 5000 && dur <= 0 && video.remote() && !video.shifting()) startShift((int) pos);   // flux converti : le PC repart au bon moment
                else if (pos > 5000 && (dur <= 0 || pos < dur - 20000)) video.seekTo((int) pos);
                else if (dur <= 0 && video.remote() && !video.shifting()) startShift(-1);   // durée inconnue : on la demande au PC
                video.start();
                playBtn.setType(IconView.PAUSE);
                barChecks = 0;
                h.removeCallbacks(barCheck);
                if (!trailerMode) loadBars(id);
                applyZoom();
                h.postDelayed(barCheck, 2500);
                scheduleHide();
                // le son ne passe pas sur ce téléphone : le PC le répare tout de suite (si on est relié)
                h.postDelayed(new Runnable() { public void run() {
                    if (trailerMode || mp == null || mp.audioState() >= 0) return;
                    if (!tryFix()) {
                        centerMsg.setText("Pas de son : ce téléphone ne sait pas lire le son de cette vidéo (" + mp.audioInfo() + ").\n"
                                + "Ouvre FLIXORA PC sur le même Wi-Fi : il le répare et la vidéo se recopie avec le son.");
                        centerMsg.setVisibility(View.VISIBLE);
                        h.postDelayed(new Runnable() { public void run() { centerMsg.setVisibility(View.GONE); } }, 9000);
                    }
                } }, 1500);
            }
            public void onCompletion() { onEnded(); }
            public void onError(String why) {
                if (!trailerMode && recover()) return;
                centerMsg.setText(trailerMode ? "Bande-annonce indisponible (il faut internet)."
                        : "Impossible de lire cette vidéo (" + (fromLocal ? "copie du téléphone" : "depuis le PC") + ").\n" + why);
                centerMsg.setVisibility(View.VISIBLE);
                showControls(true);
            }
            public void onSubtitle(String t) { subText.setText(t == null ? "" : t.trim()); }
        });

        setContentView(root);
        hideSystemUi();
    }

    // ------------------------------------------------------------------ reprise après une coupure
    int lastPos = 0, retries = 0;
    long lastRecover = 0;
    boolean fromLocal = false, forceRemote = false;

    /** la lecture a planté (coupure réseau, fichier remplacé sur le PC, copie abîmée…) :
     *  on recharge et on reprend au même endroit, au besoin depuis le PC */
    boolean recover() {
        if (System.currentTimeMillis() - lastRecover > 120000) retries = 0;   // une coupure de temps en temps : on reprend toujours
        lastRecover = System.currentTimeMillis();
        if (id == null || id.isEmpty() || retries >= 3) return false;
        final String base = Store.baseUrl(this);
        if (fromLocal) {
            if (base.isEmpty()) return false;
            forceRemote = true;                 // la copie du téléphone ne passe pas : on lit depuis le PC
        } else if (base.isEmpty()) return false;
        retries++;
        final int at = wantPos();
        centerMsg.setText("Reprise de la lecture…");
        centerMsg.setVisibility(View.VISIBLE);
        new Thread(new Runnable() { public void run() {
            int code = 0;
            String b0 = base;
            try {
                java.net.HttpURLConnection con = (java.net.HttpURLConnection) new java.net.URL(base + "/api/catalog?fast=1&c="
                        + Uri.encode(Store.code(PlayerActivity.this))).openConnection();
                con.setConnectTimeout(5000);
                con.setReadTimeout(8000);
                code = con.getResponseCode();
                con.disconnect();
            } catch (Exception ignored) { }
            if (code == 0) {
                // changement de réseau (Wi-Fi ↔ 4G) : l'adresse d'avant ne répond plus, on cherche celle qui marche
                String nb = Store.findWorkingBase(PlayerActivity.this);
                if (!nb.isEmpty()) { b0 = nb; code = 200; }
            }
            final int c = code;
            final String useBase = b0;
            h.postDelayed(new Runnable() { public void run() {
                if (isFinishing()) return;
                if (c == 403) {
                    centerMsg.setText("Ton téléphone n'est plus relié au PC (le code a changé).\nVa dans Mon profil → Réglages → Relier.");
                    centerMsg.setVisibility(View.VISIBLE);
                    showControls(true);
                    return;
                }
                if (c == 0) {
                    centerMsg.setText("Ton PC ne répond pas.\nVérifie que FLIXORA PC est ouvert (et Tailscale si tu n'es pas chez toi).");
                    centerMsg.setVisibility(View.VISIBLE);
                    showControls(true);
                    return;
                }
                prepared = false;
                Map<String, String> headers = new HashMap<>();
                headers.put("X-Code", Store.code(PlayerActivity.this));
                fromLocal = false;
                resumeAt = at;
                video.clearShift(); shiftAsked = false;
                video.setVideoURI(Uri.parse(useBase + "/media/" + id + "?c=" + Uri.encode(Store.code(PlayerActivity.this)) + "&l=1"), headers);
            } }, 800);
        } }).start();
        return true;
    }
    int resumeAt = -1;

    /** où reprendre après une coupure ou un changement de réseau : jamais au début si on avait avancé */
    int wantPos() {
        int p = Math.max(resumeAt, lastPos);
        if (prepared) p = Math.max(p, video.getCurrentPosition());
        if (!trailerMode && id != null) p = Math.max(p, (int) Store.savedPosition(this, id));
        return Math.max(0, p);
    }

    boolean fixTried = false;

    /** le son du fichier ne passe pas sur téléphone : le PC le répare tout de suite (≈ 1 min), puis on lit */
    boolean tryFix() {
        if (trailerMode || fixTried || id == null || id.isEmpty()) return false;
        final String base = Store.baseUrl(this);
        if (base.isEmpty()) return false;
        fixTried = true;
        final String myId = id;
        centerMsg.setText("Ton PC répare le son de cet épisode…");
        centerMsg.setVisibility(View.VISIBLE);
        showControls(true);
        new Thread(new Runnable() { public void run() {
            long end = System.currentTimeMillis() + 20 * 60 * 1000L;
            String state = "error";
            boolean worked = false;
            while (System.currentTimeMillis() < end && !isFinishing() && myId.equals(id)) {
                try {
                    JSONObject o = Net.getJson(base + "/api/fix/" + myId + "?c=" + Uri.encode(Store.code(PlayerActivity.this)), Store.code(PlayerActivity.this), 10000);
                    state = o.optString("state", "error");
                    final int pct = o.optInt("pct", 0);
                    if (!"working".equals(state)) break;
                    worked = true;
                    h.post(new Runnable() { public void run() {
                        if (myId.equals(id)) centerMsg.setText("Ton PC répare le son de cet épisode… " + pct + " %\n(une seule fois, ensuite c'est instantané)");
                    } });
                } catch (Exception e) {
                    state = "error";
                    break;
                }
                try { Thread.sleep(2000); } catch (InterruptedException ignored) { }
            }
            final String fs = state;
            final boolean fw = worked;
            h.post(new Runnable() { public void run() {
                if (!myId.equals(id) || isFinishing()) return;
                if ("ok".equals(fs)) playFromPc(base, fw);
                else {
                    File l = Store.localMedia(PlayerActivity.this, entry);
                    if (l != null) {             // PC injoignable : on lit quand même la copie du téléphone
                        fromLocal = true;
                        centerMsg.setText("Ton PC ne répond pas : le son de cet épisode sera réparé quand FLIXORA PC sera allumé.");
                        video.clearShift(); shiftAsked = false;
                        video.setVideoURI(Uri.fromFile(l));
                        h.postDelayed(new Runnable() { public void run() { centerMsg.setVisibility(View.GONE); } }, 6000);
                    } else showUnplayable();
                }
            } });
        } }).start();
        return true;
    }

    void playFromPc(String base, boolean repaired) {
        // l'ancienne copie du téléphone avait le mauvais son : on l'enlève (la bonne se recopiera)
        if (repaired) Store.dropOldVersions(this, id);
        prepared = false;
        File l = repaired ? null : Store.localMedia(this, entry);
        if (l != null) {                     // déjà bon sur le téléphone : lecture sans réseau
            fromLocal = true;
            centerMsg.setVisibility(View.GONE);
            video.clearShift(); shiftAsked = false;
            video.setVideoURI(Uri.fromFile(l));
            return;
        }
        Map<String, String> headers = new HashMap<>();
        headers.put("X-Code", Store.code(this));
        centerMsg.setText("Son réparé ! Lecture depuis ton PC…");
        centerMsg.setVisibility(View.VISIBLE);
        video.clearShift(); shiftAsked = false;
        video.setVideoURI(Uri.parse(base + "/media/" + id + "?c=" + Uri.encode(Store.code(this)) + "&l=1"), headers);
    }

    boolean shiftAsked;
    int shiftRetries;
    long lastShiftTry;
    // image figée (le son continue mais plus aucune image ne s'affiche) : on demande au PC de convertir
    long frozenFrames = -1; int frozenPos = -1; boolean frozenFixed = false;

    /** fichier sans index (durée 0:00) : le PC donne la durée, puis envoie le film à partir de la minute voulue */
    void startShift(final int target) {
        final String base = Store.baseUrl(this);
        final String vid = id;
        if (base.isEmpty() || vid == null) return;
        if (video.shifting()) { if (target >= 0) video.seekTo(target); return; }
        if (shiftAsked && target < 0) return;
        shiftAsked = true;
        final String code = Store.code(this);
        new Thread(new Runnable() { public void run() {
            double d = 0;
            try { d = Net.getJson(base + "/api/probe/" + vid + "?c=" + Uri.encode(code), code, 20000).optDouble("dur", 0); }
            catch (Exception ignored) { }
            final double dur = d;
            h.post(new Runnable() { public void run() {
                if (isFinishing() || !vid.equals(id)) return;
                if (dur <= 0) {
                    if (shiftRetries >= 4) toastHint("Ce fichier ne permet pas d'avancer : FLIXORA PC le répare, réessaie dans quelques minutes");
                    shiftAsked = false;
                    return;
                }
                Map<String, String> hd = new HashMap<>();
                hd.put("X-Code", code);
                video.enableShift(base + "/live/" + vid + "?c=" + Uri.encode(code) + (frozenFixed ? "&fix=1" : ""), (int) (dur * 1000), hd);
                if (target >= 0) video.seekTo(target);
            } });
        } }).start();
    }

    void showUnplayable() {
        centerMsg.setText("Impossible de lire cette vidéo sur ce téléphone pour l'instant.\n"
                + "Allume FLIXORA PC : il la convertit tout seul (image et son), puis elle se recopiera.");
        centerMsg.setVisibility(View.VISIBLE);
        showControls(true);
    }

    // ------------------------------------------------------------------ chargement
    void setTitleLine(String bold, String rest) {
        SpannableStringBuilder sb = new SpannableStringBuilder(bold);
        sb.setSpan(new StyleSpan(Typeface.BOLD), 0, bold.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        if (rest != null && !rest.isEmpty()) sb.append("  ").append(rest);
        titleView.setText(sb);
    }

    void load(String newId) {
        prepared = false;
        barT = barB = barL = barR = 0;
        barsFromPc = false;
        h.removeCallbacks(barCheck);
        if (video != null) { video.setScaleX(1f); video.setScaleY(1f); }
        retries = 0; lastPos = 0; forceRemote = false; resumeAt = -1; fixTried = false;
        ended = false;
        trailerMode = false;
        creditsChosen = false;
        if (nextCard != null) hideNextCard();
        if (endShown) hideEndPanel();
        endDismissed = false;
        subText.setText("");
        countdown.setVisibility(View.GONE);
        h.removeCallbacks(countdownTick);
        id = newId;
        found = Store.findVideo(catalog, id);
        if (found == null) {
            centerMsg.setText("Vidéo introuvable");
            centerMsg.setVisibility(View.VISIBLE);
            return;
        }
        entry = found[0];
        item = found[1];
        itemId = item.optString("id");
        boolean isFilm = "film".equals(item.optString("type"));
        if ("music".equals(item.optString("kind"))) {
            File img = Store.imageFile(this, itemId, item.optString("img"));
            if (img.isFile()) cover.setImageURI(Uri.fromFile(img)); else cover.setImageResource(R.mipmap.ic_launcher);
            cover.setVisibility(View.VISIBLE);
        } else cover.setVisibility(View.GONE);
        if (isFilm) setTitleLine(item.optString("title"), "");
        else {
            String ep = (found[2] != null && seasonsCount() > 1 ? "S" + found[2].optInt("n") + ":" : "") + "É" + entry.optInt("n");
            setTitleLine(item.optString("title"), ep + "  " + entry.optString("title"));
        }
        nextEp = isFilm ? null : Store.nextEpisode(catalog, id);
        // sans Internet (épisodes téléchargés) : l'épisode suivant doit être sur le téléphone, sinon on prend le prochain téléchargé
        if (nextEp != null && !online() && Store.localMedia(this, nextEp) == null) {
            JSONObject n = nextEp;
            while (n != null && Store.localMedia(this, n) == null) n = Store.nextEpisode(catalog, n.optString("id"));
            nextEp = n;
        }
        skipAutoDone = false;
        nextBtn.setVisibility(nextEp != null ? View.VISIBLE : View.GONE);
        epBtn.setVisibility(isFilm ? View.GONE : View.VISIBLE);

        video.setHeightHint(entry.optInt("q", 0));
        File local = forceRemote ? null : Store.localMedia(this, entry);
        fromLocal = local != null;
        if (local != null) {
            video.clearShift(); shiftAsked = false;
            video.setVideoURI(Uri.fromFile(local));
        } else {
            String base = Store.baseUrl(this);
            if (base.isEmpty()) {
                centerMsg.setText("Cette vidéo n'est pas encore sur le téléphone.");
                centerMsg.setVisibility(View.VISIBLE);
                return;
            }
            Map<String, String> headers = new HashMap<>();
            headers.put("X-Code", Store.code(this));
            centerMsg.setText(Store.metered(this)
                    ? "Lecture depuis ton PC avec les données mobiles…\n(environ 1 à 3 Go par film)"
                    : "Lecture depuis ton PC…");
            centerMsg.setVisibility(View.VISIBLE);
            video.clearShift(); shiftAsked = false;
            video.setVideoURI(Uri.parse(base + "/media/" + id + "?c=" + Uri.encode(Store.code(this)) + "&l=1"), headers);
            watchTries = 0; pcWasDown = false; shiftRetries = 0;
            h.removeCallbacks(loadWatch);
            boolean away = !Store.onWifi(this) && !base.startsWith("https://");
            h.postDelayed(loadWatch, away ? 2500 : 12000);   // dehors avec l'adresse de la maison : on vérifie vite
        }
        h.removeCallbacks(tick);
        h.post(tick);
    }

    /** le film ne démarre pas : on regarde si le PC répond, on le dit, et on relance tout seul dès qu'il revient */
    int watchTries;
    boolean pcWasDown, searching;
    final Runnable loadWatch = new Runnable() { public void run() {
        if (prepared || isFinishing() || fromLocal || trailerMode || id == null || id.isEmpty()) return;
        final String base = Store.baseUrl(PlayerActivity.this);
        final String code = Store.code(PlayerActivity.this);
        final String myId = id;
        watchTries++;
        new Thread(new Runnable() { public void run() {
            int c = 0;
            try {
                java.net.HttpURLConnection con = (java.net.HttpURLConnection) new java.net.URL(base + "/api/ping").openConnection();
                con.setConnectTimeout(5000);
                con.setReadTimeout(5000);
                c = con.getResponseCode();
                con.disconnect();
            } catch (Exception ignored) { }
            final int rc = c;
            h.post(new Runnable() { public void run() {
                if (prepared || isFinishing() || !myId.equals(id)) return;
                if (rc != 200 && !searching) {
                    // l'adresse gardée ne répond pas (souvent : on a quitté le Wi-Fi de la maison) : on cherche celle qui marche
                    searching = true;
                    centerMsg.setText("Recherche de ton PC par Internet…");
                    centerMsg.setVisibility(View.VISIBLE);
                    new Thread(new Runnable() { public void run() {
                        final String nb = Store.findWorkingBase(PlayerActivity.this);
                        h.post(new Runnable() { public void run() {
                            searching = false;
                            if (prepared || isFinishing() || !myId.equals(id)) return;
                            if (!nb.isEmpty()) {
                                pcWasDown = false;
                                centerMsg.setText("Lecture depuis ton PC…");
                                Map<String, String> hd = new HashMap<>();
                                hd.put("X-Code", Store.code(PlayerActivity.this));
                                resumeAt = wantPos();
                                video.clearShift(); shiftAsked = false;
                                video.setVideoURI(Uri.parse(nb + "/media/" + myId + "?c=" + Uri.encode(Store.code(PlayerActivity.this)) + "&l=1"), hd);
                                h.removeCallbacks(loadWatch);
                                h.postDelayed(loadWatch, 15000);
                            } else {
                                pcWasDown = true;
                                centerMsg.setText("Ton PC ne répond pas : il est peut-être éteint ou en veille.\nLe film se lancera tout seul dès qu'il revient.");
                                centerMsg.setVisibility(View.VISIBLE);
                                if (watchTries < 60) h.postDelayed(loadWatch, 5000);
                            }
                        } });
                    } }).start();
                    return;
                }
                if (rc != 200) {
                    pcWasDown = true;
                    centerMsg.setText("Ton PC ne répond pas (il redémarre peut-être pour une mise à jour)…\nLe film se lancera tout seul dès qu'il revient.");
                    centerMsg.setVisibility(View.VISIBLE);
                    if (watchTries < 60) h.postDelayed(loadWatch, 5000);
                    return;
                }
                // le PC répond : on relance une fois (ou quand il revient), sans boucler sur un film qui charge
                if (!pcWasDown && watchTries > 1) {
                    if (watchTries == 2 || watchTries == 5) {
                        // le fichier tel quel ne démarre pas (format pas pris en charge) : le PC le convertit pendant la lecture
                        centerMsg.setText("Ton PC convertit le film pour ce téléphone…");
                        centerMsg.setVisibility(View.VISIBLE);
                        int at_ = wantPos();
                        video.clearShift(); shiftAsked = false;
                        startShift(at_);
                    } else if (watchTries >= 9) {
                        centerMsg.setText("Ce titre ne veut pas démarrer.\nTouche ici pour réessayer.");
                        centerMsg.setVisibility(View.VISIBLE);
                        centerMsg.setOnClickListener(new View.OnClickListener() { public void onClick(View x) {
                            centerMsg.setOnClickListener(null);
                            watchTries = 0; pcWasDown = false;
                            centerMsg.setText("Ton PC convertit le film pour ce téléphone…");
                            int at2 = wantPos();
                            video.clearShift(); shiftAsked = false;
                            startShift(at2);
                            h.removeCallbacks(loadWatch); h.postDelayed(loadWatch, 15000);
                        } });
                        showControls(true);
                        return;
                    }
                    if (watchTries < 60) h.postDelayed(loadWatch, 15000);
                    return;
                }
                pcWasDown = false;
                centerMsg.setText("Lecture depuis ton PC…");
                Map<String, String> hd = new HashMap<>();
                hd.put("X-Code", code);
                resumeAt = wantPos();
                video.clearShift(); shiftAsked = false;
                video.setVideoURI(Uri.parse(base + "/media/" + myId + "?c=" + Uri.encode(code) + "&l=1"), hd);
                if (watchTries < 60) h.postDelayed(loadWatch, 15000);
            } });
        } }).start();
    } };

    int seasonsCount() {
        JSONArray s = item == null ? null : item.optJSONArray("seasons");
        return s == null ? 0 : s.length();
    }

    void loadTrailer(String url, String title) {
        trailerMode = true;
        id = "";
        video.setHeightHint(0);
        setTitleLine(title == null ? "" : title, "Bande-annonce");
        nextBtn.setVisibility(View.GONE);
        epBtn.setVisibility(View.GONE);
        centerMsg.setText("Chargement de la bande-annonce…");
        centerMsg.setVisibility(View.VISIBLE);
        video.clearShift(); shiftAsked = false; frozenFixed = false; frozenFrames = -1; frozenPos = -1;
        if (url.startsWith("/trailer/"))      // bande-annonce gardée sur le PC
            url = Store.baseUrl(this) + url + "?c=" + Uri.encode(Store.code(this));
        video.setVideoURI(Uri.parse(url));
        h.removeCallbacks(tick);
        h.post(tick);
    }

    // ------------------------------------------------------------------ temps
    final Runnable tick = new Runnable() {
        public void run() {
            // durée toujours inconnue (0:00) : on la redemande au PC pour pouvoir avancer / reculer
            if (prepared && !trailerMode && !fromLocal && video.remote() && video.getDuration() <= 0
                    && !video.shifting() && !shiftAsked && shiftRetries < 4
                    && System.currentTimeMillis() - lastShiftTry > 4000) {
                shiftRetries++; lastShiftTry = System.currentTimeMillis();
                startShift(-1);
            }
            if (prepared && !trailerMode && !fromLocal && video.remote() && !video.shifting() && !frozenFixed && video.isPlaying()) {
                long fr = video.renderedFrames();
                int p0 = video.getCurrentPosition();
                if (fr >= 0) {
                    if (fr != frozenFrames || frozenPos < 0 || p0 < frozenPos) { frozenFrames = fr; frozenPos = p0; }
                    else if (p0 - frozenPos > 5000) {          // 5 s de son sans nouvelle image
                        frozenFixed = true;
                        toastHint("Image figée : FLIXORA PC convertit cette vidéo…");
                        startShift(Math.max(0, p0));
                    }
                }
            }
            if (prepared && !dragging) {
                int pos = video.getCurrentPosition();
                if (pos > 0) lastPos = pos;
                int dur = video.getDuration();
                if (dur > 0) {
                    seek.setProgress((int) ((long) pos * 1000 / dur));
                    remainView.setText(fmt(dur - pos));
                    // générique de fin repéré (ou réglé dans FLIXORA Server) : « Épisode suivant » dès qu'il commence
                    double oT = entry == null || trailerMode ? 0 : entry.optDouble("outro", 0);
                    boolean atEnd = oT > 0 ? pos >= oT * 1000 : dur - pos <= 31000;
                    if (atEnd && dur > 60000 && video.isPlaying()) showNextCard();
                    else if ((oT > 0 ? pos < oT * 1000 - 2000 : dur - pos > 33000) && nextShown) hideNextCard();
                    // série : « Passer l'intro » pendant le générique de début
                    JSONArray intro = entry == null || trailerMode ? null : entry.optJSONArray("intro");
                    if (intro != null && intro.length() == 2 && pos >= intro.optDouble(0) * 1000
                            && pos < intro.optDouble(1) * 1000 - 1500 && !endShown) {
                        if (funOn("skipIntro", false) && !skipAutoDone) {     // réglage « Passer le générique tout seul »
                            skipAutoDone = true;
                            video.seekTo((int) (intro.optDouble(1) * 1000));
                            toastHint("Générique passé");
                        } else showSkip(intro.optDouble(1));
                    }
                    else hideSkip();
                    // film : au générique de fin, « À regarder ensuite » comme Netflix
                    if (isFilmNow() && dur > 20 * 60000) {
                        double oF = entry == null ? 0 : entry.optDouble("outro", 0);
                        int win = oF > 0 && oF * 1000 < dur ? (int) (dur - oF * 1000) : creditsWindow(dur);
                        if (dur - pos <= win && video.isPlaying() && !endShown && !endDismissed) showEndPanel();
                        else if (dur - pos > win + 15000 && endShown) { hideEndPanel(); endDismissed = false; }
                    }
                }
                long now = System.currentTimeMillis();
                if (!trailerMode && now - lastSave > 5000 && pos > 0) {
                    lastSave = now;
                    Store.saveProgress(PlayerActivity.this, id, itemId, pos, dur);
                    // toutes les 30 s : la position part sur le PC (même compte sur le PC = même endroit)
                    if (now - lastPush > 30000) { lastPush = now; Store.pushProgressAsync(PlayerActivity.this); }
                }
            }
            h.postDelayed(this, 500);
        }
    };

    final Runnable hideControls = new Runnable() { public void run() { showControls(false); } };

    void scheduleHide() {
        h.removeCallbacks(hideControls);
        if (video.isPlaying() && panelBox.getVisibility() != View.VISIBLE) h.postDelayed(hideControls, 4000);
    }

    void showControls(boolean show) {
        if (locked && show) return;
        controlsShown = show;
        controls.animate().alpha(show ? 1f : 0f).setDuration(200).start();
        for (int i = 0; i < ((FrameLayout) controls).getChildCount(); i++)
            ((FrameLayout) controls).getChildAt(i).setVisibility(show ? View.VISIBLE : View.INVISIBLE);
        if (show) scheduleHide();
        hideSystemUi();
    }

    // ------------------------------------------------------------------ boutons
    void togglePlay() {
        if (!prepared) return;
        if (video.isPlaying()) {
            video.pause();
            playBtn.setType(IconView.PLAY);
            save();
            h.removeCallbacks(hideControls);
        } else {
            if (ended) { video.seekTo(0); ended = false; }
            video.start();
            playBtn.setType(IconView.PAUSE);
            scheduleHide();
        }
    }

    void seekBy(int ms) {
        if (!prepared) return;
        int dur = video.getDuration();
        int pos = Math.max(0, Math.min(dur > 0 ? dur - 500 : Integer.MAX_VALUE, video.getCurrentPosition() + ms));
        video.seekTo(pos);
        seekHint.setText(ms > 0 ? "+10 s" : "-10 s");
        seekHint.setVisibility(View.VISIBLE);
        h.removeCallbacks(hideHint);
        h.postDelayed(hideHint, 700);
        scheduleHide();
    }

    final Runnable hideHint = new Runnable() { public void run() { seekHint.setVisibility(View.GONE); } };

    float volAcc = 0;

    void changeBrightness(float d) {
        WindowManager.LayoutParams lp = getWindow().getAttributes();
        float cur = lp.screenBrightness < 0 ? 0.5f : lp.screenBrightness;
        cur = Math.max(0.02f, Math.min(1f, cur + d));
        lp.screenBrightness = cur;
        getWindow().setAttributes(lp);
        toastHint("☀  Luminosité " + Math.round(cur * 100) + " %");
    }

    void changeVolume(float d) {
        android.media.AudioManager am = (android.media.AudioManager) getSystemService(AUDIO_SERVICE);
        int max = am.getStreamMaxVolume(android.media.AudioManager.STREAM_MUSIC);
        volAcc += d * max;
        int steps = (int) volAcc;
        if (steps != 0) {
            volAcc -= steps;
            int v = Math.max(0, Math.min(max, am.getStreamVolume(android.media.AudioManager.STREAM_MUSIC) + steps));
            am.setStreamVolume(android.media.AudioManager.STREAM_MUSIC, v, 0);
        }
        int v = am.getStreamVolume(android.media.AudioManager.STREAM_MUSIC);
        toastHint("🔊  Volume " + Math.round(v * 100f / max) + " %");
    }

    // ---- image dans l'image : la vidéo continue dans une petite fenêtre
    boolean inPip = false;

    @Override
    protected void onUserLeaveHint() {
        super.onUserLeaveHint();
        if (Build.VERSION.SDK_INT >= 26 && prepared && video.isPlaying() && !trailerMode) {
            try {
                int vw = mp != null ? mp.getVideoWidth() : 16, vh = mp != null ? mp.getVideoHeight() : 9;
                if (vw <= 0 || vh <= 0) { vw = 16; vh = 9; }
                float r = (float) vw / vh;
                if (r > 2.39f) { vw = 239; vh = 100; } else if (r < 0.42f) { vw = 42; vh = 100; }
                enterPictureInPictureMode(new android.app.PictureInPictureParams.Builder()
                        .setAspectRatio(new android.util.Rational(vw, vh)).build());
            } catch (Exception ignored) { }
        }
    }

    @Override
    public void onPictureInPictureModeChanged(boolean isInPip, android.content.res.Configuration cfg) {
        super.onPictureInPictureModeChanged(isInPip, cfg);
        inPip = isInPip;
        if (isInPip) {
            showControls(false);
            subText.setTextSize(11);
        } else {
            subText.setTextSize(18);
            showControls(true);
        }
    }

    void toastHint(String t) {
        seekHint.setText(t);
        seekHint.setVisibility(View.VISIBLE);
        h.removeCallbacks(hideHint);
        h.postDelayed(hideHint, 900);
    }

    /** plusieurs mesures (une scène sombre fausserait la première) : on garde les bandes les plus fines vues */
    /** le PC mesure les bandes noires dans le fichier (ffmpeg) : fiable, et gardé pour regarder hors ligne */
    void loadBars(final String vid) {
        if (!Store.prefs(this).getBoolean("auto_bars", true)) return;
        String saved = Store.prefs(this).getString("bars_" + vid, "");
        if (!saved.isEmpty()) applyBarsJson(vid, saved);
        new Thread(new Runnable() { public void run() {
            try {
                final JSONObject o = Net.getJson(Store.baseUrl(PlayerActivity.this) + "/api/crop/" + android.net.Uri.encode(vid),
                        Store.code(PlayerActivity.this), 60000);   // la 1re analyse du film par le PC peut prendre ~20 s
                if (o.has("t")) {
                    Store.prefs(PlayerActivity.this).edit().putString("bars_" + vid, o.toString()).apply();
                    h.post(new Runnable() { public void run() { applyBarsJson(vid, o.toString()); } });
                }
            } catch (Exception ignored) { }
        } }).start();
    }

    void applyBarsJson(String vid, String json) {
        if (!vid.equals(id) || trailerMode) return;
        try {
            JSONObject o = new JSONObject(json);
            barT = (float) o.optDouble("t", 0); barB = (float) o.optDouble("b", 0);
            barL = (float) o.optDouble("l", 0); barR = (float) o.optDouble("r", 0);
            barsFromPc = true;
            applyZoom();
        } catch (Exception ignored) { }
    }

    void checkBars() {
        if (mp == null || trailerMode || isFinishing() || barsFromPc) return;
        if (!Store.prefs(this).getBoolean("auto_bars", true)) return;
        video.detectBars(new XVideo.Bars() {
            public void onBars(float t, float b, float l, float r) {
                // bandes symétriques seulement (une vraie image sombre d'un côté n'est pas une bande)
                float tb = Math.abs(t - b) < 0.03f ? Math.min(t, b) : 0, lr = Math.abs(l - r) < 0.03f ? Math.min(l, r) : 0;
                if (tb < 0.02f) tb = 0;
                if (lr < 0.02f) lr = 0;
                // sans le PC : on attend 3 mesures concordantes avant d'agrandir (une scène de nuit trompe)
                if (barChecks == 1) { candT = tb; candL = lr; return; }
                candT = Math.min(candT, tb); candL = Math.min(candL, lr);
                if (barChecks < 3) return;
                float nt = candT, nl = candL;
                if (Math.abs(nt - barT) > 0.004f || Math.abs(nl - barL) > 0.004f) {
                    barT = barB = nt; barL = barR = nl;
                    applyZoom();
                }
            }
        });
        barChecks++;
        if (barChecks < 6) h.postDelayed(barCheck, barChecks < 3 ? 6000 : 30000);
    }

    /** image entière sans les bandes noires incrustées ; en pinçant : remplit tout l'écran (coupe un peu les bords) */
    void applyZoom() {
        float sc = 1f;
        try {
            float W = root.getWidth(), H = root.getHeight();
            float sw = video.shownW(), sh = video.shownH();
            if (W > 0 && H > 0 && sw > 0 && sh > 0) {
                float cw = sw * (1 - barL - barR), ch = sh * (1 - barT - barB);   // partie utile du film à l'écran
                float fit = Math.min(W / cw, H / ch), cover = Math.max(W / cw, H / ch);
                String mode = zoomed ? "fill" : fitMode();
                float sx, sy;
                switch (mode) {
                    case "orig": sx = sy = 1f; break;
                    case "fill": sx = sy = Math.max(1f, cover); break;
                    case "stretch": sx = W / cw; sy = H / ch; break;
                    case "z110": sx = sy = Math.max(1f, fit) * 1.10f; break;
                    case "z125": sx = sy = Math.max(1f, fit) * 1.25f; break;
                    case "z150": sx = sy = Math.max(1f, fit) * 1.50f; break;
                    default: sx = sy = Math.max(1f, fit);       // « auto » : image entière, sans les bandes noires
                }
                video.setScaleX(sx);
                video.setScaleY(sy);
                return;
            }
        } catch (Exception ignored) { }
        video.setScaleX(sc);
        video.setScaleY(sc);
    }

    void applySpeed() {
        if (mp == null) return;
        try { mp.setSpeed(speed); } catch (Exception ignored) { }
        if (speedText != null) speedText.setText("Vitesse (" + fmtSpeed(speed) + "x)");
    }

    static String fmtSpeed(float s) {
        return s == (int) s ? String.valueOf((int) s) : String.valueOf(s).replace('.', ',');
    }

    // ------------------------------------------------------------------ panneaux
    LinearLayout openPanel(String title) {
        panelBox.removeAllViews();
        ScrollView sv = new ScrollView(this);
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(dp(24), dp(20), dp(24), dp(20));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xF2181818);
        bg.setCornerRadius(dp(8));
        sv.setBackground(bg);
        TextView t = label(title, 20, true);
        t.setPadding(0, 0, 0, dp(12));
        list.addView(t);
        sv.addView(list);
        sv.setClickable(true);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(dp(420), -1, Gravity.END);
        lp.setMargins(dp(20), dp(20), dp(20), dp(20));
        panelBox.addView(sv, lp);
        panelBox.setVisibility(View.VISIBLE);
        h.removeCallbacks(hideControls);
        return list;
    }

    void closePanel() {
        panelBox.setVisibility(View.GONE);
        scheduleHide();
        hideSystemUi();
    }

    TextView choice(LinearLayout list, String text, boolean selected, View.OnClickListener l) {
        TextView t = label((selected ? "✓  " : "     ") + text, 16, selected);
        t.setTextColor(selected ? Color.WHITE : 0xFFBBBBBB);
        t.setPadding(0, dp(11), 0, dp(11));
        if (l != null) t.setOnClickListener(l);
        list.addView(t, new LinearLayout.LayoutParams(-1, -2));
        return t;
    }

    void showEpisodes() {
        if (found == null || found[2] == null) return;
        LinearLayout list = openPanel(item.optString("title"));
        JSONArray seasons = item.optJSONArray("seasons");
        for (int s = 0; s < seasons.length(); s++) {
            JSONObject season = seasons.optJSONObject(s);
            if (seasons.length() > 1) {
                TextView st = label(season.optString("name"), 14, true);
                st.setTextColor(0xFF999999);
                st.setPadding(0, dp(14), 0, dp(4));
                list.addView(st);
            }
            JSONArray eps = season.optJSONArray("episodes");
            for (int e = 0; e < eps.length(); e++) {
                final JSONObject ep = eps.optJSONObject(e);
                boolean cur = ep.optString("id").equals(id);
                choice(list, ep.optInt("n") + ". " + ep.optString("title"), cur, new View.OnClickListener() {
                    public void onClick(View v) {
                        closePanel();
                        save();
                        video.stopPlayback();
                        load(ep.optString("id"));
                    }
                });
            }
        }
    }

    void showTracks() {
        LinearLayout list = openPanel("Audio et sous-titres");
        if (mp == null) { list.addView(label("La vidéo n'est pas encore prête.", 14, false)); return; }
        List<XVideo.Track> audio = mp.tracks(androidx.media3.common.C.TRACK_TYPE_AUDIO);
        List<XVideo.Track> subs = mp.tracks(androidx.media3.common.C.TRACK_TYPE_TEXT);
        TextView ah = label("Audio", 14, true);
        ah.setTextColor(0xFF999999);
        list.addView(ah);
        if (audio.isEmpty()) choice(list, "Langue d'origine", true, null);
        for (final XVideo.Track t : audio) {
            choice(list, t.label, t.selected, new View.OnClickListener() {
                public void onClick(View v) { mp.select(androidx.media3.common.C.TRACK_TYPE_AUDIO, t); closePanel(); }
            });
        }
        TextView sh = label("Sous-titres", 14, true);
        sh.setTextColor(0xFF999999);
        sh.setPadding(0, dp(16), 0, 0);
        list.addView(sh);
        boolean off = mp.subtitlesOff();
        boolean anySel = false;
        for (XVideo.Track t : subs) anySel |= t.selected;
        choice(list, "Désactivés", off || !anySel, new View.OnClickListener() {
            public void onClick(View v) {
                mp.select(androidx.media3.common.C.TRACK_TYPE_TEXT, null);
                subText.setText("");
                closePanel();
            }
        });
        for (final XVideo.Track t : subs) {
            choice(list, t.label, !off && t.selected, new View.OnClickListener() {
                public void onClick(View v) { mp.select(androidx.media3.common.C.TRACK_TYPE_TEXT, t); closePanel(); }
            });
        }
        TextView dbg = label("Son : " + mp.audioInfo() + "\n\nJournal :\n" + XVideo.lastLog(8), 11, false);
        dbg.setTextColor(0xFF777777);
        dbg.setPadding(0, dp(18), 0, 0);
        if (subs.isEmpty()) {
            TextView none = label("Cette vidéo n'a pas de sous-titres intégrés.", 13, false);
            none.setTextColor(0xFF999999);
            none.setPadding(0, dp(6), 0, 0);
            list.addView(none);
        }
        list.addView(dbg);
    }

    static String langName(String code, String fallback) {
        if (code == null || code.isEmpty() || "und".equals(code)) return fallback;
        try {
            String n = new Locale(code).getDisplayLanguage(Locale.FRENCH);
            if (n != null && !n.isEmpty() && !n.equalsIgnoreCase(code)) return n.substring(0, 1).toUpperCase(Locale.FRENCH) + n.substring(1);
        } catch (Exception ignored) { }
        return code;
    }

    // ------------------------------------------------------------------ barre stylée avec le logo
    void styleSeek(SeekBar sb) {
        float r = dp(4);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0x33FFFFFF); bg.setCornerRadius(r);
        GradientDrawable buf = new GradientDrawable();
        buf.setColor(0x55FFFFFF); buf.setCornerRadius(r);
        GradientDrawable fill = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
                new int[]{0xFF8A8A8A, 0xFFBDBDBD, 0xFFE6E6E6, 0xFFFFFFFF});
        fill.setCornerRadius(r);
        android.graphics.drawable.LayerDrawable ld = new android.graphics.drawable.LayerDrawable(new android.graphics.drawable.Drawable[]{
                bg, new android.graphics.drawable.ClipDrawable(buf, Gravity.START, android.graphics.drawable.ClipDrawable.HORIZONTAL),
                new android.graphics.drawable.ClipDrawable(fill, Gravity.START, android.graphics.drawable.ClipDrawable.HORIZONTAL)});
        ld.setId(0, android.R.id.background); ld.setId(1, android.R.id.secondaryProgress); ld.setId(2, android.R.id.progress);
        sb.setProgressDrawable(ld);
        if (Build.VERSION.SDK_INT >= 29) { sb.setMinHeight(dp(5)); sb.setMaxHeight(dp(5)); }
        if (Build.VERSION.SDK_INT >= 21) sb.setSplitTrack(false);
        android.graphics.drawable.Drawable th = logoThumb(dp(26));
        if (th != null) { sb.setThumb(th); sb.setThumbOffset(dp(13)); }
        else sb.getThumb().setColorFilter(RED, android.graphics.PorterDuff.Mode.SRC_IN);
        sb.setPadding(dp(16), dp(10), dp(16), dp(10));
    }

    android.graphics.drawable.Drawable logoThumb(int size) {
        try {
            java.io.InputStream in = getAssets().open("web/logo.png");
            android.graphics.Bitmap logo = android.graphics.BitmapFactory.decodeStream(in);
            in.close();
            if (logo == null) return null;
            int pad = dp(4), S = size + pad * 2;
            android.graphics.Bitmap out = android.graphics.Bitmap.createBitmap(S, S, android.graphics.Bitmap.Config.ARGB_8888);
            android.graphics.Canvas c = new android.graphics.Canvas(out);
            float cx = S / 2f, rad = size / 2f;
            android.graphics.Paint glow = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
            glow.setColor(0x66FFFFFF);
            c.drawCircle(cx, cx, rad + pad * 0.9f, glow);
            android.graphics.Paint black = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
            black.setColor(0xFF000000);
            c.drawCircle(cx, cx, rad, black);
            android.graphics.Paint pic = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG | android.graphics.Paint.FILTER_BITMAP_FLAG);
            android.graphics.BitmapShader sh = new android.graphics.BitmapShader(logo, android.graphics.Shader.TileMode.CLAMP, android.graphics.Shader.TileMode.CLAMP);
            android.graphics.Matrix mx = new android.graphics.Matrix();
            float sc = size / (float) Math.min(logo.getWidth(), logo.getHeight());
            mx.setScale(sc, sc);
            mx.postTranslate(cx - logo.getWidth() * sc / 2f, cx - logo.getHeight() * sc / 2f);
            sh.setLocalMatrix(mx);
            pic.setShader(sh);
            c.drawCircle(cx, cx, rad, pic);
            android.graphics.Paint ring = new android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG);
            ring.setStyle(android.graphics.Paint.Style.STROKE);
            ring.setStrokeWidth(dp(2));
            ring.setColor(RED);
            c.drawCircle(cx, cx, rad - dp(1), ring);
            return new android.graphics.drawable.BitmapDrawable(getResources(), out);
        } catch (Exception e) {
            return null;
        }
    }

    // ------------------------------------------------------------------ minuterie de veille
    final Runnable sleepTick = new Runnable() {
        public void run() {
            if (sleepAt <= 0) return;
            long left = sleepAt - System.currentTimeMillis();
            if (left <= 0) { sleepNow(); return; }
            if (sleepText != null) sleepText.setText("Minuterie (" + ((left + 59999) / 60000) + " min)");
            h.postDelayed(this, 15000);
        }
    };

    void sleepNow() {
        sleepAt = 0; sleepEndEp = false;
        h.removeCallbacks(sleepTick);
        try {
            if (video.isPlaying()) video.pause();
            if (!trailerMode) Store.saveProgress(this, id, itemId, video.getCurrentPosition(), video.getDuration());
        } catch (Exception ignored) { }
        h.removeCallbacks(countdownTick);
        if (countdown != null) countdown.setVisibility(View.GONE);
        playBtn.setType(IconView.PLAY);
        if (sleepText != null) sleepText.setText("Minuterie");
        centerMsg.setText("Minuterie terminée : lecture en pause.\nBonne nuit !");
        centerMsg.setVisibility(View.VISIBLE);
        showControls(true);
    }

    void setSleep(long minutes, boolean endEp) {
        h.removeCallbacks(sleepTick);
        sleepEndEp = endEp;
        sleepAt = minutes > 0 ? System.currentTimeMillis() + minutes * 60000 : 0;
        if (sleepText != null) sleepText.setText(endEp ? "Minuterie (fin de l'épisode)" : minutes > 0 ? "Minuterie (" + minutes + " min)" : "Minuterie");
        if (sleepAt > 0) h.postDelayed(sleepTick, 15000);
        toastHint(endEp ? "Pause à la fin de l'épisode" : minutes > 0 ? "Pause dans " + minutes + " min" : "Minuterie désactivée");
    }

    void showSleep() {
        LinearLayout list = openPanel("Minuterie de veille");
        boolean off = sleepAt <= 0 && !sleepEndEp;
        choice(list, "Désactivée", off, new View.OnClickListener() { public void onClick(View v) { setSleep(0, false); closePanel(); } });
        long[] mins = {15, 30, 45, 60, 90};
        for (final long m : mins) {
            choice(list, m < 60 ? m + " minutes" : m == 60 ? "1 heure" : "1 h 30", false, new View.OnClickListener() {
                public void onClick(View v) { setSleep(m, false); closePanel(); }
            });
        }
        choice(list, "Fin de l'épisode", sleepEndEp, new View.OnClickListener() { public void onClick(View v) { setSleep(0, true); closePanel(); } });
        if (sleepAt > 0) {
            TextView t = label("Pause dans " + Math.max(1, (sleepAt - System.currentTimeMillis() + 59999) / 60000) + " min", 13, false);
            t.setTextColor(0xFF999999);
            t.setPadding(0, dp(10), 0, 0);
            list.addView(t);
        }
    }

    TextView hdText;

    void updateHdLabel() {
        if (hdText == null) return;
        int src = video.sourceHeight();
        boolean on = XVideo.hdMode(this);
        hdText.setText(on ? (src > 0 && src >= 1000 ? (src >= 2000 ? "4K" : "1080p") : "HD 1080p") : (src > 0 ? src + "p" : "Originale"));
    }

    /** qualité façon Netflix : « HD 1080p » agrandit et rend plus net ce qui est en dessous de 1080p */
    void showQuality() {
        LinearLayout list = openPanel("Qualité de l'image");
        final int src = video.sourceHeight();
        final boolean on = XVideo.hdMode(this);
        String orig = src > 0 ? src + "p" : "taille du fichier";
        choice(list, "HD 1080p · image améliorée" + (src > 0 && src < 1000 ? "  (" + src + "p → 1080p)" : ""), on, new View.OnClickListener() {
            public void onClick(View v) { setHd(true); }
        });
        choice(list, "Originale · " + orig, !on, new View.OnClickListener() {
            public void onClick(View v) { setHd(false); }
        });
        TextView note = label(src >= 1000 ? "Cette vidéo est déjà en " + (src >= 2000 ? "4K" : "1080p") + " : elle est affichée telle quelle."
                : "HD 1080p : l'image est agrandie et les détails sont renforcés pendant la lecture, sans halo. Le fichier n'est pas modifié.", 12, false);
        note.setTextColor(0xFFA3A3A3);
        note.setPadding(dp(4), dp(10), dp(4), 0);
        list.addView(note);
    }

    void setHd(boolean on) {
        closePanel();
        if (on == XVideo.hdMode(this)) return;
        XVideo.setHdMode(this, on);
        video.reloadQuality();
        updateHdLabel();
        seekHint.setText(on ? "HD 1080p" : "Qualité originale");
        seekHint.setVisibility(View.VISIBLE);
        h.postDelayed(new Runnable() { public void run() { seekHint.setVisibility(View.GONE); } }, 1200);
    }

    String fitMode() { return Store.prefs(this).getString("fit_mode", "auto"); }

    /** taille de l'image, comme sur VLC (choix gardé pour les prochains films) */
    void showFit() {
        LinearLayout list = openPanel("Taille de l'image");
        String cur = zoomed ? "fill" : fitMode();
        String[][] modes = {
            {"auto", "Auto · image entière, sans bandes noires"},
            {"fill", "Remplir l'écran · coupe un peu les bords"},
            {"z110", "Zoom 110 %"},
            {"z125", "Zoom 125 %"},
            {"z150", "Zoom 150 %"},
            {"stretch", "Étirer · remplit tout, sans rien couper"},
            {"orig", "Original · comme le fichier, avec ses bandes"}};
        for (final String[] m : modes) {
            choice(list, m[1], m[0].equals(cur), new View.OnClickListener() {
                public void onClick(View v) {
                    Store.prefs(PlayerActivity.this).edit().putString("fit_mode", m[0]).apply();
                    zoomed = false;
                    closePanel();
                    applyZoom();
                    toastHint(m[1].split(" · ")[0]);
                }
            });
        }
        TextView note = label("Astuce : écarte deux doigts sur la vidéo pour remplir l'écran, pince pour revenir.", 12, false);
        note.setTextColor(0xFFA3A3A3);
        note.setPadding(dp(4), dp(10), dp(4), 0);
        list.addView(note);
    }

    void showSpeed() {
        LinearLayout list = openPanel("Vitesse de lecture");
        if (Build.VERSION.SDK_INT < 23) { list.addView(label("Pas disponible sur ce téléphone.", 14, false)); return; }
        float[] speeds = {0.5f, 0.75f, 1f, 1.25f, 1.5f, 2f};
        for (final float s : speeds) {
            choice(list, fmtSpeed(s) + "×" + (s == 1f ? " (normale)" : ""), s == speed, new View.OnClickListener() {
                public void onClick(View v) { speed = s; applySpeed(); closePanel(); }
            });
        }
    }

    // ------------------------------------------------------------------ fin
    void onEnded() {
        ended = true;
        if (trailerMode) { finish(); return; }
        int dur = video.getDuration();
        Store.saveProgress(this, id, itemId, dur, dur);
        playBtn.setType(IconView.PLAY);
        showControls(true);
        if (sleepEndEp) { sleepNow(); return; }
        if (isFilmNow()) { endDismissed = false; if (!endShown) showEndPanel(); return; }
        if (nextEp != null && !funOn("autoNext", true)) { nextShown = false; showNextCard(); return; }   // on attend qu'on appuie
        if (nextEp != null) {
            countdownLeft = 6;
            countdown.setVisibility(View.VISIBLE);
            h.post(countdownTick);
        }
    }

    final Runnable countdownTick = new Runnable() {
        public void run() {
            if (countdownLeft <= 0) { playNext(); return; }
            countdown.setText("Épisode suivant dans " + countdownLeft);
            countdownLeft--;
            h.postDelayed(this, 1000);
        }
    };

    void playNext() {
        if (nextEp == null) return;
        if (prepared && video.getDuration() > 0 && video.getDuration() - video.getCurrentPosition() < 60000)
            Store.saveProgress(this, id, itemId, video.getDuration(), video.getDuration());
        else save();
        ended = true;
        video.stopPlayback();
        load(nextEp.optString("id"));
    }

    void save() {
        if (prepared && !ended && !trailerMode) {
            Store.saveProgress(this, id, itemId, video.getCurrentPosition(), video.getDuration());
        }
    }

    void hideSystemUi() {
        root.setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    static String fmt(long ms) {
        long s = Math.max(0, ms / 1000);
        long hh = s / 3600, mm = (s % 3600) / 60, ss = s % 60;
        return hh > 0 ? String.format(Locale.FRANCE, "%d:%02d:%02d", hh, mm, ss)
                : String.format(Locale.FRANCE, "%d:%02d", mm, ss);
    }

    @Override
    public void onBackPressed() {
        if (locked) { lockOverlay.setAlpha(1f); return; }
        if (panelBox.getVisibility() == View.VISIBLE) { closePanel(); return; }
        super.onBackPressed();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemUi();
    }

    @Override
    protected void onPause() {
        super.onPause();
        save();
        Store.pushProgressAsync(this);
        if (Build.VERSION.SDK_INT >= 24 && isInPictureInPictureMode()) return;
        // on coupe toujours, même si le film charge encore : sinon il démarre en fond et on n'entend que le son
        video.held = true;
        video.pause();
        playBtn.setType(IconView.PLAY);
        h.removeCallbacks(countdownTick);
    }

    @Override
    protected void onResume() {
        super.onResume();
        video.held = false;
        if (!video.isPlaying()) playBtn.setType(IconView.PLAY);
    }

    @Override
    protected void onStop() {
        super.onStop();
        if (inPip) { save(); video.held = true; video.pause(); finish(); return; }   // fenêtre fermée
        if (!isChangingConfigurations()) { video.held = true; video.pause(); }
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        open = Math.max(0, open - 1);
        h.removeCallbacksAndMessages(null);
    }

    // ================================================================== fin de film, façon Netflix
    FrameLayout endPanel;
    View endFill;
    boolean endShown, endDismissed;

    boolean isFilmNow() { return item != null && "film".equals(item.optString("type")) && !trailerMode; }

    /** début du générique : 4 % du film, entre 1 min 30 et 5 min avant la fin */
    int creditsWindow(int dur) { return Math.max(90000, Math.min(300000, (int) (dur * 0.04))); }

    static String sagaKey(String t) {
        String s = (t == null ? "" : t).toLowerCase(Locale.ROOT).replaceAll("\\(.*?\\)", " ")
                .replaceAll("[:\\-–—.,!?']", " ").replaceAll("\\s+", " ").trim();
        return s.replaceAll("( (\\d+|ii|iii|iv|v|vi|vii|viii|ix|x))+$", "").replaceAll(" (partie|part|chapitre|chapter)$", "").trim();
    }

    static int sagaNum(String t) {
        String s = (t == null ? "" : t).toLowerCase(Locale.ROOT).replaceAll("\\(.*?\\)", " ").trim();
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(\\d+|ii|iii|iv|v|vi|vii|viii|ix|x)\\s*$").matcher(s);
        if (!m.find()) return 1;
        String g = m.group(1);
        String[] rom = {"", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"};
        for (int i = 1; i < rom.length; i++) if (rom[i].equals(g)) return i;
        try { int n = Integer.parseInt(g); return n > 0 && n < 50 ? n : 1; } catch (Exception e) { return 1; }
    }

    /** films à proposer : la suite de la saga d'abord, puis le même genre, puis ce que tu n'as pas vu */
    List<JSONObject> pickNext() {
        List<JSONObject> out = new ArrayList<>();
        JSONArray items = catalog == null ? null : catalog.optJSONArray("items");
        if (items == null || item == null) return out;
        final String saga = sagaKey(item.optString("title"));
        final int num = sagaNum(item.optString("title"));
        java.util.Set<String> genres = new java.util.HashSet<>();
        JSONArray g0 = item.optJSONArray("genres");
        if (g0 != null) for (int i = 0; i < g0.length(); i++) genres.add(g0.optString(i).toLowerCase(Locale.ROOT));
        final Map<String, Integer> score = new HashMap<>();
        for (int i = 0; i < items.length(); i++) {
            JSONObject it = items.optJSONObject(i);
            if (it == null || it.optString("id").equals(itemId)) continue;
            String ty = it.optString("type");
            if (!"film".equals(ty) && !"serie".equals(ty)) continue;
            if ("music".equals(it.optString("kind"))) continue;
            int sc = 0;
            boolean same = !saga.isEmpty() && saga.equals(sagaKey(it.optString("title")));
            if (same) { int n = sagaNum(it.optString("title")); sc += n > num ? 1000 - (n - num) * 10 : 200; }
            JSONArray g = it.optJSONArray("genres");
            if (g != null) for (int k = 0; k < g.length(); k++) if (genres.contains(g.optString(k).toLowerCase(Locale.ROOT))) sc += 40;
            sc += "film".equals(ty) ? (Store.watched(this, it.optString("id")) ? -60 : 20) : 10;
            sc += (int) (Math.random() * 15);                 // un peu de variété, comme Netflix
            score.put(it.optString("id"), sc);
            out.add(it);
        }
        java.util.Collections.sort(out, new java.util.Comparator<JSONObject>() {
            public int compare(JSONObject a, JSONObject b) { return score.get(b.optString("id")) - score.get(a.optString("id")); }
        });
        return out.size() > 10 ? new ArrayList<>(out.subList(0, 10)) : out;
    }

    void setPoster(final android.widget.ImageView iv, final JSONObject it) {
        final String pid = it.optString("id");
        File f = Store.imageFile(this, pid, it.optString("img"));
        if (f.isFile()) { iv.setImageURI(Uri.fromFile(f)); return; }
        final String base = Store.baseUrl(this);
        final String code = Store.code(this);
        if (base.isEmpty()) return;
        new Thread(new Runnable() { public void run() {
            try {
                java.net.HttpURLConnection con = Net.open(base + "/img/" + pid + "?c=" + Uri.encode(code), code, 6000);
                final android.graphics.Bitmap b = android.graphics.BitmapFactory.decodeStream(con.getInputStream());
                if (b != null) h.post(new Runnable() { public void run() { iv.setImageBitmap(b); } });
            } catch (Exception ignored) { }
        } }).start();
    }

    View endButton(String text, boolean primary, View.OnClickListener l) {
        TextView b = label(text, 15, true);
        b.setShadowLayer(0, 0, 0, 0);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(22), 0, dp(22), 0);
        GradientDrawable d = new GradientDrawable();
        d.setCornerRadius(dp(4));
        if (primary) { d.setColor(0xFFFFFFFF); b.setTextColor(0xFF000000); }
        else { d.setColor(0x33FFFFFF); d.setStroke(dp(1), 0x66FFFFFF); }
        b.setBackground(d);
        b.setOnClickListener(l);
        return b;
    }

    void showEndPanel() {
        if (endShown || !isFilmNow()) return;
        final List<JSONObject> picks = pickNext();
        if (picks.isEmpty()) return;
        endShown = true;
        if (nextCard != null) hideNextCard();
        showControls(false);
        final JSONObject first = picks.get(0);
        final boolean sagaNext = sagaKey(first.optString("title")).equals(sagaKey(item.optString("title")))
                && sagaNum(first.optString("title")) > sagaNum(item.optString("title"));
        float W = root.getWidth(), H = root.getHeight();
        final float k = 0.44f;

        // la vidéo se range en haut à gauche (le générique continue)
        video.setPivotX(0);
        video.setPivotY(0);
        video.animate().scaleX(video.getScaleX() * k).scaleY(video.getScaleY() * k)
                .translationX(dp(18)).translationY(dp(18)).setDuration(450).start();

        endPanel = new FrameLayout(this);
        endPanel.setAlpha(0f);
        // grande image du titre proposé, fondue dans le noir (comme sur Netflix)
        android.widget.ImageView art = new android.widget.ImageView(this);
        art.setScaleType(android.widget.ImageView.ScaleType.CENTER_CROP);
        art.setAlpha(0.45f);
        setPoster(art, first);
        FrameLayout.LayoutParams ap = new FrameLayout.LayoutParams((int) (W * (1 - k)), (int) (H * 0.78f), Gravity.END | Gravity.TOP);
        endPanel.addView(art, ap);
        View shadeL = new View(this);
        shadeL.setBackground(new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[]{0xFF000000, 0xCC000000, 0x22000000}));
        endPanel.addView(shadeL, new FrameLayout.LayoutParams((int) (W * (1 - k)), (int) (H * 0.78f), Gravity.END | Gravity.TOP));
        View shadeB = new View(this);
        shadeB.setBackground(new GradientDrawable(GradientDrawable.Orientation.BOTTOM_TOP, new int[]{0xFF000000, 0xEE000000, 0x00000000}));
        endPanel.addView(shadeB, new FrameLayout.LayoutParams(-1, (int) (H * 0.55f), Gravity.BOTTOM));
        // toucher la petite vidéo = regarder le générique
        View mini = new View(this);
        mini.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { endDismissed = true; hideEndPanel(); } });
        endPanel.addView(mini, new FrameLayout.LayoutParams((int) (W * k) + dp(18), (int) (H * k) + dp(18)));

        // à droite : le film proposé
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        boolean firstSerie = "serie".equals(first.optString("type"));
        TextView up = label(sagaNext ? "LA SUITE" : firstSerie ? "SÉRIE  ·  À REGARDER ENSUITE" : "À REGARDER ENSUITE", 12, true);
        up.setTextColor(0xFFB3B3B3);
        up.setLetterSpacing(0.15f);
        col.addView(up);
        TextView tt = label(first.optString("title"), 24, true);
        tt.setMaxLines(2);
        tt.setPadding(0, dp(4), 0, dp(2));
        col.addView(tt);
        StringBuilder meta = new StringBuilder();
        if (!first.optString("year").isEmpty()) meta.append(first.optString("year"));
        JSONArray gg = first.optJSONArray("genres");
        if (gg != null && gg.length() > 0) meta.append(meta.length() > 0 ? "  ·  " : "").append(gg.optString(0));
        if (first.optInt("minutes") > 0) meta.append(meta.length() > 0 ? "  ·  " : "").append(first.optInt("minutes") / 60 > 0
                ? (first.optInt("minutes") / 60) + " h " + String.format(Locale.ROOT, "%02d", first.optInt("minutes") % 60) : first.optInt("minutes") + " min");
        TextView mt = label(meta.toString(), 13, false);
        mt.setTextColor(0xFFBBBBBB);
        col.addView(mt);
        if (!first.optString("desc").isEmpty()) {
            TextView ds = label(first.optString("desc"), 13, false);
            ds.setMaxLines(3);
            ds.setEllipsize(android.text.TextUtils.TruncateAt.END);
            ds.setPadding(0, dp(8), 0, 0);
            col.addView(ds);
        }
        LinearLayout btns = new LinearLayout(this);
        btns.setPadding(0, dp(14), 0, 0);
        FrameLayout playB = new FrameLayout(this);
        GradientDrawable pd = new GradientDrawable();
        pd.setColor(0xFF9A9A9A);
        pd.setCornerRadius(dp(4));
        playB.setBackground(pd);
        playB.setClipToOutline(true);
        View fill = new View(this);
        fill.setBackgroundColor(0xFFFFFFFF);
        fill.setPivotX(0);
        fill.setScaleX(sagaNext ? 0f : 1f);
        playB.addView(fill, new FrameLayout.LayoutParams(-1, -1));
        TextView pl = label(firstSerie ? "▶  Regarder la série" : "▶  Lecture", 15, true);
        pl.setShadowLayer(0, 0, 0, 0);
        pl.setTextColor(0xFF000000);
        pl.setGravity(Gravity.CENTER);
        playB.addView(pl, new FrameLayout.LayoutParams(-1, -1));
        playB.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playPick(first); } });
        btns.addView(playB, new LinearLayout.LayoutParams(dp(firstSerie ? 200 : 150), dp(44)));
        LinearLayout.LayoutParams gl = new LinearLayout.LayoutParams(-2, dp(44));
        gl.setMargins(dp(10), 0, 0, 0);
        btns.addView(endButton("Regarder le générique", false, new View.OnClickListener() {
            public void onClick(View v) { endDismissed = true; hideEndPanel(); } }), gl);
        col.addView(btns);
        FrameLayout.LayoutParams cp = new FrameLayout.LayoutParams((int) (W - W * k - dp(70)), -2);
        cp.leftMargin = (int) (W * k) + dp(46);
        cp.topMargin = dp(26);
        endPanel.addView(col, cp);

        // en bas : une rangée d'autres films
        if (picks.size() > 1) {
            LinearLayout bottomBox = new LinearLayout(this);
            bottomBox.setOrientation(LinearLayout.VERTICAL);
            TextView more = label("Plus de titres à découvrir", 15, true);
            more.setPadding(dp(18), 0, 0, dp(6));
            bottomBox.addView(more);
            android.widget.HorizontalScrollView hs = new android.widget.HorizontalScrollView(this);
            hs.setHorizontalScrollBarEnabled(false);
            LinearLayout row = new LinearLayout(this);
            row.setPadding(dp(14), 0, dp(14), 0);
            int ph = (int) Math.max(dp(90), Math.min(dp(150), H - H * k - dp(18) - dp(60)));
            int pw = ph * 2 / 3;
            for (int i = 1; i < picks.size(); i++) {
                final JSONObject it = picks.get(i);
                FrameLayout cardv = new FrameLayout(this);
                GradientDrawable ib = new GradientDrawable();
                ib.setColor(0xFF2A2A2A);
                ib.setCornerRadius(dp(4));
                cardv.setBackground(ib);
                cardv.setClipToOutline(true);
                android.widget.ImageView iv = new android.widget.ImageView(this);
                iv.setScaleType(android.widget.ImageView.ScaleType.CENTER_CROP);
                cardv.addView(iv, new FrameLayout.LayoutParams(-1, -1));
                setPoster(iv, it);
                if ("serie".equals(it.optString("type"))) {          // petit « SÉRIE » rouge, comme le N de Netflix
                    TextView bd = label("SÉRIE", 9, true);
                    bd.setShadowLayer(0, 0, 0, 0);
                    bd.setPadding(dp(5), dp(2), dp(5), dp(2));
                    bd.setBackgroundColor(0xFFFFFFFF);
                    bd.setTextColor(0xFF000000);
                    FrameLayout.LayoutParams bl = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START);
                    bl.setMargins(dp(4), dp(4), 0, 0);
                    cardv.addView(bd, bl);
                }
                cardv.setContentDescription(it.optString("title"));
                cardv.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playPick(it); } });
                LinearLayout.LayoutParams ip = new LinearLayout.LayoutParams(pw, ph);
                ip.setMargins(dp(4), 0, dp(4), 0);
                row.addView(cardv, ip);
            }
            hs.addView(row);
            bottomBox.addView(hs);
            FrameLayout.LayoutParams bp = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM);
            bp.bottomMargin = dp(16);
            endPanel.addView(bottomBox, bp);
        }
        root.addView(endPanel, new FrameLayout.LayoutParams(-1, -1));
        endPanel.animate().alpha(1f).setDuration(450).start();

        // la suite de la saga se lance toute seule (comme Netflix)
        endFill = fill;
        if (sagaNext) {
            fill.animate().scaleX(1f).setDuration(15000).setInterpolator(new android.view.animation.LinearInterpolator())
                    .withEndAction(new Runnable() { public void run() { if (endShown && !isFinishing()) playPick(first); } }).start();
        }
    }

    void hideEndPanel() {
        if (endFill != null) endFill.animate().cancel();
        endFill = null;
        if (endPanel != null) { root.removeView(endPanel); endPanel = null; }
        endShown = false;
        video.animate().cancel();
        video.setTranslationX(0);
        video.setTranslationY(0);
        video.setPivotX(root.getWidth() / 2f);
        video.setPivotY(root.getHeight() / 2f);
        applyZoom();
    }

    /** série : l'épisode où on en était (ou le premier pas encore vu) */
    String startEpisode(JSONObject serie) {
        JSONArray ss = serie.optJSONArray("seasons");
        String first = null;
        if (ss == null) return null;
        for (int i = 0; i < ss.length(); i++) {
            JSONArray eps = ss.optJSONObject(i).optJSONArray("episodes");
            if (eps == null) continue;
            for (int e = 0; e < eps.length(); e++) {
                String eid = eps.optJSONObject(e).optString("id");
                if (first == null) first = eid;
                if (!Store.watched(this, eid)) return eid;
            }
        }
        return first;
    }

    void playPick(JSONObject it) {
        String target = "serie".equals(it.optString("type")) ? startEpisode(it) : it.optString("id");
        if (target == null) return;
        if (prepared && video.getDuration() > 0) Store.saveProgress(this, id, itemId, video.getDuration(), video.getDuration());
        hideEndPanel();
        ended = true;
        video.stopPlayback();
        load(target);
    }

    // ================================================================== « Passer l'intro »
    TextView skipBtn;
    double skipTo;

    void showSkip(double to) {
        skipTo = to;
        if (skipBtn == null) {
            skipBtn = label("Passer le générique", 16, true);
            skipBtn.setShadowLayer(0, 0, 0, 0);
            skipBtn.setGravity(Gravity.CENTER);
            skipBtn.setPadding(dp(22), dp(12), dp(22), dp(12));
            GradientDrawable d = new GradientDrawable();
            d.setColor(0x99141414);
            d.setStroke(dp(2), 0xE6FFFFFF);
            d.setCornerRadius(dp(4));
            skipBtn.setBackground(d);
            skipBtn.setOnClickListener(new View.OnClickListener() { public void onClick(View v) {
                video.seekTo((int) (skipTo * 1000));
                hideSkip();
            } });
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.END);
            lp.setMargins(0, 0, dp(28), dp(96));
            root.addView(skipBtn, lp);
            skipBtn.setAlpha(0f);
        }
        if (skipBtn.getVisibility() != View.VISIBLE || skipBtn.getAlpha() < 1f) {
            skipBtn.setVisibility(View.VISIBLE);
            skipBtn.bringToFront();
            skipBtn.animate().alpha(1f).setDuration(250).start();
        }
    }

    void hideSkip() {
        if (skipBtn != null && skipBtn.getVisibility() == View.VISIBLE) skipBtn.setVisibility(View.GONE);
    }
}
