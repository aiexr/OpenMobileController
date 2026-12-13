package org.opencontroller.android;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.graphics.Typeface;
import android.util.SparseIntArray;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class ControllerActivity extends Activity {
    private static final String[] KEYS = {"KeyD", "KeyF", "KeyJ", "KeyK"};
    private final SparseIntArray fingers = new SparseIntArray();
    private final int[] held = new int[4];
    private final TextView[] pads = new TextView[4];
    private ControllerBridge bridge;
    private TextView status;
    private TextView pairCode;
    private int generation;
    private boolean connected;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setDecorFitsSystemWindows(false);
        WindowInsetsController bars = getWindow().getInsetsController();
        if (bars != null) {
            bars.hide(WindowInsets.Type.systemBars());
            bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        }
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackgroundColor(Color.rgb(16, 21, 30));
        panel.setOnApplyWindowInsetsListener((view, insets) -> {
            android.graphics.Insets safe = insets.getInsets(WindowInsets.Type.displayCutout());
            view.setPadding(safe.left + dp(10), safe.top + dp(6), safe.right + dp(10), safe.bottom + dp(8));
            return insets;
        });
        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(4), dp(5), dp(4), dp(8));
        LinearLayout identity = new LinearLayout(this);
        identity.setOrientation(LinearLayout.VERTICAL);
        identity.addView(label("OpenController · 4K", 16));
        status = label("USB listener paused", 13);
        identity.addView(status);
        header.addView(identity, new LinearLayout.LayoutParams(0, -2, 1));
        pairCode = label("", 16);
        pairCode.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        pairCode.setTextColor(Color.rgb(116, 230, 203));
        header.addView(pairCode);
        panel.addView(header, new LinearLayout.LayoutParams(-1, -2));

        LinearLayout surface = new LinearLayout(this);
        surface.setMotionEventSplittingEnabled(false);
        for (int i = 0; i < KEYS.length; ++i) {
            pads[i] = label(KEYS[i].substring(3), 28);
            pads[i].setGravity(Gravity.CENTER);
            pads[i].setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
            LinearLayout.LayoutParams column = new LinearLayout.LayoutParams(0, -1, 1);
            column.setMargins(dp(2), 0, dp(2), 0);
            surface.addView(pads[i], column);
            refresh(i);
        }
        surface.setOnTouchListener((view, event) -> touch(view, event));
        panel.addView(surface, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(panel);
    }

    @Override protected void onResume() {
        super.onResume();
        final int active = ++generation;
        bridge = new ControllerBridge(ControllerBridge.PORT, (message, paired) -> runOnUiThread(() -> {
            if (generation != active) return;
            if (connected != paired) clear(false);
            connected = paired;
            status.setText(message);
        }));
        pairCode.setText("Pair  " + bridge.code());
        status.setText("Starting USB listener…");
        bridge.start();
    }

    @Override protected void onPause() {
        ++generation;
        closeBridge();
        super.onPause();
    }

    private void closeBridge() {
        if (bridge != null) bridge.stop();
        bridge = null;
        connected = false;
        clear(false);
        status.setText("USB listener paused");
    }

    private TextView label(String text, int size) {
        TextView v = new TextView(this);
        v.setText(text);
        v.setTextSize(size);
        v.setTextColor(Color.WHITE);
        return v;
    }

    private int dp(int size) { return Math.round(getResources().getDisplayMetrics().density * size); }

    private void refresh(int lane) {
        pads[lane].setBackgroundColor(held[lane] > 0 ? Color.rgb(77, 178, 154) : Color.rgb(37, 47, 64));
        pads[lane].setTextColor(held[lane] > 0 ? Color.BLACK : Color.WHITE);
    }

    private void clear(boolean emit) {
        fingers.clear();
        for (int lane = 0; lane < KEYS.length; lane++) {
            held[lane] = 0;
            refresh(lane);
        }
        if (emit && bridge != null) bridge.releaseAll();
    }

    private boolean touch(View surface, MotionEvent event) {
        int index = event.getActionIndex();
        int id = event.getPointerId(index);
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: case MotionEvent.ACTION_POINTER_DOWN:
                if (surface.getWidth() <= 0 || fingers.indexOfKey(id) >= 0) break;
                int lane = Math.max(0, Math.min(3, (int) (event.getX(index) * 4 / surface.getWidth())));
                fingers.put(id, lane);
                if (held[lane]++ == 0) {
                    refresh(lane);
                    if (bridge != null && connected) bridge.key(KEYS[lane], true);
                }
                break;
            case MotionEvent.ACTION_UP: case MotionEvent.ACTION_POINTER_UP:
                int released = fingers.get(id, -1);
                if (released >= 0) {
                    fingers.delete(id);
                    if (--held[released] == 0) {
                        refresh(released);
                        if (bridge != null && connected) bridge.key(KEYS[released], false);
                    }
                }
                break;
            case MotionEvent.ACTION_CANCEL:
                clear(true);
                break;
            default: break; // Fingers stay on their original lanes, as with fixed touch mode on iOS.
        }
        return true;
    }
}
