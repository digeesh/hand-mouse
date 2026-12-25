package com.gesturemouse.mobile;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public class MainActivity extends Activity {
    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView status;
    private Button start;
    private final Runnable refresh = new Runnable() {
        public void run() { update(); handler.postDelayed(this, 500); }
    };
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private TextView label(String text, int size, int color) {
        TextView v = new TextView(this);
        v.setText(text); v.setTextSize(size); v.setTextColor(color);
        v.setPadding(0, dp(8), 0, dp(8)); return v;
    }
    private Button button(String text, Runnable action) {
        Button b = new Button(this); b.setText(text); b.setOnClickListener(v -> action.run()); return b;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(0xff0b1020);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(24), dp(24), dp(24), dp(24));
        scroll.addView(box); setContentView(scroll);
        box.addView(label("GestureMouse", 32, 0xffb56aff));
        box.addView(label("Hand gesture control", 19, Color.WHITE));
        box.addView(label("Use your front camera to move a pointer and tap on your Android screen. Camera frames stay on this device.", 15, 0xffbdc7df));
        status = label("", 15, 0xff81baff); box.addView(status);
        box.addView(button("Enable accessibility service", this::showAccessibilityDisclosure));
        start = button("Start hand tracking", () -> {
            if (TrackingService.running) { stopService(new Intent(this, TrackingService.class)); return; }
            if (GestureAccessibility.instance == null) { status.setText("Enable GestureMouse in Accessibility settings first."); return; }
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{Manifest.permission.CAMERA}, 1); return;
            }
            begin();
        });
        box.addView(start);
        box.addView(label("Open palm  ·  Move\nPinch thumb + index  ·  Tap\nTwo fingers held  ·  Long press\nFist, move, open  ·  Drag\nThree fingers moving vertically  ·  Scroll", 16, Color.WHITE));
        box.addView(label("Keep your hand in front of the camera. Use the floating Stop button or notification to end tracking.", 14, 0xffbdc7df));
        box.addView(button("Privacy policy", () -> startActivity(new Intent(Intent.ACTION_VIEW,
            Uri.parse("https://gesturemouse-mcrm.onrender.com/privacy.html")))));
    }
    private void showAccessibilityDisclosure() {
        new AlertDialog.Builder(this)
            .setTitle("Accessibility access")
            .setMessage("GestureMouse uses Android Accessibility to perform taps, long presses, swipes and drags where you point with your hand. It displays a pointer over other apps. It does not read screen content. Camera frames are processed on this device. You can stop tracking or disable the service in Android Settings at any time.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Agree and open Settings", (dialog, which) ->
                startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)))
            .show();
    }
    private void begin() {
        if (GestureAccessibility.instance != null) {
            try { startForegroundService(new Intent(this, TrackingService.class)); }
            catch (RuntimeException e) { status.setText("Could not start camera service."); }
        }
    }
    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(request, permissions, results);
        if (request == 1 && results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) begin();
    }
    private void update() {
        boolean ready = GestureAccessibility.instance != null;
        status.setText((ready ? "Accessibility enabled" : "Accessibility service is off") +
            "\n" + (TrackingService.running ? TrackingService.status : "Camera stopped"));
        start.setText(TrackingService.running ? "Stop tracking" : "Start hand tracking");
    }
    @Override protected void onResume() { super.onResume(); handler.post(refresh); }
    @Override protected void onPause() { handler.removeCallbacks(refresh); super.onPause(); }
}
