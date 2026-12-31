package com.dreamakerl.littlerubberduck;

import android.app.Instrumentation;
import android.content.Intent;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.View;
import android.view.inspector.WindowInspector;
import android.view.WindowManager;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class OverlayTest {
    private final Instrumentation inst = InstrumentationRegistry.getInstrumentation();
    private MainActivity activity;

    private String js(String code) throws Exception {
        ArrayBlockingQueue<String> result = new ArrayBlockingQueue<>(1);
        inst.runOnMainSync(() -> activity.getBridge().getWebView().evaluateJavascript(code, result::offer));
        return result.poll(5, TimeUnit.SECONDS);
    }

    private View floatingWindow() {
        for (View view : WindowInspector.getGlobalWindowViews()) {
            if (view instanceof DuckView) return view;
        }
        return null;
    }

    private void touch(long down, int action, int x, int y) {
        MotionEvent e = MotionEvent.obtain(down, SystemClock.uptimeMillis(), action, x, y, 0);
        inst.sendPointerSync(e);
        e.recycle();
    }

    @Test public void homeScreenCompanion() throws Exception {
        activity = (MainActivity) inst.startActivitySync(new Intent(inst.getTargetContext(), MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        String ready = "document.getElementById('overlay-card')?.hidden === false";
        for (int i = 0; i < 60 && !"true".equals(js(ready)); i++) SystemClock.sleep(250);
        assertEquals("Native settings card", "true", js(ready));
        js("document.querySelector('[name=duck-mode][value=gif]').click();" +
           "document.querySelector('[name=tap-action][value=quack]').click();" +
           "document.getElementById('overlay-toggle').click()");
        for (int i = 0; i < 40 && !DuckOverlayService.running(); i++) SystemClock.sleep(200);
        assertTrue("Service started from app settings", DuckOverlayService.running());
        inst.waitForIdleSync();
        View view = floatingWindow();
        assertNotNull(view);
        assertEquals(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                     ((WindowManager.LayoutParams) view.getLayoutParams()).type);
        assertFalse("No duplicate in foreground", view.isShown());
        inst.runOnMainSync(() -> activity.moveTaskToBack(true));
        for (int i = 0; i < 40 && !view.isShown(); i++) SystemClock.sleep(150);
        assertTrue("Visible on launcher", view.isShown());
        SystemClock.sleep(900);
        int[] pos = new int[2];
        inst.runOnMainSync(() -> view.getLocationOnScreen(pos));
        int x = pos[0] + view.getWidth() / 2, y = pos[1] + view.getHeight() / 2;
        long t = SystemClock.uptimeMillis();
        touch(t, MotionEvent.ACTION_DOWN, x, y);
        touch(t, MotionEvent.ACTION_MOVE, x - 120, y - 120);
        touch(t, MotionEvent.ACTION_UP, x - 120, y - 120);
        SystemClock.sleep(350);
        int[] moved = new int[2];
        inst.runOnMainSync(() -> view.getLocationOnScreen(moved));
        assertTrue("Can drag over the launcher", moved[0] < pos[0] - 30);
        x = moved[0] + view.getWidth() / 2;
        y = moved[1] + view.getHeight() / 2;
        for (int i = 0; i < 6; i++) {
            t = SystemClock.uptimeMillis();
            touch(t, MotionEvent.ACTION_DOWN, x, y);
            touch(t, MotionEvent.ACTION_UP, x, y);
            SystemClock.sleep(70);
        }
        assertTrue("Rapid taps stay on launcher", view.isShown());
        t = SystemClock.uptimeMillis();
        touch(t, MotionEvent.ACTION_DOWN, x, y);
        SystemClock.sleep(1000);
        touch(t, MotionEvent.ACTION_UP, x, y);
        SystemClock.sleep(800);
        assertFalse("Long press returns to app", view.isShown());
        js("document.getElementById('overlay-toggle').click()");
        for (int i = 0; i < 30 && DuckOverlayService.running(); i++) SystemClock.sleep(150);
        assertFalse("Stop from settings", DuckOverlayService.running());
        assertNull(floatingWindow());
    }
}
