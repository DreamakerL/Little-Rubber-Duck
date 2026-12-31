import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(__dirname, "..");
const WWW_DIR = resolve(ROOT, "mobile/www");

function readWww(relPath) {
  return readFileSync(resolve(WWW_DIR, relPath), "utf-8");
}

function listFiles(relDir, suffix) {
  return readdirSync(resolve(WWW_DIR, relDir))
    .filter((name) => name.endsWith(suffix))
    .sort()
    .map((name) => `./${relDir}/${name}`);
}

function createSwHarness({ origin = "https://example.github.io" } = {}) {
  const listeners = new Map();
  const cachesStore = new Map();
  const addedUrls = [];
  const deletedCaches = [];
  let skipWaitingCalled = false;
  let clientsClaimCalled = false;

  const cachesMock = {
    async open(name) {
      if (!cachesStore.has(name)) {
        cachesStore.set(name, new Map());
      }
      const bucket = cachesStore.get(name);
      return {
        async addAll(urls) {
          for (const url of urls) {
            addedUrls.push(url);
            bucket.set(new URL(url, `${origin}/Little-Rubber-Duck/`).href, {
              url,
              status: 200,
              ok: true,
              clone() {
                return this;
              },
            });
          }
        },
        async match(req) {
          const href = typeof req === "string" ? new URL(req, `${origin}/Little-Rubber-Duck/`).href : req.url;
          return bucket.get(href) ?? undefined;
        },
        async put(req, res) {
          const href = typeof req === "string" ? new URL(req, `${origin}/Little-Rubber-Duck/`).href : req.url;
          bucket.set(href, res);
        },
      };
    },
    async keys() {
      return [...cachesStore.keys()];
    },
    async delete(name) {
      deletedCaches.push(name);
      return cachesStore.delete(name);
    },
    async match(req) {
      const href = typeof req === "string" ? new URL(req, `${origin}/Little-Rubber-Duck/`).href : req.url;
      for (const bucket of cachesStore.values()) {
        if (bucket.has(href)) {
          return bucket.get(href);
        }
      }
      return undefined;
    },
  };

  const fetchCalls = [];
  const selfMock = {
    location: new URL(`${origin}/Little-Rubber-Duck/sw.js`),
    addEventListener(type, handler) {
      if (!listeners.has(type)) {
        listeners.set(type, []);
      }
      listeners.get(type).push(handler);
    },
    skipWaiting() {
      skipWaitingCalled = true;
    },
    clients: {
      claim() {
        clientsClaimCalled = true;
        return Promise.resolve();
      },
    },
  };

  const context = vm.createContext({
    self: selfMock,
    caches: cachesMock,
    URL,
    Promise,
    Response: class FakeResponse {
      constructor(body, init = {}) {
        this.body = body;
        this.status = init.status ?? 200;
        this.ok = this.status >= 200 && this.status < 300;
      }
      clone() {
        return new FakeResponse(this.body, { status: this.status });
      }
    },
    fetch: async (req) => {
      const url = typeof req === "string" ? req : req.url;
      fetchCalls.push(url);
      return {
        url,
        status: 200,
        ok: true,
        type: "basic",
        clone() {
          return this;
        },
      };
    },
  });

  const code = readWww("sw.js");
  vm.runInContext(code, context, { filename: "mobile/www/sw.js" });

  return {
    listeners,
    cachesStore,
    addedUrls,
    deletedCaches,
    fetchCalls,
    get skipWaitingCalled() {
      return skipWaitingCalled;
    },
    get clientsClaimCalled() {
      return clientsClaimCalled;
    },
    async dispatchLifecycle(type) {
      const handlers = listeners.get(type) ?? [];
      const waits = [];
      for (const handler of handlers) {
        handler({
          waitUntil(p) {
            waits.push(Promise.resolve(p));
          },
        });
      }
      await Promise.all(waits);
    },
    dispatchFetch(url, method = "GET") {
      const handlers = listeners.get("fetch") ?? [];
      let responded = false;
      let responsePromise = null;
      const event = {
        request: { url, method },
        respondWith(p) {
          responded = true;
          responsePromise = Promise.resolve(p);
        },
      };
      for (const handler of handlers) {
        handler(event);
      }
      return { responded, responsePromise };
    },
  };
}

test("manifest.json is valid standalone PWA config with existing relative icons", () => {
  const manifestPath = resolve(WWW_DIR, "manifest.json");
  assert.ok(existsSync(manifestPath), "manifest.json must exist");

  const manifest = JSON.parse(readWww("manifest.json"));
  assert.equal(manifest.name, "桌面小黄鸭 · Desktop Rubber Duck");
  assert.equal(manifest.short_name, "桌面小黄鸭");
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.start_url, "./index.html");
  assert.equal(manifest.scope, "./");
  assert.equal(manifest.background_color, "#FFFDF7");
  assert.equal(manifest.theme_color, "#FFFDF7");
  assert.ok(Array.isArray(manifest.icons));

  for (const size of ["192x192", "512x512"]) {
    const icon = manifest.icons.find((item) => item.sizes === size);
    assert.ok(icon, `manifest icon for ${size} missing`);
    assert.ok(icon.src.startsWith("./"), `icon src must be relative: ${icon.src}`);
    assert.ok(
      existsSync(resolve(WWW_DIR, icon.src)),
      `icon file missing on disk: ${icon.src}`,
    );
  }
});

test("index.html uses relative paths, mobile viewport meta, canvas, 3 tabs, and AI form inputs", () => {
  const html = readWww("index.html");

  assert.match(html, /viewport-fit=cover/);
  assert.match(html, /name="apple-mobile-web-app-capable"\s+content="yes"/);
  assert.match(html, /href="\.\/manifest\.json"/);
  assert.match(html, /href="\.\/css\/app\.css"/);
  assert.match(html, /src="\.\/js\/app\.js"/);

  // Ensure no leading-slash local href/src that would break GitHub Pages subpath hosting
  const localAttrRegex = /(?:href|src)="(\/(?!\/)[^"]*)"/g;
  const badPaths = [...html.matchAll(localAttrRegex)].map((m) => m[1]);
  assert.deepEqual(badPaths, [], `Found non-relative paths in index.html: ${badPaths.join(", ")}`);

  const requiredIds = [
    "tab-home",
    "tab-chat",
    "tab-settings",
    "duck-canvas",
    "duck-bubble",
    "mode-badge",
    "btn-toggle-mode",
    "btn-toggle-sound",
    "chat-messages",
    "chat-input",
    "btn-send",
    "btn-clear-chat",
    "btn-aha",
    "btn-reset-debug",
    "ai-settings-card",
    "ai-enabled",
    "ai-preset",
    "ai-protocol",
    "ai-base-url",
    "ai-api-key",
    "ai-model",
    "ai-system-prompt",
    "ai-status",
    "btn-test-ai",
    "btn-save-ai",
    "install-guide-card",
  ];
  for (const id of requiredIds) {
    assert.match(html, new RegExp(`id="${id}"`), `Missing required element #${id}`);
  }
});

test("sw.js precaches all core files, audio, icons, 21 PNGs, and 21 sprite sheets that exist on disk", async () => {
  const swSource = readWww("sw.js");
  assert.match(swSource, /CACHE_NAME\s*=\s*["']duck-pwa-v7["']/);

  const harness = createSwHarness();
  await harness.dispatchLifecycle("install");
  assert.ok(harness.skipWaitingCalled, "sw.js should call self.skipWaiting() on install");

  const expectedCore = [
    "./",
    "./index.html",
    "./manifest.json",
    "./css/app.css",
    "./js/app.js",
    "./js/quack.js",
    "./js/overlay.js",
    "./js/duck_brain.js",
    "./js/ai_client.js",
    "./js/wardrobe.js",
    "./data/corpus.json",
    "./assets/icon-192.png",
    "./assets/icon-512.png",
    "./assets/chime.wav",
    "./assets/chime_done.wav",
    "./assets/quack.wav",
    "./assets/pomodoro_start.wav",
  ];
  const pngLayers = listFiles("assets/wardrobe/png", ".png");
  const sheetLayers = listFiles("assets/wardrobe/gif_sheets", "_sheet.png");
  assert.equal(pngLayers.length, 21, "Expected 21 wardrobe PNG layers");
  assert.equal(sheetLayers.length, 21, "Expected 21 wardrobe sprite sheets");

  const precachedSet = new Set(harness.addedUrls);
  for (const item of [...expectedCore, ...pngLayers, ...sheetLayers]) {
    assert.ok(precachedSet.has(item), `sw.js missing precache entry: ${item}`);
  }

  for (const relPath of precachedSet) {
    assert.ok(relPath.startsWith("./"), `Precache path must be relative: ${relPath}`);
    const diskPath = relPath === "./" ? resolve(WWW_DIR, "index.html") : resolve(WWW_DIR, relPath);
    assert.ok(existsSync(diskPath), `Precached file does not exist: ${relPath}`);
  }

  // Activation must evict the old silent version and all prior audio caches.
  for (const version of [1, 2, 3, 4, 5, 6]) harness.cachesStore.set(`duck-pwa-v${version}`, new Map());
  harness.cachesStore.set("old-unrelated-cache", new Map());
  await harness.dispatchLifecycle("activate");
  for (const version of [1, 2, 3, 4, 5, 6]) assert.ok(harness.deletedCaches.includes(`duck-pwa-v${version}`));
  assert.ok(harness.deletedCaches.includes("old-unrelated-cache"));
  assert.ok(harness.cachesStore.has("duck-pwa-v7"));
  assert.ok(harness.clientsClaimCalled, "sw.js should call self.clients.claim() on activate");
});

test("sw.js strictly bypasses non-GET and cross-origin requests while serving same-origin GETs", async () => {
  const harness = createSwHarness({ origin: "https://example.github.io" });
  await harness.dispatchLifecycle("install");

  // Non-GET same-origin requests must NOT be intercepted
  for (const method of ["POST", "PUT", "DELETE", "OPTIONS"]) {
    const res = harness.dispatchFetch("https://example.github.io/Little-Rubber-Duck/api/test", method);
    assert.equal(res.responded, false, `sw.js must not intercept same-origin ${method}`);
  }

  // Cross-origin GET and POST requests (AI providers) must NOT be intercepted
  const crossOriginRequests = [
    ["https://api.deepseek.com/v1/chat/completions", "POST"],
    ["https://api.deepseek.com/v1/models", "GET"],
    ["https://api.openai.com/v1/responses", "POST"],
    ["https://api.anthropic.com/v1/messages", "POST"],
    ["https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent", "POST"],
    ["http://127.0.0.1:11434/v1/chat/completions", "POST"],
  ];
  for (const [url, method] of crossOriginRequests) {
    const res = harness.dispatchFetch(url, method);
    assert.equal(res.responded, false, `sw.js must not intercept cross-origin ${method} ${url}`);
  }

  // Same-origin GET requests MUST be intercepted and served from cache on hit
  const hit = harness.dispatchFetch("https://example.github.io/Little-Rubber-Duck/index.html", "GET");
  assert.equal(hit.responded, true, "sw.js must intercept same-origin GET");
  const hitResponse = await hit.responsePromise;
  assert.equal(hitResponse.status, 200);
  assert.equal(harness.fetchCalls.length, 0, "Precached asset should be served from cache without network fetch");
});

test("app.css and app.js satisfy mobile safe-area, relative path, storage key, and renderer contracts", () => {
  const css = readWww("css/app.css");
  assert.match(css, /env\(safe-area-inset-top\)/);
  assert.match(css, /env\(safe-area-inset-bottom\)/);
  assert.match(css, /touch-action:\s*manipulation/);
  assert.match(css, /-webkit-tap-highlight-color:\s*transparent/);
  assert.match(css, /#FFFDF7/i);
  assert.match(css, /max-width:\s*480px/);

  const js = readWww("js/app.js");
  assert.match(js, /from\s+["']\.\/duck_brain\.js["']/);
  assert.match(js, /from\s+["']\.\/ai_client\.js["']/);
  assert.match(js, /from\s+["']\.\/wardrobe\.js["']/);
  assert.match(js, /duck_mobile_state_v1/);
  assert.doesNotMatch(js, /["']\/(?:assets|data|css|js|sw\.js)/);
  assert.match(js, /\.setState\(\{\s*wardrobe\b[\s\S]*?\bmode\b[\s\S]*?\bexpression\b[\s\S]*?\}\)/);
  assert.match(js, /\.\/assets\/quack\.wav/);
  assert.match(js, /\.\/assets\/pomodoro_start\.wav/);
  assert.match(js, /tap_action/);

  const html = readWww("index.html");
  assert.match(html, /name="tap-action"\s+value="pet"/);
  assert.match(html, /name="tap-action"\s+value="quack"/);
});

test("mobile UX fixes: inline SVG gradient stroke, 16px input font-size, and non-blocking toast", () => {
  const html = readWww("index.html");
  assert.match(
    html,
    /<circle[^>]*id="pomo-ring-progress"[^>]*stroke="url\(#pomo-grad\)"/,
    "#pomo-ring-progress must use inline SVG stroke=\"url(#pomo-grad)\"",
  );

  const css = readWww("css/app.css");
  const pomoRule = css.match(/\.pomo-ring-progress\s*\{([^}]*)\}/);
  assert.ok(pomoRule, ".pomo-ring-progress CSS rule must exist");
  assert.doesNotMatch(
    pomoRule[1],
    /stroke\s*:\s*url\(#pomo-grad\)/,
    "Remove external CSS url(#pomo-grad) from .pomo-ring-progress",
  );
  assert.doesNotMatch(
    pomoRule[1],
    /(?:^|[;\s])stroke\s*:/,
    "Avoid CSS stroke overriding inline SVG gradient attribute on .pomo-ring-progress",
  );

  const chatInputRule = css.match(/\.chat-input\s*\{([^}]*)\}/);
  assert.ok(chatInputRule, ".chat-input CSS rule must exist");
  assert.match(chatInputRule[1], /font-size:\s*16px\s*;/, ".chat-input must use font-size: 16px");

  const fieldControlsRule = css.match(/\.field input\[type="text"\][^{]*\{([^}]*)\}/);
  assert.ok(fieldControlsRule, ".field input/select/textarea CSS rule must exist");
  assert.match(fieldControlsRule[1], /font-size:\s*16px\s*;/, ".field controls must use font-size: 16px");

  const toastRule = css.match(/\.toast\s*\{([^}]*)\}/);
  assert.ok(toastRule, ".toast CSS rule must exist");
  assert.match(toastRule[1], /pointer-events:\s*none\s*;/, ".toast must set pointer-events: none");
});
