package com.math0235.flixora;

import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    static volatile boolean plein = false;
    static MainActivity moi;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(MiseAJourPlugin.class);
        super.onCreate(savedInstanceState);
        moi = this;
        getWindow().getDecorView().setBackgroundColor(Color.BLACK);
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams a = getWindow().getAttributes();
            a.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(a);
        }
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        View wv = getBridge().getWebView();
        // hors film : l'appli reste sous l'heure et au-dessus des boutons ; en film : tout l'écran
        ViewCompat.setOnApplyWindowInsetsListener(wv, (v, ins) -> {
            Insets i = plein ? Insets.NONE : ins.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout());
            ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) v.getLayoutParams();
            lp.setMargins(i.left, i.top, i.right, i.bottom);
            v.setLayoutParams(lp);
            return WindowInsetsCompat.CONSUMED;
        });
        ViewCompat.requestApplyInsets(wv);
    }

    static void pleinEcran(boolean on) {
        final MainActivity a = moi;
        if (a == null) return;
        a.runOnUiThread(() -> {
            plein = on;
            WindowInsetsControllerCompat c = WindowCompat.getInsetsController(a.getWindow(), a.getWindow().getDecorView());
            if (on) {
                c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                c.hide(WindowInsetsCompat.Type.systemBars());
            } else {
                c.show(WindowInsetsCompat.Type.systemBars());
            }
            ViewCompat.requestApplyInsets(a.getBridge().getWebView());
        });
    }
}
