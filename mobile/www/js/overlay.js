const plugin = globalThis.Capacitor?.Plugins?.DuckOverlay;
let running = false;
let size = 96;

export function resetOverlay() {
  if (!plugin) return;
  size = 96;
  localStorage.removeItem("duck_overlay_size");
  document.getElementById("overlay-size").value = "96";
  running = false;
  document.getElementById("overlay-toggle").checked = false;
  document.getElementById("overlay-status").textContent = "已收起";
  plugin.stop().catch(() => {});
}

// Keep API credentials and conversation data out of the native service.
export function overlayOptions(state, size) {
  const { coat, headwear, facewear, neckwear } = state.wardrobe;
  return {
    coat, headwear, facewear, neckwear, size,
    animated: state.mode === "gif",
    quack: state.tap_action === "quack",
    sound: state.sound_enabled,
  };
}

export function syncOverlay(state) {
  if (running) plugin.update(overlayOptions(state, size)).catch(() => {});
}

export function connectOverlay(getState) {
  if (!plugin) return;
  const card = document.getElementById("overlay-card");
  const toggle = document.getElementById("overlay-toggle");
  const status = document.getElementById("overlay-status");
  const select = document.getElementById("overlay-size");
  size = Number(localStorage.getItem("duck_overlay_size")) || 96;
  select.value = String(size);
  select.addEventListener("change", () => {
    size = Number(select.value);
    localStorage.setItem("duck_overlay_size", String(size));
    syncOverlay(getState());
  });

  async function refresh() {
    const info = await plugin.status();
    card.hidden = !info.supported;
    running = toggle.checked = info.running;
    status.textContent = running
      ? "已开启。回到手机桌面或切换到其他应用就能看到小鸭。"
      : info.allowed ? "已收起。打开开关，让小鸭陪你逛桌面。"
        : "开启时，请在系统设置中选择「桌面小黄鸭」，允许显示在其他应用上层。";
  }

  toggle.addEventListener("change", async () => {
    toggle.disabled = true;
    try {
      if (!toggle.checked) {
        await plugin.stop();
      } else {
        const info = await plugin.requestOverlay();
        if (info.allowed) await plugin.start(overlayOptions(getState(), size));
      }
      // Starting/stopping the Android service is asynchronous.
      await new Promise((resolve) => setTimeout(resolve, 350));
      await refresh();
    } catch (error) {
      toggle.checked = running;
      status.textContent = error.message || "请检查系统悬浮窗权限后重试";
    } finally {
      toggle.disabled = false;
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !toggle.disabled) refresh().catch(() => {});
  });
  refresh().then(() => syncOverlay(getState())).catch(() => {});
}
