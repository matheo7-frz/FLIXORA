package com.math0235.flixora;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.View;

/** Icônes blanches dessinées (pas d'émojis), style lecteur Netflix. */
public class IconView extends View {

    static final int PLAY = 1, PAUSE = 2, BACK10 = 3, FWD10 = 4, VOLUME = 5, MUTE = 6, NEXT = 7,
            EPISODES = 8, SUBS = 9, SPEED = 10, FULL = 11, FULL_EXIT = 12, BACK = 13, LOCK = 14, UNLOCK = 15, TIMER = 16, HD = 17, ASPECT = 18;

    int type;
    final Paint stroke = new Paint(Paint.ANTI_ALIAS_FLAG);
    final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);

    public IconView(Context c, int type) {
        super(c);
        this.type = type;
        stroke.setColor(0xFFFFFFFF);
        stroke.setStyle(Paint.Style.STROKE);
        stroke.setStrokeCap(Paint.Cap.ROUND);
        stroke.setStrokeJoin(Paint.Join.ROUND);
        fill.setColor(0xFFFFFFFF);
        fill.setStyle(Paint.Style.FILL);
        text.setColor(0xFFFFFFFF);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.DEFAULT_BOLD);
        setClickable(true);
        setLayerType(LAYER_TYPE_SOFTWARE, null);
    }

    void setType(int t) { type = t; invalidate(); }

    void setColor(int c) { stroke.setColor(c); fill.setColor(c); text.setColor(c); invalidate(); }

    boolean shadow = true;

    @Override
    protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight();
        float s = Math.min(w, h);
        float u = s / 24f;                       // grille de 24 unités, comme les icônes Material
        c.save();
        c.translate((w - s) / 2f, (h - s) / 2f);
        stroke.setStrokeWidth(2f * u);
        if (shadow) {
            stroke.setShadowLayer(3 * u, 0, 0, 0x88000000);
            fill.setShadowLayer(3 * u, 0, 0, 0x88000000);
        } else {
            stroke.clearShadowLayer();
            fill.clearShadowLayer();
        }
        Path p = new Path();
        switch (type) {
            case PLAY:
                p.moveTo(6 * u, 3.5f * u); p.lineTo(20.5f * u, 12 * u); p.lineTo(6 * u, 20.5f * u); p.close();
                c.drawPath(p, fill);
                break;
            case PAUSE:
                c.drawRect(5 * u, 3.5f * u, 9.5f * u, 20.5f * u, fill);
                c.drawRect(14.5f * u, 3.5f * u, 19 * u, 20.5f * u, fill);
                break;
            case BACK10:
            case FWD10: {
                boolean back = type == BACK10;
                RectF r = new RectF(3 * u, 3.5f * u, 21 * u, 21.5f * u);
                c.drawArc(r, back ? 250 : -70, back ? -320 : 320, false, stroke);
                float ax = back ? 8.6f * u : 15.4f * u, ay = 4.2f * u;
                Path a = new Path();
                if (back) { a.moveTo(ax + 3.2f * u, ay - 2.6f * u); a.lineTo(ax, ay); a.lineTo(ax + 3.4f * u, ay + 2.4f * u); }
                else { a.moveTo(ax - 3.2f * u, ay - 2.6f * u); a.lineTo(ax, ay); a.lineTo(ax - 3.4f * u, ay + 2.4f * u); }
                c.drawPath(a, stroke);
                text.setTextSize(8.5f * u);
                c.drawText("10", 12 * u, 15.6f * u, text);
                break;
            }
            case VOLUME:
            case MUTE:
                p.moveTo(3 * u, 9 * u); p.lineTo(7 * u, 9 * u); p.lineTo(12 * u, 4.5f * u);
                p.lineTo(12 * u, 19.5f * u); p.lineTo(7 * u, 15 * u); p.lineTo(3 * u, 15 * u); p.close();
                c.drawPath(p, fill);
                if (type == VOLUME) {
                    c.drawArc(new RectF(10 * u, 8 * u, 18 * u, 16 * u), -50, 100, false, stroke);
                    c.drawArc(new RectF(9.5f * u, 4.5f * u, 22 * u, 19.5f * u), -50, 100, false, stroke);
                } else {
                    c.drawLine(15.5f * u, 9 * u, 21.5f * u, 15 * u, stroke);
                    c.drawLine(21.5f * u, 9 * u, 15.5f * u, 15 * u, stroke);
                }
                break;
            case NEXT:
                p.moveTo(4.5f * u, 4.5f * u); p.lineTo(16 * u, 12 * u); p.lineTo(4.5f * u, 19.5f * u); p.close();
                c.drawPath(p, stroke);
                c.drawLine(19.5f * u, 4.5f * u, 19.5f * u, 19.5f * u, stroke);
                break;
            case EPISODES:
                c.drawRoundRect(new RectF(3 * u, 9 * u, 17 * u, 20 * u), 1.5f * u, 1.5f * u, stroke);
                c.drawLine(6 * u, 6 * u, 20 * u, 6 * u, stroke);
                c.drawLine(20 * u, 6 * u, 20 * u, 16.5f * u, stroke);
                c.drawLine(9 * u, 3 * u, 21.5f * u, 3 * u, stroke);
                break;
            case SUBS:
                p.moveTo(3 * u, 4.5f * u); p.lineTo(21 * u, 4.5f * u); p.lineTo(21 * u, 17 * u);
                p.lineTo(10 * u, 17 * u); p.lineTo(6.5f * u, 20.5f * u); p.lineTo(6.5f * u, 17 * u);
                p.lineTo(3 * u, 17 * u); p.close();
                c.drawPath(p, stroke);
                c.drawLine(6.5f * u, 9 * u, 11.5f * u, 9 * u, stroke);
                c.drawLine(14 * u, 9 * u, 17.5f * u, 9 * u, stroke);
                c.drawLine(6.5f * u, 12.8f * u, 9.5f * u, 12.8f * u, stroke);
                c.drawLine(12 * u, 12.8f * u, 17.5f * u, 12.8f * u, stroke);
                break;
            case SPEED:
                c.drawArc(new RectF(2.5f * u, 4 * u, 21.5f * u, 23 * u), 160, 220, false, stroke);
                c.drawLine(12 * u, 13.5f * u, 16.5f * u, 8.5f * u, stroke);
                c.drawCircle(12 * u, 13.5f * u, 1.6f * u, fill);
                break;
            case FULL:
            case FULL_EXIT: {
                float a = 3.5f * u, b = 9 * u, e = 20.5f * u, f = 15 * u;
                if (type == FULL) {
                    c.drawLine(a, b, a, a, stroke); c.drawLine(a, a, b, a, stroke);
                    c.drawLine(f, a, e, a, stroke); c.drawLine(e, a, e, b, stroke);
                    c.drawLine(a, f, a, e, stroke); c.drawLine(a, e, b, e, stroke);
                    c.drawLine(f, e, e, e, stroke); c.drawLine(e, e, e, f, stroke);
                } else {
                    c.drawLine(a, b, b, b, stroke); c.drawLine(b, b, b, a, stroke);
                    c.drawLine(f, a, f, b, stroke); c.drawLine(f, b, e, b, stroke);
                    c.drawLine(a, f, b, f, stroke); c.drawLine(b, f, b, e, stroke);
                    c.drawLine(f, e, f, f, stroke); c.drawLine(f, f, e, f, stroke);
                }
                break;
            }
            case LOCK:
            case UNLOCK: {
                c.drawRoundRect(new RectF(5 * u, 11 * u, 19 * u, 21 * u), 2 * u, 2 * u, stroke);
                RectF arc = new RectF(8 * u, 4 * u, 16 * u, 13 * u);
                if (type == LOCK) {
                    c.drawArc(arc, 180, 180, false, stroke);
                    c.drawLine(8 * u, 8.5f * u, 8 * u, 11 * u, stroke);
                    c.drawLine(16 * u, 8.5f * u, 16 * u, 11 * u, stroke);
                } else {
                    c.drawArc(new RectF(12 * u, 3 * u, 20 * u, 12 * u), 180, 180, false, stroke);
                    c.drawLine(20 * u, 7.5f * u, 20 * u, 9 * u, stroke);
                    c.drawLine(12 * u, 7.5f * u, 12 * u, 11 * u, stroke);
                }
                c.drawCircle(12 * u, 16 * u, 1.4f * u, fill);
                break;
            }
            case TIMER: {
                // lune + petit « z »
                android.graphics.Path m = new android.graphics.Path();
                m.addCircle(11 * u, 13 * u, 8 * u, android.graphics.Path.Direction.CW);
                android.graphics.Path cut = new android.graphics.Path();
                cut.addCircle(15.5f * u, 9.5f * u, 7 * u, android.graphics.Path.Direction.CW);
                m.op(cut, android.graphics.Path.Op.DIFFERENCE);
                c.drawPath(m, stroke);
                c.drawLine(16 * u, 15 * u, 21 * u, 15 * u, stroke);
                c.drawLine(21 * u, 15 * u, 16 * u, 20.5f * u, stroke);
                c.drawLine(16 * u, 20.5f * u, 21 * u, 20.5f * u, stroke);
                break;
            }
            case ASPECT: {
                stroke.setStrokeWidth(1.8f * u);
                c.drawRoundRect(new RectF(2.5f * u, 5 * u, 21.5f * u, 19 * u), 2 * u, 2 * u, stroke);
                c.drawLine(6 * u, 8.5f * u, 6 * u, 11 * u, stroke); c.drawLine(6 * u, 8.5f * u, 8.5f * u, 8.5f * u, stroke);
                c.drawLine(18 * u, 15.5f * u, 18 * u, 13 * u, stroke); c.drawLine(18 * u, 15.5f * u, 15.5f * u, 15.5f * u, stroke);
                break;
            }
            case HD: {
                stroke.setStrokeWidth(1.8f * u);
                c.drawRoundRect(new RectF(2 * u, 5 * u, 22 * u, 19 * u), 2.5f * u, 2.5f * u, stroke);
                text.setTextSize(8.6f * u);
                c.drawText("HD", 12 * u, 15.1f * u, text);
                break;
            }
            case BACK:
                c.drawLine(4 * u, 12 * u, 20.5f * u, 12 * u, stroke);
                c.drawLine(4 * u, 12 * u, 10.5f * u, 5.5f * u, stroke);
                c.drawLine(4 * u, 12 * u, 10.5f * u, 18.5f * u, stroke);
                break;
        }
        c.restore();
    }
}
