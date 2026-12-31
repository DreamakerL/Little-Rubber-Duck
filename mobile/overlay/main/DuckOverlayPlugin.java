package com.dreamakerl.littlerubberduck;

import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;

@CapacitorPlugin(name = "DuckOverlay")
public final class DuckOverlayPlugin extends Plugin {
    private boolean allowed() {
        return Build.VERSION.SDK_INT >= 23 && Settings.canDrawOverlays(getContext());
    }

    @PluginMethod public void status(PluginCall call) {
        JSObject result = new JSObject();
        result.put("supported", Build.VERSION.SDK_INT >= 23);
        result.put("allowed", allowed());
        result.put("running", allowed() && DuckOverlayService.running());
        call.resolve(result);
    }

    @PluginMethod public void requestOverlay(PluginCall call) {
        if (allowed() || Build.VERSION.SDK_INT < 23) {
            status(call);
            return;
        }
        Intent request = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                Uri.parse("package:" + getContext().getPackageName()));
        try {
            if (request.resolveActivity(getContext().getPackageManager()) == null) request.setData(null);
            startActivityForResult(call, request, "permissionResult");
        } catch (RuntimeException unavailable) {
            call.reject("请在系统设置中允许桌面小黄鸭显示在其他应用上层");
        }
    }

    @ActivityCallback private void permissionResult(PluginCall call, ActivityResult ignored) {
        if (call != null) status(call);
    }

    @PluginMethod public void start(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            if (!allowed()) {
                call.reject("尚未授予悬浮窗权限");
                return;
            }
            try {
                DuckOverlayService.configure(getContext(), call);
                Intent service = new Intent(getContext(), DuckOverlayService.class);
                if (Build.VERSION.SDK_INT >= 26) getContext().startForegroundService(service);
                else getContext().startService(service);
                // Notification permission is optional. The in-app switch remains available.
                if (Build.VERSION.SDK_INT >= 33 && getContext().checkSelfPermission(
                        android.Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
                        && !getContext().getSharedPreferences("floating_duck", 0).getBoolean("asked", false)) {
                    getContext().getSharedPreferences("floating_duck", 0).edit().putBoolean("asked", true).apply();
                    getActivity().requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS}, 201);
                }
                call.resolve();
            } catch (RuntimeException unavailable) {
                call.reject("无法启动桌面小鸭，请回到应用后重试");
            }
        });
    }

    @PluginMethod public void update(PluginCall call) {
        getActivity().runOnUiThread(() -> {
            if (allowed() && DuckOverlayService.running()) DuckOverlayService.configure(getContext(), call);
            call.resolve();
        });
    }

    @PluginMethod public void stop(PluginCall call) {
        getContext().stopService(new Intent(getContext(), DuckOverlayService.class));
        call.resolve();
    }
}
