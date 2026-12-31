import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { DialogueEngine, LifeScheduler } from "../mobile/www/js/duck_brain.js";
import { QuackPlayer } from "../mobile/www/js/quack.js";
import { overlayOptions } from "../mobile/www/js/overlay.js";
import {
  PROTOCOLS,
  PROVIDER_PRESETS,
  DEFAULT_CHAT_SYSTEM_PROMPT,
  DEFAULT_DEBUG_SYSTEM_PROMPT,
  MAX_HISTORY_MESSAGES,
  AIError,
  defaultAIConfig,
  normalizeAIConfig,
  isAIConfigReady,
  effectiveSystemPrompt,
  buildRequest,
  parseResponse,
  sendChat,
  testConnection,
} from "../mobile/www/js/ai_client.js";
import {
  DEFAULT_WARDROBE,
  OPAQUE_FACEWEARS,
  normalizeWardrobe,
  presetToWardrobe,
  matchingPreset,
  visibleFacewear,
  randomWardrobe,
  layerNamesForState,
  DuckStageRenderer,
} from "../mobile/www/js/wardrobe.js";

const __dirname = dirname(fileURLToPath(import.meta.url));

test("overlay only receives appearance and playback preferences", () => {
  const options = overlayOptions({
    wardrobe: { ...DEFAULT_WARDROBE, facewear: "glasses" },
    mode: "gif", tap_action: "quack", sound_enabled: false, ai: { api_key: "private" },
  }, 96);
  assert.deepEqual(options, {
    ...DEFAULT_WARDROBE, facewear: "glasses", animated: true, quack: true, sound: false, size: 96,
  });
});

test("rapid taps reuse the decoded quack but keep independent playheads", async (t) => {
  const buffer = {};
  const started = [];
  const stopped = [];
  const context = {
    decodeAudioData: t.mock.fn(async () => buffer),
    createGain: () => ({ gain: {}, connect() {} }),
    createBufferSource: () => ({
      connect() {},
      start() { started.push(this); },
      stop() { stopped.push(this); },
    }),
  };
  const fetch = t.mock.method(globalThis, "fetch", async () => ({ arrayBuffer: async () => new ArrayBuffer(1) }));
  const player = new QuackPlayer("./assets/quack.wav");
  await Promise.all([player.prepare(context), player.prepare(context)]);
  assert.equal(fetch.mock.callCount(), 1);
  assert.equal(context.decodeAudioData.mock.callCount(), 1);
  for (let i = 0; i < 10; i++) player.play();
  assert.equal(new Set(started).size, 10);
  assert.ok(started.every((s) => s.buffer === buffer));
  assert.equal(stopped.length, 0);
  started[0].onended();
  player.stopAll();
  assert.equal(stopped.length, 9);
  assert.equal(player.active.size, 0);
});
const ROOT = resolve(__dirname, "..");
const CORPUS_PATH = resolve(ROOT, "mobile/www/data/corpus.json");
const CORPUS = JSON.parse(readFileSync(CORPUS_PATH, "utf-8"));

function fixedRng(value = 0) {
  return () => value;
}

function sequenceRng(values) {
  let i = 0;
  return () => {
    const val = values[i % values.length];
    i += 1;
    return val;
  };
}

function makeMockResponse({ ok = true, status = 200, body = "" } = {}) {
  const raw = typeof body === "string" ? body : JSON.stringify(body);
  return {
    ok,
    status,
    async text() {
      return raw;
    },
    async json() {
      return JSON.parse(raw);
    },
  };
}

// ---------------------------------------------------------------------------
// DialogueEngine & LifeScheduler (duck_brain.js)
// ---------------------------------------------------------------------------

test("DialogueEngine matches Dongwu Bridge and Soochow University keywords", () => {
  const engine = new DialogueEngine(CORPUS, fixedRng(0));

  const bridgeReply = engine.replyChat("今天骑车过东吴桥好累");
  assert.ok(CORPUS.chat_intents[0].replies.includes(bridgeReply));

  const sudaReply = engine.replyChat("想去天赐庄本部吃苏式面");
  assert.ok(CORPUS.chat_intents[1].replies.includes(sudaReply));
});

test("DialogueEngine handles empty input and fallback replies", () => {
  const engine = new DialogueEngine(CORPUS, fixedRng(0.5));

  assert.equal(
    engine.replyChat("   "),
    "想到什么就随便打几个字发给我吧，我一直都在听~",
  );
  assert.equal(
    engine.replyDebug("\t\n"),
    "别急，想到什么就打几个字发给我，我们一步一步慢慢理~",
  );

  const fallback = engine.replyChat("xyz_unmatched_token_12345");
  assert.ok(CORPUS.fallback_replies.includes(fallback));
});

test("DialogueEngine petResponse picks from corpus.pet_responses", () => {
  const engine = new DialogueEngine(CORPUS, fixedRng(0));
  assert.equal(engine.petResponse(), CORPUS.pet_responses[0]);
});

test("DialogueEngine debug flow progresses 5 steps, prepends empathy, loops, and resets on aha", () => {
  const engine = new DialogueEngine(CORPUS, fixedRng(0));

  const step0 = engine.startDebug();
  assert.equal(step0, CORPUS.debug_steps[0]);
  assert.equal(engine.debugStep, 0);

  const step1 = engine.replyDebug("这里突然报错了");
  assert.equal(step1, `${CORPUS.empathy_prefixes[0]}\n${CORPUS.debug_steps[1]}`);
  assert.equal(engine.debugStep, 1);

  assert.equal(engine.replyDebug("我看到输出不对劲"), `${CORPUS.empathy_prefixes[0]}\n${CORPUS.debug_steps[2]}`);
  assert.equal(engine.replyDebug("我刚改了循环条件"), CORPUS.debug_steps[3]);
  assert.equal(engine.replyDebug("变量好像是空的"), CORPUS.debug_steps[4]);
  assert.equal(engine.debugStep, 4);

  const loopReply = engine.replyDebug("我再检查一下日志");
  assert.ok(CORPUS.debug_loop.includes(loopReply));
  assert.equal(engine.debugStep, 4);

  const stuckLoop = engine.replyDebug("还是闪退了");
  assert.equal(stuckLoop, `${CORPUS.empathy_prefixes[0]}\n${CORPUS.debug_loop[0]}`);

  const celebration = engine.celebrateAha();
  assert.ok(CORPUS.aha_celebrations.includes(celebration));
  assert.equal(engine.debugStep, 0);
});

test("LifeScheduler classifies all 5 time periods accurately", () => {
  const scheduler = new LifeScheduler(CORPUS, 45, fixedRng(0));

  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 6, 0)), "morning");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 10, 59)), "morning");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 11, 0)), "noon");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 13, 59)), "noon");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 14, 0)), "afternoon");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 17, 59)), "afternoon");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 18, 0)), "evening");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 22, 59)), "evening");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 23, 0)), "late_night");
  assert.equal(scheduler.getPeriod(new Date(2026, 11, 30, 5, 59)), "late_night");
});

test("LifeScheduler respects DND, force, and 45-minute rest reminder priority", () => {
  const scheduler = new LifeScheduler(CORPUS, 45, fixedRng(0));
  const base = new Date(2026, 11, 30, 15, 0);
  scheduler.lastRestTime = base.getTime();

  assert.equal(scheduler.pickTopic({ now: base, dnd: true, force: false }), null);

  const forcedTopic = scheduler.pickTopic({ now: base, dnd: true, force: true });
  assert.ok(CORPUS.period_topics.afternoon.includes(forcedTopic));

  const beforeRest = new Date(base.getTime() + 44 * 60_000);
  const regularTopic = scheduler.pickTopic({ now: beforeRest });
  assert.ok(CORPUS.period_topics.afternoon.includes(regularTopic));

  const atRest = new Date(base.getTime() + 45 * 60_000);
  const restReply = scheduler.pickTopic({ now: atRest });
  assert.ok(CORPUS.rest_care.includes(restReply));
  assert.equal(scheduler.lastRestTime, atRest.getTime());

  const rightAfterRest = new Date(atRest.getTime() + 5 * 60_000);
  const afterRestTopic = scheduler.pickTopic({ now: rightAfterRest });
  assert.ok(CORPUS.period_topics.afternoon.includes(afterRestTopic));
});

// ---------------------------------------------------------------------------
// Wardrobe helpers & DuckStageRenderer (wardrobe.js)
// ---------------------------------------------------------------------------

test("wardrobe defaults, OPAQUE_FACEWEARS, and normalizeWardrobe handle corrupt inputs", () => {
  assert.deepEqual(DEFAULT_WARDROBE, {
    coat: "yellow",
    headwear: "none",
    facewear: "none",
    neckwear: "none",
  });
  assert.deepEqual(OPAQUE_FACEWEARS, ["sunglasses", "pixel_shades"]);

  const meta = CORPUS.wardrobe;
  assert.deepEqual(normalizeWardrobe(null, meta), DEFAULT_WARDROBE);
  assert.deepEqual(normalizeWardrobe(undefined, meta), DEFAULT_WARDROBE);
  assert.deepEqual(normalizeWardrobe("bad-string", meta), DEFAULT_WARDROBE);
  assert.deepEqual(normalizeWardrobe(["black"], meta), DEFAULT_WARDROBE);
  assert.deepEqual(
    normalizeWardrobe(
      {
        coat: "rainbow",
        headwear: "__proto__",
        facewear: "glasses",
        neckwear: 123,
      },
      meta,
    ),
    {
      coat: "yellow",
      headwear: "none",
      facewear: "glasses",
      neckwear: "none",
    },
  );
  assert.deepEqual(
    normalizeWardrobe({ coat: "white", headwear: "beanie" }, meta),
    {
      coat: "white",
      headwear: "beanie",
      facewear: "none",
      neckwear: "none",
    },
  );
  assert.deepEqual(normalizeWardrobe({ coat: "black" }), {
    coat: "black",
    headwear: "none",
    facewear: "none",
    neckwear: "none",
  });
});

test("presetToWardrobe, matchingPreset, visibleFacewear, layerNamesForState, and randomWardrobe", () => {
  const meta = CORPUS.wardrobe;

  const midnight = presetToWardrobe("midnight", meta);
  assert.deepEqual(midnight, {
    coat: "black",
    headwear: "none",
    facewear: "sunglasses",
    neckwear: "scarf",
  });
  assert.equal(matchingPreset(midnight, meta), "midnight");
  assert.deepEqual(presetToWardrobe("nonexistent", meta), DEFAULT_WARDROBE);
  assert.equal(
    matchingPreset({ coat: "white", headwear: "halo", facewear: "blush", neckwear: "bell" }, meta),
    null,
  );

  // Opaque facewear hides when happy; transparent/blush remain visible
  assert.equal(visibleFacewear({ facewear: "sunglasses" }, true), "none");
  assert.equal(visibleFacewear({ facewear: "pixel_shades" }, true), "none");
  assert.equal(visibleFacewear({ facewear: "sunglasses" }, false), "sunglasses");
  assert.equal(visibleFacewear({ facewear: "glasses" }, true), "glasses");
  assert.equal(visibleFacewear({ facewear: "blush" }, true), "blush");

  // Exact layer stack order: coat -> neckwear -> visibleFacewear -> headwear
  const full = {
    coat: "white",
    neckwear: "bowtie",
    facewear: "sunglasses",
    headwear: "crown",
  };
  assert.deepEqual(layerNamesForState(full, false), [
    "coat_white",
    "neck_bowtie",
    "face_sunglasses",
    "head_crown",
  ]);
  assert.deepEqual(layerNamesForState(full, true), [
    "coat_white_happy",
    "neck_bowtie",
    "head_crown",
  ]);
  assert.deepEqual(
    layerNamesForState({ ...full, facewear: "glasses" }, true),
    ["coat_white_happy", "neck_bowtie", "face_glasses", "head_crown"],
  );
  // Quack expression uses coat_<coat>_quack and preserves opaque facewear (sunglasses/pixel_shades)
  assert.deepEqual(layerNamesForState(full, "quack"), [
    "coat_white_quack",
    "neck_bowtie",
    "face_sunglasses",
    "head_crown",
  ]);
  assert.deepEqual(layerNamesForState(full, "happy"), [
    "coat_white_happy",
    "neck_bowtie",
    "head_crown",
  ]);

  // Verify every emitted layer asset actually exists on disk (normal + quack)
  for (const layer of [...layerNamesForState(full, false), ...layerNamesForState(full, "quack")]) {
    assert.ok(existsSync(resolve(ROOT, `mobile/www/assets/wardrobe/png/${layer}.png`)));
    assert.ok(existsSync(resolve(ROOT, `mobile/www/assets/wardrobe/gif_sheets/${layer}_sheet.png`)));
  }

  const picked = randomWardrobe(meta, sequenceRng([0.99, 0.25, 0.5, 0.75]));
  assert.ok(Object.hasOwn(meta.coats, picked.coat));
  assert.ok(Object.hasOwn(meta.headwears, picked.headwear));
  assert.ok(Object.hasOwn(meta.facewears, picked.facewear));
  assert.ok(Object.hasOwn(meta.neckwears, picked.neckwear));
});

test("DuckStageRenderer frame-locks all layers in gif mode and stops rAF in png mode", async () => {
  const prevImage = globalThis.Image;
  const prevRaf = globalThis.requestAnimationFrame;
  const prevCancelRaf = globalThis.cancelAnimationFrame;
  const prevDpr = globalThis.devicePixelRatio;

  const drawCalls = [];
  const rafQueue = new Map();
  let nextRafId = 1;
  let cancelledRafs = [];

  globalThis.devicePixelRatio = 2;
  globalThis.Image = class FakeImage {
    constructor() {
      this.onload = null;
      this.onerror = null;
      this._src = "";
    }
    set src(url) {
      this._src = url;
      queueMicrotask(() => this.onload?.());
    }
    get src() {
      return this._src;
    }
  };
  globalThis.requestAnimationFrame = (cb) => {
    const id = nextRafId++;
    rafQueue.set(id, cb);
    return id;
  };
  globalThis.cancelAnimationFrame = (id) => {
    cancelledRafs.push(id);
    rafQueue.delete(id);
  };

  try {
    const ctx = {
      clearRect(...args) {
        drawCalls.push({ op: "clear", args });
      },
      drawImage(img, ...args) {
        drawCalls.push({ op: "draw", src: img.src, args });
      },
      setTransform() {},
    };
    const canvas = {
      width: 0,
      height: 0,
      style: {},
      getContext() {
        return ctx;
      },
    };

    const renderer = new DuckStageRenderer(canvas, "./assets/wardrobe", { size: 240, fps: 20 });
    await renderer.setState({
      wardrobe: { coat: "black", neckwear: "scarf", facewear: "sunglasses", headwear: "crown" },
      mode: "gif",
      isHappy: false,
    });

    assert.equal(canvas.width, 480);
    assert.equal(canvas.height, 480);
    assert.equal(rafQueue.size, 1);

    drawCalls.length = 0;
    renderer.renderFrame(7);
    const drawn = drawCalls.filter((c) => c.op === "draw");
    assert.equal(drawn.length, 4);
    assert.deepEqual(
      drawn.map((c) => c.src),
      [
        "./assets/wardrobe/gif_sheets/coat_black_sheet.png",
        "./assets/wardrobe/gif_sheets/neck_scarf_sheet.png",
        "./assets/wardrobe/gif_sheets/face_sunglasses_sheet.png",
        "./assets/wardrobe/gif_sheets/head_crown_sheet.png",
      ],
    );
    for (const call of drawn) {
      assert.deepEqual(call.args, [7 * 300, 0, 300, 300, 0, 0, 240, 240]);
    }

    // Quack expression in GIF mode uses coat_black_quack_sheet while preserving sunglasses
    drawCalls.length = 0;
    await renderer.setState({ expression: "quack" });
    const quackDrawn = drawCalls.filter((c) => c.op === "draw");
    assert.deepEqual(
      quackDrawn.map((c) => c.src),
      [
        "./assets/wardrobe/gif_sheets/coat_black_quack_sheet.png",
        "./assets/wardrobe/gif_sheets/neck_scarf_sheet.png",
        "./assets/wardrobe/gif_sheets/face_sunglasses_sheet.png",
        "./assets/wardrobe/gif_sheets/head_crown_sheet.png",
      ],
    );

    await renderer.setState({ mode: "png", expression: "normal" });
    assert.equal(rafQueue.size, 0);
    assert.ok(cancelledRafs.length >= 1);

    renderer.destroy();
  } finally {
    globalThis.Image = prevImage;
    globalThis.requestAnimationFrame = prevRaf;
    globalThis.cancelAnimationFrame = prevCancelRaf;
    globalThis.devicePixelRatio = prevDpr;
  }
});

// ---------------------------------------------------------------------------
// AI Client (ai_client.js)
// ---------------------------------------------------------------------------

test("ai_client constants match Python protocol and 11 preset definitions", () => {
  assert.deepEqual(Object.keys(PROTOCOLS), [
    "openai_chat",
    "openai_responses",
    "anthropic",
    "gemini",
  ]);
  assert.deepEqual(Object.keys(PROVIDER_PRESETS), [
    "deepseek",
    "openai",
    "openai_responses",
    "anthropic",
    "gemini",
    "siliconflow",
    "dashscope",
    "moonshot",
    "zhipu",
    "ollama",
    "custom",
  ]);
  assert.equal(MAX_HISTORY_MESSAGES, 20);
  assert.equal(PROVIDER_PRESETS.zhipu.base_url, "https://open.bigmodel.cn/api/paas/v4");
  assert.equal(PROVIDER_PRESETS.ollama.base_url, "http://127.0.0.1:11434/v1");
  assert.ok(DEFAULT_CHAT_SYSTEM_PROMPT.includes("小黄鸭"));
  assert.ok(DEFAULT_DEBUG_SYSTEM_PROMPT.includes("小黄鸭调试"));
});

test("defaultAIConfig, normalizeAIConfig, isAIConfigReady, and effectiveSystemPrompt", () => {
  const def = defaultAIConfig();
  assert.deepEqual(def, {
    enabled: false,
    provider_preset: "deepseek",
    protocol: "openai_chat",
    base_url: "https://api.deepseek.com/v1",
    api_key: "",
    model: "deepseek-chat",
    system_prompt: "",
    temperature: 0.7,
    timeout_sec: 30,
  });

  assert.deepEqual(normalizeAIConfig(null), def);
  assert.deepEqual(normalizeAIConfig("corrupt"), def);

  const clamped = normalizeAIConfig({
    enabled: true,
    provider_preset: "unknown_preset",
    protocol: "toString",
    base_url: 123,
    api_key: null,
    model: {},
    system_prompt: false,
    temperature: 9.9,
    timeout_sec: 999,
  });
  assert.equal(clamped.enabled, true);
  assert.equal(clamped.provider_preset, "deepseek");
  assert.equal(clamped.protocol, "openai_chat");
  assert.equal(clamped.base_url, "https://api.deepseek.com/v1");
  assert.equal(clamped.api_key, "");
  assert.equal(clamped.model, "deepseek-chat");
  assert.equal(clamped.system_prompt, "");
  assert.equal(clamped.temperature, 1.5);
  assert.equal(clamped.timeout_sec, 120);

  const low = normalizeAIConfig({ temperature: -2, timeout_sec: 1 });
  assert.equal(low.temperature, 0.0);
  assert.equal(low.timeout_sec, 5);

  assert.equal(isAIConfigReady(def), false);
  assert.equal(isAIConfigReady({ ...def, enabled: true }), false);
  assert.equal(isAIConfigReady({ ...def, enabled: true, api_key: "sk-test" }), true);
  assert.equal(
    isAIConfigReady({
      ...def,
      enabled: true,
      provider_preset: "ollama",
      base_url: "http://127.0.0.1:11434/v1",
      model: "qwen2.5:7b",
      api_key: "",
    }),
    true,
  );
  assert.equal(
    isAIConfigReady({ ...def, enabled: true, api_key: "sk-test", protocol: "bad" }),
    false,
  );

  assert.equal(effectiveSystemPrompt(def, "chat"), DEFAULT_CHAT_SYSTEM_PROMPT);
  assert.equal(effectiveSystemPrompt({ ...def, system_prompt: "  自定义人设 " }, "chat"), "自定义人设");
  assert.equal(effectiveSystemPrompt({ ...def, system_prompt: "自定义人设" }, "debug"), DEFAULT_DEBUG_SYSTEM_PROMPT);
});

test("buildRequest normalizes URLs, headers, and trims history across all 4 protocols", () => {
  const longHistory = Array.from({ length: 25 }, (_, i) => ({
    role: i % 2 === 0 ? "user" : "assistant",
    content: `msg-${i}`,
  }));
  longHistory.push({ role: "system", content: "ignored" });
  longHistory.push({ role: "user", content: "   " });

  // openai_chat: bare domain, Zhipu /api/paas/v4/, full endpoint
  const bareOpenAI = buildRequest(
    { ...defaultAIConfig(), base_url: "https://api.deepseek.com", api_key: "sk-1", model: "deepseek-chat" },
    longHistory,
    "你好",
  );
  assert.equal(bareOpenAI.url, "https://api.deepseek.com/v1/chat/completions");
  assert.equal(bareOpenAI.headers.Authorization, "Bearer sk-1");
  assert.equal(bareOpenAI.body.messages.length, 22); // 1 system + 20 history + 1 current user
  assert.equal(bareOpenAI.body.messages[1].content, "msg-5");

  const zhipu = buildRequest(
    {
      ...defaultAIConfig(),
      provider_preset: "zhipu",
      base_url: "https://open.bigmodel.cn/api/paas/v4/",
      api_key: "sk-z",
      model: "glm-4-flash",
    },
    [],
    "hi",
  );
  assert.equal(zhipu.url, "https://open.bigmodel.cn/api/paas/v4/chat/completions");

  const fullChat = buildRequest(
    {
      ...defaultAIConfig(),
      base_url: "https://proxy.example.com/custom/chat/completions/",
      api_key: "sk-p",
      model: "m",
    },
    [],
    "hi",
  );
  assert.equal(fullChat.url, "https://proxy.example.com/custom/chat/completions");

  // ollama omits Authorization header when api_key empty
  const ollama = buildRequest(
    {
      ...defaultAIConfig(),
      provider_preset: "ollama",
      base_url: "http://127.0.0.1:11434/v1",
      api_key: "",
      model: "qwen2.5:7b",
    },
    [],
    "hi",
  );
  assert.equal(ollama.headers.Authorization, undefined);

  // openai_responses
  const responses = buildRequest(
    {
      ...defaultAIConfig(),
      protocol: "openai_responses",
      base_url: "https://api.openai.com",
      api_key: "sk-o",
      model: "gpt-4.1-mini",
    },
    [],
    "hi",
    "debug",
  );
  assert.equal(responses.url, "https://api.openai.com/v1/responses");
  assert.equal(responses.body.instructions, DEFAULT_DEBUG_SYSTEM_PROMPT);

  // anthropic includes dangerous-direct-browser-access header
  const anthropic = buildRequest(
    {
      ...defaultAIConfig(),
      protocol: "anthropic",
      base_url: "https://api.anthropic.com/",
      api_key: "sk-ant",
      model: "claude-3-5-haiku-latest",
    },
    [],
    "hi",
  );
  assert.equal(anthropic.url, "https://api.anthropic.com/v1/messages");
  assert.equal(anthropic.headers["x-api-key"], "sk-ant");
  assert.equal(anthropic.headers["anthropic-version"], "2023-06-01");
  assert.equal(anthropic.headers["anthropic-dangerous-direct-browser-access"], "true");

  // gemini uses x-goog-api-key header, NEVER query param, supports /v1beta/ and /v1/
  const geminiBare = buildRequest(
    {
      ...defaultAIConfig(),
      protocol: "gemini",
      base_url: "https://generativelanguage.googleapis.com",
      api_key: "gem-secret",
      model: "gemini-2.5-flash",
    },
    [{ role: "assistant", content: "prev" }],
    "hi",
  );
  assert.equal(
    geminiBare.url,
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
  );
  assert.equal(geminiBare.url.includes("gem-secret"), false);
  assert.equal(geminiBare.url.includes("key="), false);
  assert.equal(geminiBare.headers["x-goog-api-key"], "gem-secret");
  assert.equal(geminiBare.body.contents[0].role, "model");

  const geminiV1Beta = buildRequest(
    {
      ...defaultAIConfig(),
      protocol: "gemini",
      base_url: "https://generativelanguage.googleapis.com/v1beta/",
      api_key: "gem-secret",
      model: "gemini-2.5-flash",
    },
    [],
    "hi",
  );
  assert.equal(
    geminiV1Beta.url,
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
  );

  const geminiV1 = buildRequest(
    {
      ...defaultAIConfig(),
      protocol: "gemini",
      base_url: "https://generativelanguage.googleapis.com/v1/",
      api_key: "gem-secret",
      model: "gemini-2.5-flash",
    },
    [],
    "hi",
  );
  assert.equal(
    geminiV1.url,
    "https://generativelanguage.googleapis.com/v1/models/gemini-2.5-flash:generateContent",
  );
});

test("buildRequest rejects invalid URL schemes and missing credentials with AIError('config')", () => {
  for (const badUrl of ["file:///etc/passwd", "api.openai.com/v1", "ftp://example.com/v1", "https://", ""]) {
    assert.throws(
      () => buildRequest({ ...defaultAIConfig(), base_url: badUrl, api_key: "sk-1" }, [], "hi"),
      (err) => err instanceof AIError && err.kind === "config",
    );
  }
  assert.throws(
    () => buildRequest({ ...defaultAIConfig(), api_key: "" }, [], "hi"),
    (err) => err instanceof AIError && err.kind === "config",
  );
  assert.throws(
    () => buildRequest({ ...defaultAIConfig(), api_key: "sk-1", model: "  " }, [], "hi"),
    (err) => err instanceof AIError && err.kind === "config",
  );
});

test("parseResponse handles all 4 protocols and throws on invalid payloads", () => {
  assert.equal(
    parseResponse("openai_chat", { choices: [{ message: { content: "  嘎嘎  " } }] }),
    "嘎嘎",
  );
  assert.equal(
    parseResponse("openai_chat", {
      choices: [{ message: { content: [{ text: "你好" }, { text: "呀" }] } }],
    }),
    "你好呀",
  );
  assert.equal(
    parseResponse("openai_responses", { output_text: "Responses回复" }),
    "Responses回复",
  );
  assert.equal(
    parseResponse("openai_responses", {
      output: [{ content: [{ text: "第一段" }, { text: "第二段" }] }],
    }),
    "第一段第二段",
  );
  assert.equal(
    parseResponse("anthropic", {
      content: [
        { type: "thinking", text: "ignore" },
        { type: "text", text: "Claude回复" },
      ],
    }),
    "Claude回复",
  );
  assert.equal(
    parseResponse("gemini", {
      candidates: [{ content: { parts: [{ text: "Gemini" }, { text: "回复" }] } }],
    }),
    "Gemini回复",
  );

  assert.throws(
    () => parseResponse("openai_chat", {}),
    (err) => err instanceof AIError && err.kind === "invalid_response",
  );
  assert.throws(
    () => parseResponse("anthropic", { content: [{ type: "thinking", text: "only" }] }),
    (err) => err instanceof AIError && err.kind === "invalid_response",
  );
});

test("sendChat and testConnection work with mocked fetchImpl across protocols and error kinds", async () => {
  const baseCfg = {
    ...defaultAIConfig(),
    enabled: true,
    api_key: "sk-test",
  };

  // Disabled sendChat fails fast without calling fetchImpl
  let called = false;
  await assert.rejects(
    () =>
      sendChat({ ...baseCfg, enabled: false }, [], "hi", "chat", async () => {
        called = true;
        return makeMockResponse();
      }),
    (err) => err instanceof AIError && err.kind === "config",
  );
  assert.equal(called, false);

  // testConnection succeeds even when enabled is false
  const connRes = await testConnection(
    { ...baseCfg, enabled: false },
    async (url, init) => {
      assert.equal(url, "https://api.deepseek.com/v1/chat/completions");
      const parsed = JSON.parse(init.body);
      assert.equal(parsed.messages.at(-1).content, "你好，请回复：连接成功");
      return makeMockResponse({ body: { choices: [{ message: { content: "连接成功" } }] } });
    },
  );
  assert.equal(connRes, "连接成功");

  // All 4 protocols through sendChat
  const cases = [
    {
      protocol: "openai_chat",
      base_url: "https://api.deepseek.com/v1",
      model: "deepseek-chat",
      body: { choices: [{ message: { content: "ok-chat" } }] },
      expected: "ok-chat",
    },
    {
      protocol: "openai_responses",
      base_url: "https://api.openai.com/v1",
      model: "gpt-4.1-mini",
      body: { output_text: "ok-resp" },
      expected: "ok-resp",
    },
    {
      protocol: "anthropic",
      base_url: "https://api.anthropic.com",
      model: "claude-3-5-haiku-latest",
      body: { content: [{ type: "text", text: "ok-ant" }] },
      expected: "ok-ant",
    },
    {
      protocol: "gemini",
      base_url: "https://generativelanguage.googleapis.com",
      model: "gemini-2.5-flash",
      body: { candidates: [{ content: { parts: [{ text: "ok-gem" }] } }] },
      expected: "ok-gem",
    },
  ];
  for (const c of cases) {
    const reply = await sendChat(
      { ...baseCfg, protocol: c.protocol, base_url: c.base_url, model: c.model },
      [],
      "hi",
      "chat",
      async () => makeMockResponse({ body: c.body }),
    );
    assert.equal(reply, c.expected);
  }

  // HTTP error mapping: 401/403 -> auth, 404 -> not_found, 429 -> rate_limit, 500 -> network
  for (const [status, expectedKind] of [
    [401, "auth"],
    [403, "auth"],
    [404, "not_found"],
    [429, "rate_limit"],
    [500, "network"],
  ]) {
    await assert.rejects(
      () => sendChat(baseCfg, [], "hi", "chat", async () => makeMockResponse({ ok: false, status })),
      (err) => err instanceof AIError && err.kind === expectedKind,
    );
  }

  // AbortError -> timeout
  await assert.rejects(
    () =>
      sendChat(baseCfg, [], "hi", "chat", async () => {
        const abortErr = new Error("aborted");
        abortErr.name = "AbortError";
        throw abortErr;
      }),
    (err) => err instanceof AIError && err.kind === "timeout",
  );

  // TypeError (CORS / offline) -> network with friendly CORS + Android APK hint
  await assert.rejects(
    () =>
      sendChat(baseCfg, [], "hi", "chat", async () => {
        throw new TypeError("Failed to fetch");
      }),
    (err) =>
      err instanceof AIError &&
      err.kind === "network" &&
      err.message.includes("CORS") &&
      err.message.includes("Android"),
  );

  // Invalid JSON body -> invalid_response
  await assert.rejects(
    () =>
      sendChat(baseCfg, [], "hi", "chat", async () => makeMockResponse({ body: "<html>bad</html>" })),
    (err) => err instanceof AIError && err.kind === "invalid_response",
  );
});

test("sendChat uses CapacitorHttp.post when native Capacitor runtime is active and fetchImpl is omitted", async () => {
  const prevCapacitor = globalThis.Capacitor;
  const calls = [];
  globalThis.Capacitor = {
    isNativePlatform: () => true,
    Plugins: {
      CapacitorHttp: {
        async post(options) {
          calls.push(options);
          return {
            status: 200,
            data: JSON.stringify({ choices: [{ message: { content: "cap-ok" } }] }),
          };
        },
      },
    },
  };

  try {
    const cfg = { ...defaultAIConfig(), enabled: true, api_key: "sk-cap" };
    const reply = await sendChat(cfg, [], "你好");
    assert.equal(reply, "cap-ok");
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, "https://api.deepseek.com/v1/chat/completions");
    assert.equal(calls[0].headers.Authorization, "Bearer sk-cap");
    assert.equal(calls[0].connectTimeout, 30_000);
    assert.equal(calls[0].readTimeout, 30_000);

    // Non-2xx status from CapacitorHttp maps identically to AIError
    globalThis.Capacitor.Plugins.CapacitorHttp.post = async () => ({ status: 401, data: {} });
    await assert.rejects(
      () => sendChat(cfg, [], "你好"),
      (err) => err instanceof AIError && err.kind === "auth",
    );

    // Malformed string data from CapacitorHttp -> invalid_response
    globalThis.Capacitor.Plugins.CapacitorHttp.post = async () => ({ status: 200, data: "not-json" });
    await assert.rejects(
      () => sendChat(cfg, [], "你好"),
      (err) => err instanceof AIError && err.kind === "invalid_response",
    );
  } finally {
    globalThis.Capacitor = prevCapacitor;
  }
});

test("sendChat triggers AbortController timeout when request exceeds timeout_sec", async () => {
  const cfg = { ...defaultAIConfig(), enabled: true, api_key: "sk-t", timeout_sec: 0.05 };
  await assert.rejects(
    () =>
      sendChat(
        cfg,
        [],
        "hi",
        "chat",
        (_url, init) =>
          new Promise((_resolve, reject) => {
            init.signal.addEventListener("abort", () => {
              const err = new Error("aborted");
              err.name = "AbortError";
              reject(err);
            });
          }),
      ),
    (err) => err instanceof AIError && err.kind === "timeout",
  );
});

test("sendChat keeps timeout timer active while reading stalled response.text()", async () => {
  const cfg = { ...defaultAIConfig(), enabled: true, api_key: "sk-t", timeout_sec: 0.05 };
  await assert.rejects(
    () =>
      sendChat(cfg, [], "hi", "chat", async (_url, init) => ({
        ok: true,
        status: 200,
        text: () =>
          new Promise((_resolve, reject) => {
            const onAbort = () => {
              const err = new Error("body aborted");
              err.name = "AbortError";
              reject(err);
            };
            if (init.signal.aborted) {
              onAbort();
              return;
            }
            init.signal.addEventListener("abort", onAbort, { once: true });
            // Safety guard so RED fails quickly instead of hanging the test runner
            setTimeout(() => reject(new Error("timer was cleared before response.text() completed")), 180);
          }),
      })),
    (err) => err instanceof AIError && err.kind === "timeout",
  );
});

test("DuckStageRenderer.setState keeps previous layers rendered while preloading next state", async () => {
  const prevImage = globalThis.Image;
  const prevRaf = globalThis.requestAnimationFrame;
  const prevCancelRaf = globalThis.cancelAnimationFrame;
  const prevDpr = globalThis.devicePixelRatio;

  const drawCalls = [];
  const pendingLoads = new Map();
  let gateNewLoads = false;
  let nextRafId = 1;
  const rafQueue = new Map();

  globalThis.devicePixelRatio = 1;
  globalThis.Image = class ControlledImage {
    constructor() {
      this.onload = null;
      this.onerror = null;
      this._src = "";
    }
    set src(url) {
      this._src = url;
      if (gateNewLoads) {
        pendingLoads.set(url, () => this.onload?.());
      } else {
        queueMicrotask(() => this.onload?.());
      }
    }
    get src() {
      return this._src;
    }
  };
  globalThis.requestAnimationFrame = (cb) => {
    const id = nextRafId++;
    rafQueue.set(id, cb);
    return id;
  };
  globalThis.cancelAnimationFrame = (id) => {
    rafQueue.delete(id);
  };

  try {
    const ctx = {
      clearRect() {},
      drawImage(img) {
        drawCalls.push(img.src);
      },
      setTransform() {},
    };
    const canvas = {
      width: 0,
      height: 0,
      style: {},
      getContext() {
        return ctx;
      },
    };

    const renderer = new DuckStageRenderer(canvas, "./assets/wardrobe", { size: 240, fps: 20 });
    await renderer.setState({
      wardrobe: { coat: "yellow", neckwear: "none", facewear: "none", headwear: "none" },
      mode: "gif",
      isHappy: false,
    });

    // Gate async loads for the next outfit change
    gateNewLoads = true;
    const transition = renderer.setState({
      wardrobe: { coat: "black", neckwear: "scarf", facewear: "sunglasses", headwear: "crown" },
      mode: "gif",
      isHappy: false,
    });

    // Mid-preload rAF frame must still draw the previous cached coat_yellow layer (no blank flicker)
    drawCalls.length = 0;
    renderer.renderFrame(3);
    assert.deepEqual(drawCalls, ["./assets/wardrobe/gif_sheets/coat_yellow_sheet.png"]);
    assert.equal(renderer.wardrobe.coat, "yellow");

    // Resolve all pending loads and wait for atomic commit
    for (const resolve of pendingLoads.values()) {
      resolve();
    }
    await transition;

    assert.equal(renderer.wardrobe.coat, "black");
    drawCalls.length = 0;
    renderer.renderFrame(3);
    assert.deepEqual(drawCalls, [
      "./assets/wardrobe/gif_sheets/coat_black_sheet.png",
      "./assets/wardrobe/gif_sheets/neck_scarf_sheet.png",
      "./assets/wardrobe/gif_sheets/face_sunglasses_sheet.png",
      "./assets/wardrobe/gif_sheets/head_crown_sheet.png",
    ]);

    renderer.destroy();
  } finally {
    globalThis.Image = prevImage;
    globalThis.requestAnimationFrame = prevRaf;
    globalThis.cancelAnimationFrame = prevCancelRaf;
    globalThis.devicePixelRatio = prevDpr;
  }
});
