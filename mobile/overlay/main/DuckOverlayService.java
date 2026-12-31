package com.dreamakerl.littlerubberduck;

import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.graphics.PixelFormat;
import android.os.*;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.view.*;
import com.getcapacitor.PluginCall;
import java.io.IOException;

/** A single touchable duck window. It never takes focus from the app behind it. */
public final class DuckOverlayService extends Service {
    private static final String STORE = "floating_duck", CHANNEL = "duck_overlay", STOP = "hide_duck";
    private static volatile DuckOverlayService instance;
    private WindowManager windows;
    private WindowManager.LayoutParams layout;
    private DuckView duck;
    private SharedPreferences prefs;
    private int startX, startY, slop;
    private float downX, downY;
    private boolean dragging, cancelled;

    static boolean running() { return instance != null; }

    static void configure(Context context, PluginCall call) {
        // Only copy appearance and feedback preferences. Never pass chat or AI configuration.
        SharedPreferences.Editor edit = context.getSharedPreferences(STORE, MODE_PRIVATE).edit();
        for (String key : new String[]{"coat", "headwear", "facewear", "neckwear"}) {
            String value = call.getString(key, "");
            if (value.matches("[a-z_]{1,24}")) edit.putString(key, value);
        }
        edit.putBoolean("animated", call.getBoolean("animated", false))
            .putBoolean("quack", call.getBoolean("quack", false))
            .putBoolean("sound", call.getBoolean("sound", true))
            .putInt("size", Math.min(136, Math.max(64, call.getInt("size", 96)))).apply();
        if (instance != null) instance.refresh();
    }

    static void updateVisibility() {
        DuckOverlayService service = instance;
        if (service == null) return;
        if (!Settings.canDrawOverlays(service)) {
            service.stopSelf();
            return;
        }
        service.duck.setVisibility(MainActivity.visible ? View.GONE : View.VISIBLE);
    }

    private Intent openApp() {
        return new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK |
                Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
    }

    private Notification notification() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL, "桌面小鸭", NotificationManager.IMPORTANCE_LOW);
            channel.setShowBadge(false);
            getSystemService(NotificationManager.class).createNotificationChannel(channel);
        }
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent home = PendingIntent.getActivity(this, 1, openApp(), flags);
        PendingIntent stop = PendingIntent.getService(this, 2,
                new Intent(this, DuckOverlayService.class).setAction(STOP), flags);
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL) : new Notification.Builder(this);
        return builder.setSmallIcon(R.drawable.ic_duck).setOngoing(true)
                .setContentTitle("桌面小鸭正在陪你").setContentText("轻点互动 · 拖动换位置 · 长按回到应用")
                .setContentIntent(home).addAction(R.drawable.ic_duck, "收起小鸭", stop).build();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if ((intent != null && STOP.equals(intent.getAction())) || Build.VERSION.SDK_INT < 23
                || !Settings.canDrawOverlays(this)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        try {
            startForeground(201, notification());
            if (duck == null) {
                prefs = getSharedPreferences(STORE, MODE_PRIVATE);
                windows = getSystemService(WindowManager.class);
                int type = Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                        : WindowManager.LayoutParams.TYPE_PHONE;
                layout = new WindowManager.LayoutParams(type, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE |
                        WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL, PixelFormat.TRANSLUCENT);
                layout.gravity = Gravity.TOP | Gravity.LEFT;
                layout.setTitle("DuckCompanion");
                duck = new DuckView(this);
                slop = ViewConfiguration.get(this).getScaledTouchSlop();
                duck.setOnTouchListener(this::onTouch);
                duck.setVisibility(MainActivity.visible ? View.GONE : View.VISIBLE);
                position();
                windows.addView(duck, layout);
                instance = this;
            }
            refresh();
        } catch (RuntimeException unavailable) {
            stopSelf();
            return START_NOT_STICKY;
        }
        return START_STICKY;
    }

    private void refresh() {
        try {
            duck.configure(prefs);
            position();
            windows.updateViewLayout(duck, layout);
        } catch (IOException | RuntimeException unavailable) {
            stopSelf();
        }
    }

    private int maxX() { return Math.max(0, getResources().getDisplayMetrics().widthPixels - layout.width); }
    private int maxY() { return Math.max(0, getResources().getDisplayMetrics().heightPixels - layout.height); }

    private void position() {
        DisplayMetrics display = getResources().getDisplayMetrics();
        layout.width = layout.height = Math.round(prefs.getInt("size", 96) * display.density);
        layout.x = Math.round(maxX() * prefs.getFloat("x", .94f));
        layout.y = Math.round(maxY() * prefs.getFloat("y", .74f));
    }

    @Override public void onConfigurationChanged(Configuration config) {
        super.onConfigurationChanged(config);
        if (duck != null && duck.isAttachedToWindow()) {
            position();
            windows.updateViewLayout(duck, layout);
        }
    }

    private final Runnable longPress = () -> {
        cancelled = true;
        duck.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
        startActivity(openApp());
    };

    private boolean onTouch(View view, MotionEvent event) {
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                duck.pressed();
                downX = event.getRawX();
                downY = event.getRawY();
                startX = layout.x;
                startY = layout.y;
                dragging = cancelled = false;
                view.postDelayed(longPress, ViewConfiguration.getLongPressTimeout());
                return true;
            case MotionEvent.ACTION_MOVE:
            case MotionEvent.ACTION_UP:
                if (cancelled) return true;
                float dx = event.getRawX() - downX, dy = event.getRawY() - downY;
                boolean released = event.getActionMasked() == MotionEvent.ACTION_UP;
                if (Math.hypot(dx, dy) >= slop) dragging = true;
                if (dragging || released) view.removeCallbacks(longPress);
                if (dragging) {
                    layout.x = Math.max(0, Math.min(maxX(), startX + Math.round(dx)));
                    layout.y = Math.max(0, Math.min(maxY(), startY + Math.round(dy)));
                    windows.updateViewLayout(view, layout);
                    if (released) prefs.edit().putFloat("x", layout.x / (float) Math.max(1, maxX()))
                            .putFloat("y", layout.y / (float) Math.max(1, maxY())).apply();
                } else if (released) view.performClick();
                return true;
            case MotionEvent.ACTION_POINTER_DOWN:
            case MotionEvent.ACTION_CANCEL:
                view.removeCallbacks(longPress);
                cancelled = true;
        }
        return true;
    }

    @Override public void onDestroy() {
        instance = null;
        if (duck != null) {
            duck.removeCallbacks(longPress);
            if (duck.getParent() != null) windows.removeViewImmediate(duck);
            duck.release();
        }
        stopForeground(true);
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
