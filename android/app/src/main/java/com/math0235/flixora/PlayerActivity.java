package com.math0235.flixora;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.TypedValue;
import android.view.GestureDetector;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.VideoView;

import org.json.JSONObject;

import java.io.File;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

/** Lecteur plein écran façon Netflix : reprise auto, ±10 s, épisode suivant. */
public class PlayerActivity extends Activity {

    static final int RED = 0xFFE50914;

    FrameLayout root;
    VideoView video;
    View controls;
    TextView titleView, subView, playBtn, timeView, durView, nextBtn, centerMsg, seekHint, countdown;
    SeekBar seek;
    final Handler h = new Handler(Looper.getMainLooper());

    JSONObject catalog;
    String id, itemId;
    JSONObject entry, item, nextEp;
    boolean prepared = false, dragging = false, controlsShown = true, ended = false;
    long lastSave = 0;
    int countdownLeft = 0;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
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

    TextView label(String text, float sp, boolean bold) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextColor(Color.WHITE);
        t.setTextSize(sp);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setShadowLayer(6, 0, 1, 0xAA000000);
        return t;
    }

    TextView button(String text, float sp) {
        TextView t = label(text, sp, true);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(14), dp(8), dp(14), dp(8));
        t.setClickable(true);
        return t;
    }

    void buildUi() {
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);

        video = new VideoView(this);
        root.addView(video, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));

        // ---- couche des contrôles
        FrameLayout ctl = new FrameLayout(this);
        GradientDrawable shade = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{0xCC000000, 0x00000000, 0x00000000, 0xDD000000});
        ctl.setBackground(shade);
        controls = ctl;

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.setPadding(dp(12), dp(14), dp(24), 0);
        TextView back = button("←", 26);
        back.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { finish(); } });
        top.addView(back);
        LinearLayout titles = new LinearLayout(this);
        titles.setOrientation(LinearLayout.VERTICAL);
        titleView = label("", 18, true);
        titleView.setSingleLine(true);
        subView = label("", 13, false);
        subView.setTextColor(0xFFCCCCCC);
        subView.setSingleLine(true);
        titles.addView(titleView);
        titles.addView(subView);
        top.addView(titles, new LinearLayout.LayoutParams(0, -2, 1));
        ctl.addView(top, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));

        LinearLayout middle = new LinearLayout(this);
        middle.setGravity(Gravity.CENTER);
        TextView rew = button("↺ 10", 22);
        rew.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { seekBy(-10000); } });
        playBtn = button("❚❚", 34);
        playBtn.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { togglePlay(); } });
        TextView fwd = button("10 ↻", 22);
        fwd.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { seekBy(10000); } });
        LinearLayout.LayoutParams mlp = new LinearLayout.LayoutParams(-2, -2);
        mlp.setMargins(dp(34), 0, dp(34), 0);
        middle.addView(rew, mlp);
        middle.addView(playBtn, mlp);
        middle.addView(fwd, mlp);
        ctl.addView(middle, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));

        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.VERTICAL);
        bottom.setPadding(dp(20), 0, dp(20), dp(14));
        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        timeView = label("0:00", 13, true);
        seek = new SeekBar(this);
        seek.setMax(1000);
        seek.getProgressDrawable().setColorFilter(RED, android.graphics.PorterDuff.Mode.SRC_IN);
        seek.getThumb().setColorFilter(RED, android.graphics.PorterDuff.Mode.SRC_IN);
        durView = label("0:00", 13, true);
        bar.addView(timeView);
        bar.addView(seek, new LinearLayout.LayoutParams(0, -2, 1));
        bar.addView(durView);
        bottom.addView(bar);
        LinearLayout actions = new LinearLayout(this);
        actions.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        nextBtn = button("Épisode suivant  ▶▶", 14);
        nextBtn.setVisibility(View.GONE);
        nextBtn.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playNext(); } });
        actions.addView(nextBtn);
        bottom.addView(actions);
        ctl.addView(bottom, new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM));
        root.addView(ctl, new FrameLayout.LayoutParams(-1, -1));

        seekHint = label("", 26, true);
        seekHint.setVisibility(View.GONE);
        root.addView(seekHint, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));

        centerMsg = label("", 16, false);
        centerMsg.setGravity(Gravity.CENTER);
        centerMsg.setPadding(dp(40), 0, dp(40), 0);
        centerMsg.setVisibility(View.GONE);
        root.addView(centerMsg, new FrameLayout.LayoutParams(-1, -2, Gravity.CENTER));

        countdown = button("", 15);
        GradientDrawable cd = new GradientDrawable();
        cd.setColor(0xEEFFFFFF);
        cd.setCornerRadius(dp(4));
        countdown.setBackground(cd);
        countdown.setTextColor(Color.BLACK);
        countdown.setShadowLayer(0, 0, 0, 0);
        countdown.setVisibility(View.GONE);
        countdown.setOnClickListener(new View.OnClickListener() { public void onClick(View v) { playNext(); } });
        FrameLayout.LayoutParams clp = new FrameLayout.LayoutParams(-2, -2, Gravity.BOTTOM | Gravity.END);
        clp.setMargins(0, 0, dp(28), dp(80));
        root.addView(countdown, clp);

        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int p, boolean fromUser) {
                if (fromUser && prepared) timeView.setText(fmt((long) video.getDuration() * p / 1000));
            }
            public void onStartTrackingTouch(SeekBar s) { dragging = true; h.removeCallbacks(hideControls); }
            public void onStopTrackingTouch(SeekBar s) {
                dragging = false;
                if (prepared) video.seekTo((int) ((long) video.getDuration() * s.getProgress() / 1000));
                scheduleHide();
            }
        });

        final GestureDetector gd = new GestureDetector(this, new GestureDetector.SimpleOnGestureListener() {
            public boolean onDown(MotionEvent e) { return true; }
            public boolean onSingleTapConfirmed(MotionEvent e) { showControls(!controlsShown); return true; }
            public boolean onDoubleTap(MotionEvent e) {
                boolean right = e.getX() > root.getWidth() / 2f;
                seekBy(right ? 10000 : -10000);
                return true;
            }
        });
        ctl.setOnTouchListener(new View.OnTouchListener() { public boolean onTouch(View v, MotionEvent e) { return gd.onTouchEvent(e); } });

        video.setOnPreparedListener(new MediaPlayer.OnPreparedListener() { public void onPrepared(MediaPlayer mp) {
            prepared = true;
            centerMsg.setVisibility(View.GONE);
            long pos = trailerMode ? 0 : Store.savedPosition(PlayerActivity.this, id);
            int dur = video.getDuration();
            if (pos > 5000 && (dur <= 0 || pos < dur - 20000)) video.seekTo((int) pos);
            video.start();
            playBtn.setText("❚❚");
            durView.setText(fmt(dur));
            scheduleHide();
        } });
        video.setOnCompletionListener(new MediaPlayer.OnCompletionListener() { public void onCompletion(MediaPlayer mp) { onEnded(); } });
        video.setOnErrorListener(new MediaPlayer.OnErrorListener() { public boolean onError(MediaPlayer mp, int what, int extra) {
            if (trailerMode) {
                centerMsg.setText("Bande-annonce indisponible (il faut internet).");
                centerMsg.setVisibility(View.VISIBLE);
                showControls(true);
                return true;
            }
            centerMsg.setText("Impossible de lire cette vidéo.\nLe format n'est peut-être pas pris en charge par ce téléphone "
                    + "(conseil : MP4 en H.264 avec son AAC).");
            centerMsg.setVisibility(View.VISIBLE);
            showControls(true);
            return true;
        } });

        setContentView(root);
        hideSystemUi();
    }

    void load(String newId) {
        prepared = false;
        ended = false;
        countdown.setVisibility(View.GONE);
        h.removeCallbacks(countdownTick);
        id = newId;
        JSONObject[] found = Store.findVideo(catalog, id);
        if (found == null) {
            centerMsg.setText("Vidéo introuvable");
            centerMsg.setVisibility(View.VISIBLE);
            return;
        }
        entry = found[0];
        item = found[1];
        itemId = item.optString("id");
        boolean isFilm = "film".equals(item.optString("type"));
        if (isFilm) {
            titleView.setText(item.optString("title"));
            subView.setText(item.optString("year"));
        } else {
            titleView.setText(item.optString("title"));
            String sn = found[2] != null ? "S" + found[2].optInt("n") + ":É" + entry.optInt("n") : "";
            subView.setText(sn + "  " + entry.optString("title"));
        }
        nextEp = isFilm ? null : Store.nextEpisode(catalog, id);
        nextBtn.setVisibility(nextEp != null ? View.VISIBLE : View.GONE);

        File local = Store.localMedia(this, entry);
        if (local != null) {
            video.setVideoURI(Uri.fromFile(local));
        } else {
            // pas encore copié : on essaie de le lire directement depuis le PC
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
                    : "Lecture depuis ton PC…\n(la vidéo n'est pas encore copiée sur le téléphone)");
            centerMsg.setVisibility(View.VISIBLE);
            video.setVideoURI(Uri.parse(base + "/media/" + id + "?c=" + Uri.encode(Store.code(this))), headers);
        }
        h.removeCallbacks(tick);
        h.post(tick);
    }

    boolean trailerMode = false;

    /** bande-annonce : lue sur internet, rien n'est enregistré */
    void loadTrailer(String url, String title) {
        trailerMode = true;
        id = "";
        titleView.setText(title == null ? "" : title);
        subView.setText("Bande-annonce");
        nextBtn.setVisibility(View.GONE);
        centerMsg.setText("Chargement de la bande-annonce…");
        centerMsg.setVisibility(View.VISIBLE);
        video.setVideoURI(Uri.parse(url));
        h.removeCallbacks(tick);
        h.post(tick);
    }

    final Runnable tick = new Runnable() {
        public void run() {
            if (prepared && !dragging) {
                int pos = video.getCurrentPosition();
                int dur = video.getDuration();
                if (dur > 0) seek.setProgress((int) ((long) pos * 1000 / dur));
                timeView.setText(fmt(pos));
                long now = System.currentTimeMillis();
                if (!trailerMode && now - lastSave > 5000 && pos > 0) {
                    lastSave = now;
                    Store.saveProgress(PlayerActivity.this, id, itemId, pos, dur);
                }
            }
            h.postDelayed(this, 500);
        }
    };

    final Runnable hideControls = new Runnable() { public void run() { showControls(false); } };

    void scheduleHide() {
        h.removeCallbacks(hideControls);
        if (video.isPlaying()) h.postDelayed(hideControls, 3500);
    }

    void showControls(boolean show) {
        controlsShown = show;
        controls.animate().alpha(show ? 1f : 0f).setDuration(180).start();
        for (int i = 0; i < ((FrameLayout) controls).getChildCount(); i++) {
            ((FrameLayout) controls).getChildAt(i).setVisibility(show ? View.VISIBLE : View.INVISIBLE);
        }
        if (show) scheduleHide();
        hideSystemUi();
    }

    void togglePlay() {
        if (!prepared) return;
        if (video.isPlaying()) {
            video.pause();
            playBtn.setText("▶");
            save();
            h.removeCallbacks(hideControls);
        } else {
            if (ended) { video.seekTo(0); ended = false; }
            video.start();
            playBtn.setText("❚❚");
            scheduleHide();
        }
    }

    void seekBy(int ms) {
        if (!prepared) return;
        int dur = video.getDuration();
        int pos = Math.max(0, Math.min(dur > 0 ? dur - 500 : Integer.MAX_VALUE, video.getCurrentPosition() + ms));
        video.seekTo(pos);
        seekHint.setText(ms > 0 ? "+10 s  ↻" : "↺  -10 s");
        seekHint.setVisibility(View.VISIBLE);
        h.removeCallbacks(hideHint);
        h.postDelayed(hideHint, 700);
    }

    final Runnable hideHint = new Runnable() { public void run() { seekHint.setVisibility(View.GONE); } };

    void onEnded() {
        ended = true;
        if (trailerMode) { finish(); return; }
        int dur = video.getDuration();
        Store.saveProgress(this, id, itemId, dur, dur);
        playBtn.setText("▶");
        showControls(true);
        if (nextEp != null) {
            countdownLeft = 6;
            countdown.setVisibility(View.VISIBLE);
            h.post(countdownTick);
        }
    }

    final Runnable countdownTick = new Runnable() {
        public void run() {
            if (countdownLeft <= 0) { playNext(); return; }
            countdown.setText("▶  Épisode suivant dans " + countdownLeft);
            countdownLeft--;
            h.postDelayed(this, 1000);
        }
    };

    void playNext() {
        if (nextEp == null) return;
        save();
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
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemUi();
    }

    @Override
    protected void onPause() {
        super.onPause();
        save();
        if (video.isPlaying()) {
            video.pause();
            playBtn.setText("▶");
        }
        h.removeCallbacks(countdownTick);
    }

    @Override
    protected void onDestroy() {
        super.onDestroy();
        h.removeCallbacksAndMessages(null);
    }
}
