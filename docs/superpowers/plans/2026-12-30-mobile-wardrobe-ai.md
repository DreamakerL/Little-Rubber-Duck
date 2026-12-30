# Desktop Rubber Duck — Mobile (PWA + Android APK), Multi-Protocol AI Chat & 375-Combo Layered Wardrobe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a synchronized Android/iOS mobile app (GitHub Pages PWA + GitHub Actions Capacitor Android APK), 4-protocol manual AI chat with silent offline corpus fallback, and a 375-combination layered PNG/GIF wardrobe system (3 coats × 5 headwear × 5 facewear × 5 neckwear) on both Windows Desktop and Mobile.

**Architecture:** `code/duck_brain.py` and `code/wardrobe.py` remain single sources of truth; generator scripts in `tools/` produce aligned 256×256 transparent PNG layers, 300×300×12-frame transparent GIF layers, 12-frame mobile sprite sheets, and `mobile/www/data/corpus.json`. Desktop uses pure stdlib `urllib.request` + PySide6 `QThread`/`QPainter`; Mobile (`mobile/www/`) uses zero-bundler ES Modules + HTML5 `<canvas>` frame-locked compositing + Service Worker offline cache + Capacitor (`CapacitorHttp`) for CORS-free Android APK builds.

**Tech Stack:** Python 3.10+, PySide6-Essentials, Pillow/OpenCV (build-time asset generation only), Vanilla ES Modules HTML5/CSS3/Canvas/Service Worker, Node.js (mobile unit tests + Capacitor CLI), GitHub Actions (Pages + Android APK).

**Spec:** `docs/superpowers/specs/2026-12-30-mobile-and-ai-api-design.md`

## Global Constraints

- Desktop runtime (`code/`) MUST NOT add third-party packages beyond `PySide6-Essentials` (AI HTTP client uses Python stdlib `urllib.request` + `json` only).
- User API keys MUST NEVER be committed to Git; Desktop stores settings at `%APPDATA%\DesktopRubberDuck\settings.json` (overridable via `DUCK_SETTINGS_PATH` / parameter for tests), Mobile stores them only in `localStorage`.
- When `ai.enabled` is `false`, or when `ai.api_key` is blank for any non-`ollama` preset, BOTH Desktop and Mobile MUST silently use the 321-line offline corpus / 5-step debug flow with zero network calls.
- All 4 AI protocols (`openai_chat`, `openai_responses`, `anthropic`, `gemini`) MUST construct identical endpoints/headers/payloads on Desktop and Mobile, and gracefully fall back to offline corpus on HTTP/network/timeout/parse failure without freezing UI.
- Layered wardrobe MUST preserve backward compatibility with the 5 classic preset keys (`classic`, `sunglasses`, `crown`, `scarf`, `midnight`) and keep PNG + 12-frame GIF synchronized (including happy-state coat preservation and opaque-sunglasses hiding).

## Review Focus

1. **Trailing slashes & custom base URL paths** (e.g., `https://api.openai.com`, `https://open.bigmodel.cn/api/paas/v4/`, `https://generativelanguage.googleapis.com/v1beta/`): endpoint builder must neither drop non-`/v1` prefixes nor double-append `/v1` or `/chat/completions` — pinned in Task 1 & Task 5.
2. **Corrupt or partial `settings.json` / `localStorage` JSON** (invalid enum value like `coat: "neon"` or truncated JSON): settings loader and wardrobe normalizer must recover cleanly to defaults without crashing startup — pinned in Task 1 & Task 5.
3. **Opaque sunglasses during 2-second happy state**: petting a duck wearing `sunglasses` or `pixel_shades` must keep coat/headwear/neckwear visible while temporarily hiding opaque shades so `^ ^` smile-eyes show cleanly, then restore after 2s — pinned in Task 1, Task 3 & Task 5.
4. **Slow/failing AI request while dialog is cleared or closed**: clearing chat history or closing the dialog mid-request must not crash Qt or leak stale replies into the cleared conversation — pinned in Task 4 & Task 6.
5. **Non-same-origin AI requests vs Service Worker cache**: `mobile/www/sw.js` must bypass cache for all cross-origin requests (all AI endpoints) and non-GET requests so API calls are never served stale or blocked by offline cache — pinned in Task 6.

---

### Task 1: Shared Wardrobe Data Model, Settings Store & Multi-Protocol Python AI Client

**Files:**
- Create: `code/wardrobe.py`
- Create: `code/settings_store.py`
- Create: `code/ai_client.py`
- Test: `tests/test_ai_client.py`

**Interfaces:**
- Produces (`code/wardrobe.py`):
  - Constants: `COATS`, `HEADWEARS`, `FACEWEARS`, `NECKWEARS`, `OPAQUE_FACEWEARS = ("sunglasses", "pixel_shades")`, `PRESET_WARDROBES`, `DEFAULT_WARDROBE`
  - `WardrobeState` dataclass (`coat="yellow"`, `headwear="none"`, `facewear="none"`, `neckwear="none"`) with `.to_dict()`, `WardrobeState.from_dict(data)`, `WardrobeState.from_preset(preset_key)`, `.matching_preset() -> str | None`, `.visible_facewear(is_happy: bool) -> str`
  - `random_wardrobe(rng=None) -> WardrobeState`
- Produces (`code/settings_store.py`):
  - `default_settings_path() -> Path` (honors `DUCK_SETTINGS_PATH` env var, else `%APPDATA%/DesktopRubberDuck/settings.json`)
  - `load_settings(path: Path | None = None) -> dict` (normalizes missing/corrupt JSON to safe defaults)
  - `save_settings(data: dict, path: Path | None = None) -> Path` (atomic write via temp file)
- Produces (`code/ai_client.py`):
  - `PROTOCOLS`, `PROVIDER_PRESETS`, `DEFAULT_CHAT_SYSTEM_PROMPT`, `DEFAULT_DEBUG_SYSTEM_PROMPT`
  - `AIConfig` dataclass with `.is_ready() -> bool`, `.to_dict()`, `AIConfig.from_dict(data)`
  - `AIError(Exception)` with `.kind` (`auth` | `not_found` | `rate_limit` | `timeout` | `network` | `invalid_response`)
  - `build_request(cfg: AIConfig, history: list[dict], user_text: str, mode: str = "chat") -> tuple[str, dict, dict]` (`url, headers, body`)
  - `parse_response(protocol: str, payload: dict) -> str`
  - `send_chat(cfg: AIConfig, history: list[dict], user_text: str, mode: str = "chat") -> str`
  - `test_connection(cfg: AIConfig) -> str`

- [ ] **Step 1: Write failing tests in `tests/test_ai_client.py`**
  Cover:
  - `WardrobeState.from_preset("midnight")` → `coat="black", facewear="sunglasses", neckwear="scarf"`, `from_dict` sanitizing invalid values (`coat="neon"` → `"yellow"`), `visible_facewear(is_happy=True)` hiding `"sunglasses"` / `"pixel_shades"` while keeping `"glasses"` / `"blush"`.
  - `settings_store.load_settings` recovering cleanly from missing file and corrupt JSON; `save_settings` + `load_settings` round-tripping wardrobe + AI config in a temp path.
  - `build_request` endpoint normalization across domain-only (`https://api.openai.com`), custom non-`/v1` path (`https://open.bigmodel.cn/api/paas/v4/`), trailing slash, full path, Anthropic `/v1/messages`, and Gemini `/v1beta/models/{model}:generateContent` (key in `x-goog-api-key` header, never in URL).
  - `AIConfig.is_ready()` returning `False` when disabled or empty key (except `provider_preset == "ollama"`).
  - Local `http.server` integration tests exercising real `send_chat` & `test_connection` over all 4 protocols (`openai_chat`, `openai_responses`, `anthropic`, `gemini`) and HTTP 401/429/500 raising typed `AIError`.

- [ ] **Step 2: Run `python -m unittest tests/test_ai_client.py -v` and verify RED failure**
  Expected: `ModuleNotFoundError` for `wardrobe`, `settings_store`, `ai_client`.

- [ ] **Step 3: Implement `code/wardrobe.py`, `code/settings_store.py`, and `code/ai_client.py`**
  Follow the exact interfaces and Section 3 / 3.5 protocol mappings in the spec. Keep pure Python stdlib only.

- [ ] **Step 4: Run `python -m unittest tests/test_ai_client.py -v` and verify GREEN pass**
  Expected: All tests pass with 0 failures.

- [ ] **Step 5: Commit**
  `git add code/wardrobe.py code/settings_store.py code/ai_client.py tests/test_ai_client.py && git commit -m "feat: add layered wardrobe model, settings store, and 4-protocol AI client"`

---

### Task 2: Layered PNG/GIF Wardrobe Asset Generator & Corpus Exporter

**Files:**
- Create: `tools/build_wardrobe_assets.py`
- Create: `tools/export_corpus.py`
- Generate: `code/assets/wardrobe/png/*.png` (18 files: 6 base coats + 12 accessories, 256×256)
- Generate: `code/assets/wardrobe/gif/*.gif` (18 files: 6 base coats + 12 accessories, 300×300 × 12 frames)
- Generate: `mobile/www/assets/wardrobe/png/*.png`, `mobile/www/assets/wardrobe/gif_sheets/*.png`, `mobile/www/assets/icon-{192,512}.png`, `mobile/www/assets/chime*.wav`, `mobile/www/data/corpus.json`
- Test: `tests/test_wardrobe_assets.py`

**Interfaces:**
- Consumes: `code/duck_brain.py`, `code/wardrobe.py`, `code/assets/duck_{classic,happy,midnight}.png`, `C:\Users\30591\Downloads\bird-dance.gif` (fallback to existing `code/assets/duck_classic.gif` if Downloads file unavailable)
- Produces:
  - Exact filenames in `code/assets/wardrobe/{png,gif}/`:
    - Coats: `coat_{yellow,white,black}.{png,gif}` and `coat_{yellow,white,black}_happy.{png,gif}`
    - Headwear: `head_{crown,beanie,sprout,halo}.{png,gif}`
    - Facewear: `face_{sunglasses,glasses,pixel_shades,blush}.{png,gif}`
    - Neckwear: `neck_{scarf,bowtie,tie,bell}.{png,gif}`
  - Identical 12-frame horizontal transparent sprite sheets (`3600×300` PNG) in `mobile/www/assets/wardrobe/gif_sheets/<name>_sheet.png`
  - `mobile/www/data/corpus.json` containing all 321 corpus lines + wardrobe metadata + presets

- [ ] **Step 1: Write failing asset verification test in `tests/test_wardrobe_assets.py`**
  Assert all 18 PNG layers exist (`256×256`, RGBA with transparent corners), all 18 GIF layers exist (`300×300`, 12 frames, transparent background), all 18 mobile sprite sheets exist (`3600×300`, RGBA), PWA icons `192×192` & `512×512` exist, and `mobile/www/data/corpus.json` matches exact counts from `code/duck_brain.py` (`20` pet, `26` chat intent categories / `168` replies, `14` fallback, `80` period topics, `12` rest care, `5` debug steps, `8` debug loop, `6` aha, `8` empathy = 321).

- [ ] **Step 2: Run `python -m unittest tests/test_wardrobe_assets.py -v` and verify RED failure**

- [ ] **Step 3: Implement `tools/build_wardrobe_assets.py` and `tools/export_corpus.py`, then run both**
  - Derive PNG `coat_yellow`, `coat_white`, `coat_black` (+ `_happy`) cleanly from `duck_classic.png` & `duck_happy.png` line-art silhouette; render all 12 crisp 2×-supersampled accessories aligned to the PNG head/eyes/neck coordinates.
  - Render all 18 animated 12-frame GIF layers using the exact per-frame 12-frame `LANDMARKS` (tracking head tilt, 3/4 yaw, neck sway) with zero white halo on dark backgrounds, and export frame-locked 3600×300 RGBA sprite sheets for mobile.
  - Generate QA contact sheets in scratch showing mixed outfits (`white + crown + glasses + bowtie`, `black + beanie + pixel_shades + scarf`, `yellow + sprout + blush + tie`, `white + halo + bell + happy`, etc.) on BOTH light and dark backgrounds and visually inspect them with `read_file` to fix any misalignment before moving on!

- [ ] **Step 4: Run `python -m unittest tests/test_wardrobe_assets.py -v` and verify GREEN pass**

- [ ] **Step 5: Commit**
  `git add tools/ code/assets/wardrobe/ mobile/www/assets/ mobile/www/data/corpus.json tests/test_wardrobe_assets.py && git commit -m "feat: generate 3-coat layered PNG/GIF wardrobe assets and mobile corpus"`

---

### Task 3: Desktop Layered Wardrobe Compositor & `WardrobeDialog`

**Files:**
- Modify: `code/main.py`
- Test: `tests/test_duck_ui.py`

**Interfaces:**
- Consumes: `code/wardrobe.py`, `code/settings_store.py`, `code/assets/wardrobe/{png,gif}/`
- Produces in `code/main.py`:
  - `compose_layers(layers: list[QPixmap], size=DUCK_SIZE) -> QPixmap`
  - `WardrobeDialog(QDialog)` with live PNG/GIF preview, 4 slot selector groups, 5 preset buttons, and `"随机搭配"` button
  - `DuckWindow.wardrobe: WardrobeState`, `DuckWindow.set_wardrobe(state: WardrobeState)`, `DuckWindow.open_wardrobe_dialog()`, preserving `set_skin(preset_key)` backward compatibility and saving changes to `settings_store`

- [ ] **Step 1: Add failing UI tests to `tests/test_duck_ui.py`**
  Test:
  - Setting custom wardrobe `WardrobeState(coat="white", headwear="crown", facewear="glasses", neckwear="bowtie")` updates both PNG pixmap and 12-frame GIF pixmap list cleanly without null pixmaps.
  - Petting (`show_happy()`) when wearing `black` + `sunglasses` + `scarf` preserves `black` coat and `scarf` while hiding opaque `sunglasses` (composited pixmap differs from yellow happy and from non-happy midnight), and `_end_happy()` restores exact `midnight` composite.
  - `WardrobeDialog` buttons update `DuckWindow.wardrobe` live and `"随机搭配"` produces a valid `WardrobeState`.
  - Context menu includes `"自由换装衣橱…"` alongside existing `"外观风格"` and `"切换装扮"`.
  - Existing 7 tests stay untouched and continue passing.

- [ ] **Step 2: Run `python -m unittest tests/test_duck_ui.py -v` and verify RED failure on new tests**

- [ ] **Step 3: Implement layered compositor, `WardrobeDialog`, and `settings_store` persistence in `code/main.py`**
  Accept optional `settings_path` in `DuckWindow.__init__(settings_path=None)` so tests isolate state cleanly.

- [ ] **Step 4: Run `python -m unittest discover -s tests -v` and verify GREEN pass**

- [ ] **Step 5: Commit**
  `git add code/main.py tests/test_duck_ui.py && git commit -m "feat: add desktop layered PNG/GIF wardrobe compositor and WardrobeDialog"`

---

### Task 4: Desktop Multi-Protocol AI Chat (`AISettingsDialog` + Async `AIWorker` + Offline Fallback)

**Files:**
- Modify: `code/main.py`
- Test: `tests/test_duck_ui.py`

**Interfaces:**
- Consumes: `code/ai_client.py`, `code/settings_store.py`
- Produces in `code/main.py`:
  - `AIWorker(QThread)` emitting `finished_reply = Signal(int, str, str)` (`request_id, reply_text, error_msg`)
  - `AISettingsDialog(QDialog)` exposing preset selector, protocol selector, base_url, api_key (mask toggle), model, system_prompt, `"测试连接"` async button, and `"保存"`
  - `ChatDialog` & `DebugDialog` accepting `get_ai_config` + `on_open_ai_settings` callbacks, showing top mode badge (`"离线语料 · 配置AI"` or `"AI · <model>"`), tracking `self.history` (cleared by `clear_history()` and `on_reset()`), incrementing `self._request_seq` to discard stale responses if cleared/reset mid-flight, and automatically falling back to offline `DialogueEngine` with a gentle system hint when AI raises `AIError`

- [ ] **Step 1: Add failing UI tests to `tests/test_duck_ui.py`**
  Test:
  - Offline mode (default) in `ChatDialog` and `DebugDialog` replies immediately from `DialogueEngine` with zero HTTP calls.
  - Enabled AI mode pointing at a local mock `http.server` (OpenAI Chat protocol) displays AI reply in `ChatDialog` and `DebugDialog`, updates mode badge text to include model name, and resets conversation history on `"清空记录"`.
  - When mock server returns HTTP 401, `ChatDialog` shows gentle fallback hint AND still appends a valid offline `DialogueEngine` reply.
  - Clearing history while an AI request is in-flight (`request_seq` mismatch) discards the stale late reply instead of polluting the empty box.
  - `AISettingsDialog` preset change populates protocol/base_url/model, and saving updates `DuckWindow.ai_config` and persists to `settings_path`.

- [ ] **Step 2: Run `python -m unittest tests/test_duck_ui.py -v` and verify RED failure**

- [ ] **Step 3: Implement `AIWorker`, `AISettingsDialog`, and dialog/menu integration in `code/main.py`**

- [ ] **Step 4: Run `python -m unittest discover -s tests -v` and verify GREEN pass**

- [ ] **Step 5: Commit**
  `git add code/main.py tests/test_duck_ui.py && git commit -m "feat: add desktop multi-protocol AI chat settings and async offline fallback"`

---

### Task 5: Mobile Core Logic (`duck_brain.js`, `ai_client.js`, `wardrobe.js`)

**Files:**
- Create: `mobile/www/js/duck_brain.js`
- Create: `mobile/www/js/ai_client.js`
- Create: `mobile/www/js/wardrobe.js`
- Test: `tests/test_mobile_core.mjs`

**Interfaces:**
- Produces (`mobile/www/js/duck_brain.js`):
  - `DialogueEngine(corpus)` with `.replyChat(text)`, `.startDebug()`, `.replyDebug(text)`, `.celebrateAha()`, `.petResponse()`
  - `LifeScheduler(corpus, restMinutes=45)` with `.getPeriod(date)`, `.pickTopic({now, dnd, force})`
- Produces (`mobile/www/js/wardrobe.js`):
  - `normalizeWardrobe(raw, meta)`, `presetToWardrobe(presetKey, meta)`, `matchingPreset(state, meta)`, `randomWardrobe(meta)`, `visibleFacewear(state, isHappy)`
  - `DuckStageRenderer(canvas, assetsBase)` handling PNG static compositing and 20fps frame-locked 12-frame sprite-sheet compositing
- Produces (`mobile/www/js/ai_client.js`):
  - `PROTOCOLS`, `PROVIDER_PRESETS`, `DEFAULT_CHAT_SYSTEM_PROMPT`, `DEFAULT_DEBUG_SYSTEM_PROMPT`
  - `normalizeAIConfig(raw)`, `isAIConfigReady(cfg)`, `buildRequest(cfg, history, userText, mode)`, `parseResponse(protocol, payload)`, `sendChat(cfg, history, userText, mode, fetchImpl)`, `testConnection(cfg, fetchImpl)`

- [ ] **Step 1: Write failing Node.js tests in `tests/test_mobile_core.mjs`**
  Cover:
  - `DialogueEngine` loaded from `mobile/www/data/corpus.json` matching exact Dongwu Bridge / Soochow Univ. keywords, 5-step debug progression, and 5-period + 45-min rest scheduler.
  - `normalizeWardrobe` sanitizing corrupt values, `visibleFacewear(state, true)` hiding opaque shades, `presetToWardrobe("midnight")` mapping to black + sunglasses + scarf.
  - `buildRequest` & `parseResponse` & `sendChat` across all 4 protocols (`openai_chat`, `openai_responses`, `anthropic` with `anthropic-dangerous-direct-browser-access: true`, `gemini` with `x-goog-api-key`), URL edge cases (bare domain / non-`/v1` path / trailing slash), `isAIConfigReady` false when empty key except `ollama`, and error classification on 401/429/network failure.

- [ ] **Step 2: Run `node --test tests/test_mobile_core.mjs` and verify RED failure**

- [ ] **Step 3: Implement `duck_brain.js`, `ai_client.js`, and `wardrobe.js`**

- [ ] **Step 4: Run `node --test tests/test_mobile_core.mjs` and verify GREEN pass**

- [ ] **Step 5: Commit**
  `git add mobile/www/js/duck_brain.js mobile/www/js/ai_client.js mobile/www/js/wardrobe.js tests/test_mobile_core.mjs && git commit -m "feat: implement mobile offline brain, 4-protocol AI client, and layered wardrobe renderer"`

---

### Task 6: Mobile PWA UI (`index.html`, `app.css`, `app.js`, `manifest.json`, `sw.js`) & Mobile Browser Verification

**Files:**
- Create: `mobile/www/index.html`
- Create: `mobile/www/css/app.css`
- Create: `mobile/www/js/app.js`
- Create: `mobile/www/manifest.json`
- Create: `mobile/www/sw.js`
- Test: `tests/test_mobile_pwa.mjs` + live mobile viewport check (390×844) via browser subagent

**Interfaces:**
- Consumes: `mobile/www/data/corpus.json`, `mobile/www/js/{duck_brain,ai_client,wardrobe}.js`, `mobile/www/assets/**`
- Produces: Complete touch-first 3-tab mobile web app (`陪伴` / `对话` / `设置`) with safe-area styling, PNG/GIF toggle, 375-combo free wardrobe customizer + random outfit, tap-to-pet hearts + speech bubble, 25-min SVG Pomodoro + audio chime, chat & 5-step debug + clear history + Aha confetti, 4-protocol AI config + test connection + offline fallback, iOS/Android Add-to-Home-Screen guide, and offline Service Worker (strictly bypassing cross-origin and non-GET requests).

- [ ] **Step 1: Write failing PWA manifest & Service Worker contract test in `tests/test_mobile_pwa.mjs`**
  Assert `manifest.json` valid (`display: "standalone"`, 192 & 512 icons exist), `index.html` includes `viewport-fit=cover`, `apple-mobile-web-app-capable`, `manifest.json`, and `sw.js` explicitly skips non-GET and cross-origin requests.

- [ ] **Step 2: Run `node --test tests/test_mobile_pwa.mjs` and verify RED failure**

- [ ] **Step 3: Build `index.html`, `css/app.css`, `js/app.js`, `manifest.json`, and `sw.js`**

- [ ] **Step 4: Run `node --test tests/test_mobile_core.mjs tests/test_mobile_pwa.mjs` and verify GREEN pass**

- [ ] **Step 5: Visually test live mobile app at 390×844 viewport**
  Serve `mobile/www/` on a local port, use the browser subagent to test tap-to-pet, PNG↔GIF toggle, free wardrobe mix (White + Crown + Glasses + Bowtie), Pomodoro start/cancel, Chat + Clear History, 5-step Debug + Aha confetti, and AI Settings (including preset switch + offline fallback), inspect screenshots, and fix any UI flaw.

- [ ] **Step 6: Commit**
  `git add mobile/www/ tests/test_mobile_pwa.mjs && git commit -m "feat: build cross-platform mobile PWA with free wardrobe, Pomodoro, and multi-protocol AI chat"`

---

### Task 7: Capacitor Android Wrapper, GitHub Pages & Android APK CI Workflows

**Files:**
- Create: `mobile/package.json`
- Create: `mobile/capacitor.config.json`
- Create: `.github/workflows/deploy-pages.yml`
- Create: `.github/workflows/build-android-apk.yml`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `mobile/www/`
- Produces:
  - `mobile/capacitor.config.json` (`appId: "com.dreamakerl.littlerubberduck"`, `appName: "桌面小黄鸭"`, `webDir: "www"`, `CapacitorHttp.enabled: true`)
  - GitHub Pages auto-deploy workflow for `mobile/www/`
  - GitHub Actions workflow building `LittleRubberDuck-Android.apk` (uploads workflow artifact on push/dispatch and attaches to GitHub Releases on `v*` tag)

- [ ] **Step 1: Add `mobile/package.json`, `mobile/capacitor.config.json`, update `.gitignore` (`mobile/node_modules/`, `mobile/android/`)**

- [ ] **Step 2: Add `.github/workflows/deploy-pages.yml` and `.github/workflows/build-android-apk.yml`**

- [ ] **Step 3: Validate YAML syntax and JSON configs via Python/Node checks**

- [ ] **Step 4: Commit**
  `git add mobile/package.json mobile/capacitor.config.json .github/workflows/ .gitignore && git commit -m "ci: add Capacitor Android config, GitHub Pages deploy, and APK build workflow"`

---

### Task 8: Final Documentation, `.exe` Rebuild, Full Verification & GitHub Push / Pages Activation

**Files:**
- Modify: `README.md` (preserving the user's latest `afece8d` updates!)
- Rebuild: `release/DesktopRubberDuck_v1.1.exe` (or `DesktopRubberDuck.exe` if unlocked)

- [ ] **Step 1: Update `README.md`**
  Add mobile PWA live link (`https://dreamakerl.github.io/Little-Rubber-Duck/`), iPhone/Android Add-to-Home-Screen guide, Android APK download guide, 375-combo layered wardrobe overview, and 4-protocol AI API setup instructions.

- [ ] **Step 2: Run ALL verification suites fresh**
  - `python -m unittest discover -s tests -v`
  - `node --test tests/test_mobile_core.mjs tests/test_mobile_pwa.mjs`
  - Rebuild standalone Windows `.exe` via PyInstaller and verify `assets\wardrobe\` (PNG + GIF) & `qgif.dll` are bundled in the TOC.

- [ ] **Step 3: Commit & push `main` to `origin/main`**

- [ ] **Step 4: Enable GitHub Pages (GitHub Actions source) if needed and check live Actions runs**
  Verify both `Deploy Mobile PWA to GitHub Pages` and `Build Android APK` workflows run green on GitHub, and verify `https://dreamakerl.github.io/Little-Rubber-Duck/` loads cleanly in mobile viewport!
