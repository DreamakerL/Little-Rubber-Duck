package com.dreamakerl.littlerubberduck;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    static boolean visible;

    @Override public void onCreate(Bundle state) {
        registerPlugin(DuckOverlayPlugin.class);
        super.onCreate(state);
    }

    @Override public void onResume() {
        super.onResume();
        visible = true;
        DuckOverlayService.updateVisibility();
    }

    @Override public void onPause() {
        visible = false;
        DuckOverlayService.updateVisibility();
        super.onPause();
    }
}
