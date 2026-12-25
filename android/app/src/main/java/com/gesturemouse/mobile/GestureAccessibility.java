package com.gesturemouse.mobile;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.view.Gravity;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.widget.TextView;
import android.view.View;

public class GestureAccessibility extends AccessibilityService {
    public static volatile GestureAccessibility instance;
    private final Handler main = new Handler(Looper.getMainLooper());
    private WindowManager wm;
    private View cursor;
    private TextView stop;
    private WindowManager.LayoutParams cursorParams;
    private float width, height, x, y;
    private boolean visible, busy;
    private long lastAction;
    @Override protected void onServiceConnected() { instance = this; wm = (WindowManager)getSystemService(WINDOW_SERVICE); }
    @Override public void onAccessibilityEvent(AccessibilityEvent event) {}
    @Override public void onInterrupt() {}
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private GradientDrawable shape(int color, int radius) {
        GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(dp(radius)); return d;
    }
    public void showControls() {
        if (visible || wm == null) return;
        try {
            DisplayMetrics metrics = new DisplayMetrics();
            wm.getDefaultDisplay().getRealMetrics(metrics);
            width = metrics.widthPixels; height = metrics.heightPixels;
            cursor = new View(this); cursor.setBackground(shape(0xffa64cff, 20));
            cursorParams = new WindowManager.LayoutParams(dp(20), dp(20),
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE |
                    WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT);
            cursorParams.gravity = Gravity.TOP | Gravity.LEFT;
            cursor.setVisibility(View.INVISIBLE); wm.addView(cursor, cursorParams);
            stop = new TextView(this); stop.setText("Stop GestureMouse"); stop.setTextColor(Color.WHITE);
            stop.setPadding(dp(12), dp(8), dp(12), dp(8)); stop.setBackground(shape(0xff7033c7, 20));
            stop.setOnClickListener(v -> stopTracking());
            WindowManager.LayoutParams p = new WindowManager.LayoutParams(-2, -2,
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
            p.gravity = Gravity.TOP | Gravity.RIGHT; p.y = dp(40); wm.addView(stop, p); visible = true;
        } catch (RuntimeException e) { hideControls(); stopTracking(); }
    }
    public void hideControls() {
        if (wm != null) {
            if (cursor != null) try { wm.removeView(cursor); } catch (RuntimeException ignored) {}
            if (stop != null) try { wm.removeView(stop); } catch (RuntimeException ignored) {}
        }
        cursor = null; stop = null; visible = false;
    }
    public void move(float nx, float ny) {
        if (!visible) return;
        x = Math.max(dp(2), Math.min(width-dp(2), nx*width));
        y = Math.max(dp(2), Math.min(height-dp(2), ny*height));
        cursorParams.x = (int)x-dp(10); cursorParams.y = (int)y-dp(10);
        cursor.setVisibility(View.VISIBLE);
        try { wm.updateViewLayout(cursor, cursorParams); } catch (RuntimeException ignored) {}
    }
    public void lost() { if (cursor != null) cursor.setVisibility(View.INVISIBLE); }
    private void stroke(Path path, long duration) {
        long now = android.os.SystemClock.uptimeMillis();
        if (!visible || busy || now-lastAction < 180) return;
        busy = true; lastAction = now;
        GestureDescription gesture = new GestureDescription.Builder().addStroke(
            new GestureDescription.StrokeDescription(path, 0, duration)).build();
        boolean sent = dispatchGesture(gesture, new GestureResultCallback() {
            @Override public void onCompleted(GestureDescription g) { busy = false; }
            @Override public void onCancelled(GestureDescription g) { busy = false; }
        }, null);
        if (!sent) busy = false;
    }
    public void tap(boolean longPress) {
        Path path = new Path(); path.moveTo(x, y); stroke(path, longPress ? 700 : 70);
    }
    public void scroll(float delta) {
        Path path = new Path(); path.moveTo(width*.5f, height*.5f);
        path.lineTo(width*.5f, Math.max(dp(20), Math.min(height-dp(20), height*.5f+delta*height)));
        stroke(path, 300);
    }
    public void drag(float sx, float sy, float ex, float ey) {
        if (!visible || busy) return;
        busy = true;
        float ax = Math.max(1, Math.min(width-1, sx*width)), ay = Math.max(1, Math.min(height-1, sy*height));
        float bx = Math.max(1, Math.min(width-1, ex*width)), by = Math.max(1, Math.min(height-1, ey*height));
        Path hold = new Path(); hold.moveTo(ax, ay);
        GestureDescription.StrokeDescription first = new GestureDescription.StrokeDescription(hold, 0, 550, true);
        boolean sent = dispatchGesture(new GestureDescription.Builder().addStroke(first).build(), new GestureResultCallback() {
            @Override public void onCompleted(GestureDescription g) {
                if (!visible) { busy = false; return; }
                Path path = new Path(); path.moveTo(ax, ay); path.lineTo(bx, by);
                GestureDescription.StrokeDescription next = first.continueStroke(path, 0, 300, false);
                boolean ok = dispatchGesture(new GestureDescription.Builder().addStroke(next).build(),
                    new GestureResultCallback() {
                        @Override public void onCompleted(GestureDescription d) { busy = false; }
                        @Override public void onCancelled(GestureDescription d) { busy = false; }
                    }, null);
                if (!ok) busy = false;
            }
            @Override public void onCancelled(GestureDescription g) { busy = false; }
        }, null);
        if (!sent) busy = false;
    }
    private void stopTracking() { stopService(new Intent(this, TrackingService.class)); }
    @Override public boolean onUnbind(Intent intent) {
        stopTracking(); hideControls(); instance = null; return super.onUnbind(intent);
    }
    @Override public void onDestroy() { hideControls(); if (instance == this) instance = null; super.onDestroy(); }
}
