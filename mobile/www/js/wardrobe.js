/**
 * Shared 4-layer wardrobe model and frame-locked canvas stage renderer.
 * Pure vanilla ES module matching code/wardrobe.py semantics.
 */

export const DEFAULT_WARDROBE = Object.freeze({
  coat: "yellow",
  headwear: "none",
  facewear: "none",
  neckwear: "none",
});

export const OPAQUE_FACEWEARS = Object.freeze(["sunglasses", "pixel_shades"]);

const FALLBACK_META = Object.freeze({
  coats: Object.freeze({
    yellow: "经典明黄",
    white: "软萌奶白",
    black: "星空夜黑",
  }),
  headwears: Object.freeze({
    none: "无头饰",
    crown: "金色小皇冠",
    beanie: "暖冬毛线帽",
    sprout: "呆萌小草芽",
    halo: "天使小光环",
  }),
  facewears: Object.freeze({
    none: "无脸饰",
    sunglasses: "酷炫黑墨镜",
    glasses: "学霸圆框眼镜",
    pixel_shades: "像素墨镜",
    blush: "元气腮红",
  }),
  neckwears: Object.freeze({
    none: "无服饰",
    scarf: "温暖红围巾",
    bowtie: "绅士蝴蝶结",
    tie: "早八小领带",
    bell: "金色小铃铛",
  }),
  presets: Object.freeze({
    classic: Object.freeze({ coat: "yellow", headwear: "none", facewear: "none", neckwear: "none" }),
    sunglasses: Object.freeze({
      coat: "yellow",
      headwear: "none",
      facewear: "sunglasses",
      neckwear: "none",
    }),
    crown: Object.freeze({ coat: "yellow", headwear: "crown", facewear: "none", neckwear: "none" }),
    scarf: Object.freeze({ coat: "yellow", headwear: "none", facewear: "none", neckwear: "scarf" }),
    midnight: Object.freeze({
      coat: "black",
      headwear: "none",
      facewear: "sunglasses",
      neckwear: "scarf",
    }),
  }),
});

const FRAME_COUNT = 12;
const SHEET_FRAME_SIZE = 300;

function resolveMeta(wardrobeMeta) {
  const src = wardrobeMeta && typeof wardrobeMeta === "object" ? wardrobeMeta : {};
  return {
    coats: src.coats && typeof src.coats === "object" ? src.coats : FALLBACK_META.coats,
    headwears:
      src.headwears && typeof src.headwears === "object" ? src.headwears : FALLBACK_META.headwears,
    facewears:
      src.facewears && typeof src.facewears === "object" ? src.facewears : FALLBACK_META.facewears,
    neckwears:
      src.neckwears && typeof src.neckwears === "object" ? src.neckwears : FALLBACK_META.neckwears,
    presets: src.presets && typeof src.presets === "object" ? src.presets : FALLBACK_META.presets,
  };
}

function pickValid(value, options, fallback) {
  if (typeof value === "string" && Object.hasOwn(options, value)) {
    return value;
  }
  return fallback;
}

function pickRandomKey(options, rng) {
  const keys = Object.keys(options);
  const idx = Math.min(keys.length - 1, Math.max(0, Math.floor(rng() * keys.length)));
  return keys[idx];
}

export function normalizeWardrobe(raw, wardrobeMeta) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return { ...DEFAULT_WARDROBE };
  }
  const meta = resolveMeta(wardrobeMeta);
  return {
    coat: pickValid(raw.coat, meta.coats, DEFAULT_WARDROBE.coat),
    headwear: pickValid(raw.headwear, meta.headwears, DEFAULT_WARDROBE.headwear),
    facewear: pickValid(raw.facewear, meta.facewears, DEFAULT_WARDROBE.facewear),
    neckwear: pickValid(raw.neckwear, meta.neckwears, DEFAULT_WARDROBE.neckwear),
  };
}

export function presetToWardrobe(presetKey, wardrobeMeta) {
  const meta = resolveMeta(wardrobeMeta);
  if (typeof presetKey === "string" && Object.hasOwn(meta.presets, presetKey)) {
    return normalizeWardrobe(meta.presets[presetKey], wardrobeMeta);
  }
  return { ...DEFAULT_WARDROBE };
}

export function matchingPreset(state, wardrobeMeta) {
  const meta = resolveMeta(wardrobeMeta);
  const current = normalizeWardrobe(state, wardrobeMeta);
  for (const [key, preset] of Object.entries(meta.presets)) {
    if (
      preset &&
      current.coat === preset.coat &&
      current.headwear === preset.headwear &&
      current.facewear === preset.facewear &&
      current.neckwear === preset.neckwear
    ) {
      return key;
    }
  }
  return null;
}

export function visibleFacewear(state, isHappy = false) {
  const facewear = typeof state?.facewear === "string" ? state.facewear : "none";
  if (isHappy && OPAQUE_FACEWEARS.includes(facewear)) {
    return "none";
  }
  return facewear;
}

export function randomWardrobe(wardrobeMeta, rng = Math.random) {
  const meta = resolveMeta(wardrobeMeta);
  return {
    coat: pickRandomKey(meta.coats, rng),
    headwear: pickRandomKey(meta.headwears, rng),
    facewear: pickRandomKey(meta.facewears, rng),
    neckwear: pickRandomKey(meta.neckwears, rng),
  };
}

function resolveExpression(exprOrHappy) {
  if (exprOrHappy === "quack") return "quack";
  if (exprOrHappy === "happy" || exprOrHappy === true) return "happy";
  return "normal";
}

export function layerNamesForState(state, exprOrHappy = false) {
  const normalized = normalizeWardrobe(state);
  const expr = resolveExpression(exprOrHappy);
  const suffix = expr === "happy" ? "_happy" : expr === "quack" ? "_quack" : "";
  const layers = [`coat_${normalized.coat}${suffix}`];
  if (normalized.neckwear !== "none") {
    layers.push(`neck_${normalized.neckwear}`);
  }
  const face = visibleFacewear(normalized, expr === "happy");
  if (face !== "none") {
    layers.push(`face_${face}`);
  }
  if (normalized.headwear !== "none") {
    layers.push(`head_${normalized.headwear}`);
  }
  return layers;
}

export class DuckStageRenderer {
  constructor(canvas, assetsBase = "./assets/wardrobe", { size = 240, fps = 20 } = {}) {
    this.canvas = canvas;
    this.ctx = canvas?.getContext?.("2d") ?? null;
    this.assetsBase = String(assetsBase).replace(/\/+$/, "");
    this.size = size;
    this.fps = fps;
    this.frameIntervalMs = 1000 / fps;
    this.cache = new Map();
    this._loading = new Map();
    this.wardrobe = { ...DEFAULT_WARDROBE };
    this.mode = "png";
    this.expression = "normal";
    this.isHappy = false;
    this.frameIdx = 0;
    this._rafId = null;
    this._lastFrameAt = 0;
    this._destroyed = false;
    this._renderGen = 0;
    this._lastDpr = 0;
  }

  _urlForLayer(layerName, mode) {
    if (mode === "gif") {
      return `${this.assetsBase}/gif_sheets/${layerName}_sheet.png`;
    }
    return `${this.assetsBase}/png/${layerName}.png`;
  }

  _syncCanvasSize() {
    if (!this.canvas || !this.ctx) {
      return;
    }
    const dpr = Math.max(1, globalThis.devicePixelRatio || 1);
    const targetPx = Math.round(this.size * dpr);
    if (this.canvas.width !== targetPx || this.canvas.height !== targetPx || this._lastDpr !== dpr) {
      this.canvas.width = targetPx;
      this.canvas.height = targetPx;
      if (this.canvas.style) {
        this.canvas.style.width = `${this.size}px`;
        this.canvas.style.height = `${this.size}px`;
      }
      this._lastDpr = dpr;
    }
    if (typeof this.ctx.setTransform === "function") {
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
  }

  _loadImage(url) {
    const cached = this.cache.get(url);
    if (cached) {
      return Promise.resolve(cached);
    }
    const inflight = this._loading.get(url);
    if (inflight) {
      return inflight;
    }
    const promise = new Promise((resolve, reject) => {
      const img = new globalThis.Image();
      img.onload = () => {
        this._loading.delete(url);
        if (!this._destroyed) {
          this.cache.set(url, img);
        }
        resolve(img);
      };
      img.onerror = (err) => {
        this._loading.delete(url);
        reject(err ?? new Error(`Failed to load image: ${url}`));
      };
      img.src = url;
    });
    this._loading.set(url, promise);
    return promise;
  }

  async setState({ wardrobe, mode, isHappy, expression } = {}) {
    if (this._destroyed) {
      return;
    }

    const nextWardrobe = wardrobe !== undefined ? normalizeWardrobe(wardrobe) : this.wardrobe;
    const nextMode = mode !== undefined ? (mode === "gif" ? "gif" : "png") : this.mode;
    let nextExpr = this.expression;
    if (expression !== undefined) {
      nextExpr = resolveExpression(expression);
    } else if (isHappy !== undefined) {
      nextExpr = isHappy ? "happy" : "normal";
    }

    const gen = ++this._renderGen;
    const layers = layerNamesForState(nextWardrobe, nextExpr);
    const urls = layers.map((name) => this._urlForLayer(name, nextMode));
    await Promise.allSettled(urls.map((url) => this._loadImage(url)));

    if (gen !== this._renderGen || this._destroyed) {
      return;
    }
    this.wardrobe = nextWardrobe;
    this.mode = nextMode;
    this.expression = nextExpr;
    this.isHappy = nextExpr === "happy";
    this.renderFrame(this.frameIdx);
    if (this.mode === "gif") {
      this.start();
    } else {
      this.stop();
    }
  }

  renderFrame(frameIdx = 0) {
    if (this._destroyed || !this.ctx) {
      return;
    }
    this._syncCanvasSize();
    const idx = ((Math.trunc(frameIdx) % FRAME_COUNT) + FRAME_COUNT) % FRAME_COUNT;
    this.frameIdx = idx;
    this.ctx.clearRect(0, 0, this.size, this.size);

    const layers = layerNamesForState(this.wardrobe, this.expression);
    for (const layerName of layers) {
      const img = this.cache.get(this._urlForLayer(layerName, this.mode));
      if (!img) {
        continue;
      }
      if (this.mode === "gif") {
        this.ctx.drawImage(
          img,
          idx * SHEET_FRAME_SIZE,
          0,
          SHEET_FRAME_SIZE,
          SHEET_FRAME_SIZE,
          0,
          0,
          this.size,
          this.size,
        );
      } else {
        this.ctx.drawImage(img, 0, 0, this.size, this.size);
      }
    }
  }

  start() {
    if (this._destroyed || this.mode !== "gif" || this._rafId !== null) {
      return;
    }
    if (typeof globalThis.requestAnimationFrame !== "function") {
      return;
    }
    this._lastFrameAt = globalThis.performance?.now?.() ?? Date.now();
    const tick = (timestamp) => {
      if (this._destroyed || this.mode !== "gif") {
        this._rafId = null;
        return;
      }
      const now = typeof timestamp === "number" ? timestamp : (globalThis.performance?.now?.() ?? Date.now());
      const elapsed = now - this._lastFrameAt;
      if (elapsed >= this.frameIntervalMs) {
        const steps = Math.floor(elapsed / this.frameIntervalMs);
        this._lastFrameAt += steps * this.frameIntervalMs;
        this.renderFrame((this.frameIdx + steps) % FRAME_COUNT);
      }
      this._rafId = globalThis.requestAnimationFrame(tick);
    };
    this._rafId = globalThis.requestAnimationFrame(tick);
  }

  stop() {
    if (this._rafId !== null) {
      globalThis.cancelAnimationFrame?.(this._rafId);
      this._rafId = null;
    }
  }

  destroy() {
    this._destroyed = true;
    this.stop();
    this.cache.clear();
    this._loading.clear();
  }
}
