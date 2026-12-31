package com.dreamakerl.littlerubberduck;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.AssetFileDescriptor;
import android.graphics.*;
import android.media.AudioAttributes;
import android.media.SoundPool;
import android.os.SystemClock;
import android.view.View;
import java.io.IOException;
import java.io.InputStream;
import java.util.HashMap;
import java.util.Map;

/** Draw the same PNG layers or 12-frame sprite sheets as the in-app duck. */
final class DuckView extends View {
    private final Map<String, Bitmap> layers = new HashMap<>();
    private final Paint paint = new Paint(Paint.FILTER_BITMAP_FLAG);
    private final Rect src = new Rect(), dst = new Rect();
    private final Runnable reset = () -> expression("");
    private final SoundPool sound = new SoundPool.Builder().setMaxStreams(12)
            .setAudioAttributes(new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).build();
    private int sample;
    private boolean enabled, quack, animated;
    private String coat, neck, face, head, expression = "";

    DuckView(Context context) {
        super(context);
        setOnClickListener(v -> react());
        try (AssetFileDescriptor fd = context.getAssets().openFd("public/assets/quack.wav")) {
            sample = sound.load(fd, 1);
        } catch (IOException ignored) {
            // Visual feedback remains available without audio.
        }
    }

    void configure(SharedPreferences prefs) throws IOException {
        enabled = prefs.getBoolean("sound", true);
        quack = prefs.getBoolean("quack", false);
        setContentDescription(quack ? "小黄鸭，轻点叫一声，长按回到应用" : "小黄鸭，轻点摸头，长按回到应用");
        boolean gif = prefs.getBoolean("animated", false);
        if (animated != gif) layers.clear();
        animated = gif;
        coat = "coat_" + prefs.getString("coat", "yellow");
        neck = "neck_" + prefs.getString("neckwear", "none");
        head = "head_" + prefs.getString("headwear", "none");
        face = "face_" + prefs.getString("facewear", "none");
        String[] wanted = {coat, coat + "_happy", coat + "_quack", neck, head, face};
        layers.keySet().retainAll(java.util.Arrays.asList(wanted));
        for (String key : wanted) {
            if (key.endsWith("_none") || layers.containsKey(key)) continue;
            String file = animated ? "gif_sheets/" + key + "_sheet.png" : "png/" + key + ".png";
            try (InputStream in = getContext().getAssets().open("public/assets/wardrobe/" + file)) {
                Bitmap bitmap = BitmapFactory.decodeStream(in);
                if (bitmap == null) throw new IOException("Invalid wardrobe layer");
                layers.put(key, bitmap);
            }
        }
        expression("");
    }

    private void expression(String next) {
        removeCallbacks(reset);
        expression = next;
        invalidate();
    }

    void pressed() {
        if (expression.equals("_quack")) expression("");
    }

    private void react() {
        if (quack && enabled && sample != 0) sound.play(sample, .5f, .5f, 1, 0, 1f);
        expression(quack ? "_quack" : "_happy");
        postDelayed(reset, quack ? 150 : 2000);
    }

    private void drawLayer(Canvas canvas, String key, int frame) {
        Bitmap layer = layers.get(key);
        if (layer == null) return;
        int n = layer.getHeight();
        src.set(frame * n, 0, (frame + 1) * n, n);
        canvas.drawBitmap(layer, src, dst, paint);
    }

    @Override protected void onDraw(Canvas canvas) {
        int frame = animated ? (int) ((SystemClock.uptimeMillis() / 50) % 12) : 0;
        dst.set(0, 0, getWidth(), getHeight());
        drawLayer(canvas, coat + expression, frame);
        drawLayer(canvas, neck, frame);
        boolean opaque = "face_sunglasses".equals(face) || "face_pixel_shades".equals(face);
        if (!opaque || !expression.equals("_happy")) drawLayer(canvas, face, frame);
        drawLayer(canvas, head, frame);
        if (animated && isShown()) postInvalidateDelayed(50);
    }

    void release() {
        removeCallbacks(reset);
        sound.release();
        layers.clear();
    }
}
