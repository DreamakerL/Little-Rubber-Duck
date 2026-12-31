import { DialogueEngine, LifeScheduler } from "./duck_brain.js";
import { QuackPlayer } from "./quack.js";
import { connectOverlay, syncOverlay, resetOverlay } from "./overlay.js";
import {
  PROTOCOLS,
  PROVIDER_PRESETS,
  DEFAULT_CHAT_SYSTEM_PROMPT,
  normalizeAIConfig,
  isAIConfigReady,
  sendChat,
  testConnection,
  AIError,
} from "./ai_client.js";
import {
  DEFAULT_WARDROBE,
  normalizeWardrobe,
  presetToWardrobe,
  matchingPreset,
  randomWardrobe,
  DuckStageRenderer,
} from "./wardrobe.js";

const STORAGE_KEY = "duck_mobile_state_v1";
const POMO_DURATION_MS = 25 * 60 * 1000;
const POMO_RING_CIRCUMFERENCE = 2 * Math.PI * 40;
const MAX_AI_HISTORY = 20;

const PRESET_ORDER = ["classic", "sunglasses", "crown", "scarf", "midnight"];
const PRESET_LABELS = {
  classic: "经典",
  sunglasses: "黑墨镜",
  crown: "小皇冠",
  scarf: "红围巾",
  midnight: "夜猫鸭",
};

const LAYER_CONFIG = [
  {
    key: "coat",
    metaKey: "coats",
    label: "毛色",
    shortLabels: { yellow: "明黄", white: "奶白", black: "夜黑" },
    swatches: { yellow: "#FFE047", white: "#FFF9EE", black: "#32343D" },
  },
  {
    key: "headwear",
    metaKey: "headwears",
    label: "头饰",
    shortLabels: {
      none: "无",
      crown: "小皇冠",
      beanie: "毛线帽",
      sprout: "小草芽",
      halo: "小光环",
    },
  },
  {
    key: "facewear",
    metaKey: "facewears",
    label: "脸部",
    shortLabels: {
      none: "无",
      sunglasses: "黑墨镜",
      glasses: "圆眼镜",
      pixel_shades: "像素镜",
      blush: "腮红",
    },
  },
  {
    key: "neckwear",
    metaKey: "neckwears",
    label: "服饰",
    shortLabels: {
      none: "无",
      scarf: "红围巾",
      bowtie: "蝴蝶结",
      tie: "小领带",
      bell: "小铃铛",
    },
  },
];

const FALLBACK_CORPUS = {
  intervals: {
    20: "演示模式（每 20 秒）",
    900: "每 15 分钟",
    1800: "每 30 分钟",
    3600: "每 60 分钟",
  },
  pet_responses: ["咕嘎~ 摸摸头，今天也辛苦你啦！"],
  stuck_keywords: ["报错", "bug", "卡住"],
  empathy_prefixes: ["先深呼吸一下，咱们慢慢拆。"],
  debug_steps: [
    "【第 1 步 · 明确目标】你原本希望程序做出什么效果？",
    "【第 2 步 · 描述现状】那现在实际发生了什么？",
    "【第 3 步 · 缩小范围】你最怀疑问题出在哪一步？",
    "【第 4 步 · 检验假设】有没有哪一步还没亲眼打印验证？",
    "【第 5 步 · 最小验证】试着单独测试可疑的那一小段吧。",
  ],
  debug_loop: ["试着把这一步的中间值打印出来看看？"],
  aha_celebrations: ["太棒啦！顿悟的瞬间最治愈了！"],
  chat_intents: [],
  fallback_replies: ["我在听呢，慢慢说就好~"],
  rest_care: ["已经专注满 45 分钟啦，起来喝口水、远眺 20 秒吧~"],
  period_topics: {
    morning: ["早安呀~ 今天打算先攻克哪件小事？"],
    noon: ["中午啦，记得按时吃点热乎饭！"],
    afternoon: ["下午好~ 累了就摸摸我歇一分钟吧。"],
    evening: ["忙了一天辛苦啦，晚上想怎么放松？"],
    late_night: ["夜深啦，别太熬夜，早点休息哦。"],
  },
  wardrobe: {
    coats: { yellow: "经典明黄", white: "软萌奶白", black: "星空夜黑" },
    headwears: {
      none: "无头饰",
      crown: "金色小皇冠",
      beanie: "暖冬毛线帽",
      sprout: "呆萌小草芽",
      halo: "天使小光环",
    },
    facewears: {
      none: "无脸饰",
      sunglasses: "酷炫黑墨镜",
      glasses: "学霸圆框眼镜",
      pixel_shades: "像素墨镜",
      blush: "元气腮红",
    },
    neckwears: {
      none: "无服饰",
      scarf: "温暖红围巾",
      bowtie: "绅士蝴蝶结",
      tie: "早八小领带",
      bell: "金色小铃铛",
    },
    presets: {
      classic: { coat: "yellow", headwear: "none", facewear: "none", neckwear: "none" },
      sunglasses: { coat: "yellow", headwear: "none", facewear: "sunglasses", neckwear: "none" },
      crown: { coat: "yellow", headwear: "crown", facewear: "none", neckwear: "none" },
      scarf: { coat: "yellow", headwear: "none", facewear: "none", neckwear: "scarf" },
      midnight: { coat: "black", headwear: "none", facewear: "sunglasses", neckwear: "scarf" },
    },
  },
};

function defaultState() {
  return {
    wardrobe: { ...DEFAULT_WARDROBE },
    mode: "png",
    tap_action: "pet",
    interval_sec: 1800,
    sound_enabled: true,
    dnd: false,
    ai: normalizeAIConfig(null),
    pomo_end_at: null,
  };
}

function loadState(wardrobeMeta) {
  const base = defaultState();
  try {
    const raw = globalThis.localStorage?.getItem(STORAGE_KEY);
    if (!raw) {
      return base;
    }
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return base;
    }
    const validIntervals = [20, 900, 1800, 3600];
    const intervalNum = Number(parsed.interval_sec);
    const pomoEnd =
      typeof parsed.pomo_end_at === "number" && Number.isFinite(parsed.pomo_end_at)
        ? parsed.pomo_end_at
        : null;
    return {
      wardrobe: normalizeWardrobe(parsed.wardrobe, wardrobeMeta),
      mode: parsed.mode === "gif" ? "gif" : "png",
      tap_action: parsed.tap_action === "quack" ? "quack" : "pet",
      interval_sec: validIntervals.includes(intervalNum) ? intervalNum : base.interval_sec,
      sound_enabled: typeof parsed.sound_enabled === "boolean" ? parsed.sound_enabled : true,
      dnd: typeof parsed.dnd === "boolean" ? parsed.dnd : false,
      ai: normalizeAIConfig(parsed.ai),
      pomo_end_at: pomoEnd && pomoEnd > Date.now() ? pomoEnd : null,
    };
  } catch {
    return base;
  }
}

function saveState(state) {
  syncOverlay(state);
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Ignore storage errors (private mode / quota exceeded)
  }
}

function clearSavedState() {
  try {
    globalThis.localStorage?.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors
  }
}

function formatClock(ms) {
  const clamped = Math.max(0, Math.ceil(ms / 1000));
  const min = Math.floor(clamped / 60);
  const sec = clamped % 60;
  return `${String(min).padStart(2, "0")}:${String(sec).padStart(2, "0")}`;
}

function truncateText(str, maxLen = 16) {
  const clean = String(str ?? "").trim();
  if (clean.length <= maxLen) {
    return clean;
  }
  return `${clean.slice(0, maxLen - 1)}…`;
}

function shortErrorMessage(err) {
  if (err instanceof AIError) {
    if (err.kind === "auth") return "API Key 鉴权失败";
    if (err.kind === "not_found") return "接口或模型不存在";
    if (err.kind === "rate_limit") return "请求过频或额度不足";
    if (err.kind === "timeout") return "请求超时";
    if (err.kind === "invalid_response") return "返回格式异常";
    if (err.kind === "config") return "配置不完整";
    return "网络或跨域受限";
  }
  return "连接失败";
}

async function fetchCorpus() {
  try {
    const response = await fetch("./data/corpus.json");
    if (!response.ok) {
      return FALLBACK_CORPUS;
    }
    return await response.json();
  } catch {
    return FALLBACK_CORPUS;
  }
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) {
    return;
  }
  if (globalThis.Capacitor?.isNativePlatform?.()) {
    return;
  }
  if (location.protocol !== "https:" && location.protocol !== "http:") {
    return;
  }
  navigator.serviceWorker.register("./sw.js", { scope: "./" }).catch(() => {});
}

async function initApp() {
  const corpus = await fetchCorpus();
  const wardrobeMeta = corpus.wardrobe ?? FALLBACK_CORPUS.wardrobe;
  let state = loadState(wardrobeMeta);
  connectOverlay(() => state);

  const engine = new DialogueEngine(corpus);
  const scheduler = new LifeScheduler(corpus, 45);

  // Runtime UI state
  let chatSubmode = "chat";
  let expression = "normal";
  let expressionTimer = null;
  let bubbleClickable = false;
  let bubbleTopicText = "";
  let reminderTimer = null;
  let pomoTimer = null;
  let toastTimer = null;
  let deferredInstallPrompt = null;
  let audioCtx = null;
  const quackPlayer = new QuackPlayer("./assets/quack.wav");

  const threads = {
    chat: {
      uiMessages: [],
      aiHistory: [],
      inFlight: false,
      seq: 0,
      greeted: false,
    },
    debug: {
      uiMessages: [],
      aiHistory: [],
      inFlight: false,
      seq: 0,
      greeted: false,
    },
  };

  // DOM References
  const $ = (id) => document.getElementById(id);
  const duckCanvas = $("duck-canvas");
  const duckBubble = $("duck-bubble");
  const duckBubbleText = $("duck-bubble-text");
  const btnDismissBubble = $("btn-dismiss-bubble");
  const heartsLayer = $("hearts-layer");
  const confettiLayer = $("confetti-layer");
  const toastEl = $("toast");

  const modeBadge = $("mode-badge");
  const chatModeBadge = $("chat-mode-badge");
  const chatModeHint = $("chat-mode-hint");
  const btnToggleMode = $("btn-toggle-mode");
  const toggleModeLabel = $("toggle-mode-label");
  const btnToggleSound = $("btn-toggle-sound");

  const btnPet = $("btn-pet");
  const btnQuickChat = $("btn-quick-chat");
  const btnRandomOutfit = $("btn-random-outfit");

  const outfitLabel = $("outfit-label");
  const presetPills = $("preset-pills");
  const btnToggleWardrobe = $("btn-toggle-wardrobe");
  const wardrobeDrawer = $("wardrobe-drawer");
  const wardrobeLayers = $("wardrobe-layers");

  const pomoRingProgress = $("pomo-ring-progress");
  const pomoTime = $("pomo-time");
  const pomoStatus = $("pomo-status");
  const btnPomoToggle = $("btn-pomo-toggle");

  const segChat = $("seg-chat");
  const segDebug = $("seg-debug");
  const btnClearChat = $("btn-clear-chat");
  const debugActions = $("debug-actions");
  const btnAha = $("btn-aha");
  const btnResetDebug = $("btn-reset-debug");
  const chatMessages = $("chat-messages");
  const chatForm = $("chat-form");
  const chatInput = $("chat-input");
  const btnSend = $("btn-send");

  const aiSettingsCard = $("ai-settings-card");
  const aiEnabled = $("ai-enabled");
  const aiPreset = $("ai-preset");
  const aiProtocol = $("ai-protocol");
  const aiBaseUrl = $("ai-base-url");
  const aiApiKey = $("ai-api-key");
  const btnToggleKey = $("btn-toggle-key");
  const aiModel = $("ai-model");
  const aiSystemPrompt = $("ai-system-prompt");
  const btnResetPrompt = $("btn-reset-prompt");
  const btnTestAi = $("btn-test-ai");
  const btnSaveAi = $("btn-save-ai");
  const aiStatus = $("ai-status");

  const settingInterval = $("setting-interval");
  const settingSound = $("setting-sound");
  const settingDnd = $("setting-dnd");
  const btnResetAll = $("btn-reset-all");
  const duckModeRadios = [...document.querySelectorAll('input[name="duck-mode"]')];
  const tapActionRadios = [...document.querySelectorAll('input[name="tap-action"]')];

  const installGuideCard = $("install-guide-card");
  const btnInstallPwa = $("btn-install-pwa");

  const tabPanels = {
    home: $("tab-home"),
    chat: $("tab-chat"),
    settings: $("tab-settings"),
  };
  const tabBtns = [...document.querySelectorAll(".tab-btn")];

  // Frame-locked canvas renderer (always pass full { wardrobe, mode, expression })
  const renderer = new DuckStageRenderer(duckCanvas, "./assets/wardrobe", { size: 220, fps: 20 });

  function syncDuck() {
    return renderer.setState({
      wardrobe: state.wardrobe,
      mode: state.mode,
      expression,
    });
  }

  // Toast helper
  function showToast(text, durationMs = 2000) {
    toastEl.textContent = text;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, durationMs);
  }

  function getAudioContext() {
    const AudioCtor = globalThis.AudioContext || globalThis.webkitAudioContext;
    if (!audioCtx && AudioCtor) audioCtx = new AudioCtor();
    return audioCtx;
  }

  // Sound helper (assets chime with soft Web Audio fallback)
  function playWebAudioChime(done = false) {
    try {
      if (!getAudioContext()) return;
      if (audioCtx.state === "suspended") {
        audioCtx.resume?.().catch(() => {});
      }
      const now = audioCtx.currentTime;
      const notes = done ? [523.25, 659.25, 783.99] : [587.33, 783.99];
      notes.forEach((freq, i) => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + i * 0.11);
        gain.gain.setValueAtTime(0.001, now + i * 0.11);
        gain.gain.exponentialRampToValueAtTime(0.08, now + i * 0.11 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.11 + 0.35);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(now + i * 0.11);
        osc.stop(now + i * 0.11 + 0.38);
      });
    } catch {
      // Audio unsupported or blocked
    }
  }

  const SOUND_FILES = {
    chime: "./assets/chime.wav",
    done: "./assets/chime_done.wav",
    pomo_start: "./assets/pomodoro_start.wav",
  };

  function playSound(kind = "chime") {
    if (!state.sound_enabled) {
      return;
    }
    try {
      const src = SOUND_FILES[kind] ?? SOUND_FILES.chime;
      const audio = new Audio(src);
      audio.volume = 0.65;
      const promise = audio.play();
      if (promise && typeof promise.catch === "function") {
        promise.catch(() => playWebAudioChime(kind === "done"));
      }
    } catch {
      playWebAudioChime(kind === "done");
    }
  }

  function playChime(done = false) {
    playSound(done ? "done" : "chime");
  }

  // Hearts & Confetti effects
  function spawnHearts(count = 5) {
    for (let i = 0; i < count; i += 1) {
      const el = document.createElement("span");
      el.className = "floating-heart";
      el.textContent = i % 2 === 0 ? "♥" : "❤";
      const dx = (Math.random() - 0.5) * 86;
      const drift = dx + (Math.random() - 0.5) * 38;
      el.style.setProperty("--dx", `${dx.toFixed(1)}px`);
      el.style.setProperty("--dx-end", `${drift.toFixed(1)}px`);
      el.style.animationDelay = `${i * 75}ms`;
      el.style.fontSize = `${16 + Math.floor(Math.random() * 10)}px`;
      heartsLayer.appendChild(el);
      setTimeout(() => el.remove(), 1450 + i * 80);
    }
  }

  function spawnConfetti(count = 36) {
    const colors = ["#FFE047", "#499C8C", "#FF5C8A", "#7B68A6", "#FF9F68", "#6EB5FF"];
    for (let i = 0; i < count; i += 1) {
      const piece = document.createElement("span");
      piece.className = "confetti-piece";
      piece.style.left = `${Math.random() * 98}%`;
      piece.style.backgroundColor = colors[i % colors.length];
      piece.style.setProperty("--drift", `${((Math.random() - 0.5) * 140).toFixed(0)}px`);
      piece.style.setProperty("--rot", `${(Math.random() > 0.5 ? 1 : -1) * (360 + Math.floor(Math.random() * 420))}deg`);
      piece.style.setProperty("--dur", `${(1.6 + Math.random() * 1.1).toFixed(2)}s`);
      piece.style.animationDelay = `${Math.floor(Math.random() * 240)}ms`;
      confettiLayer.appendChild(piece);
      setTimeout(() => piece.remove(), 3100);
    }
  }

  // Expression reactions (happy / quack)
  function showExpression(nextExpr, durationMs) {
    expression = nextExpr;
    syncDuck();
    clearTimeout(expressionTimer);
    expressionTimer = setTimeout(() => {
      if (expression === nextExpr) {
        expression = "normal";
        syncDuck();
      }
    }, durationMs);
  }

  function showHappy(durationMs = 2000) {
    showExpression("happy", durationMs);
  }

  // Speech bubble helper
  function setBubble(text, { clickable = false } = {}) {
    if (!text) {
      duckBubble.hidden = true;
      bubbleClickable = false;
      bubbleTopicText = "";
      return;
    }
    bubbleClickable = clickable;
    bubbleTopicText = clickable ? text : "";
    duckBubbleText.textContent = text;
    duckBubble.dataset.clickable = clickable ? "true" : "false";
    duckBubble.hidden = false;
    // Restart gentle pop-in animation
    duckBubble.style.animation = "none";
    void duckBubble.offsetWidth;
    duckBubble.style.animation = "";
  }

  // AI Mode Badges
  function updateModeBadges() {
    const ready = isAIConfigReady(state.ai);
    const shortModel = truncateText(state.ai.model || "AI", 14);
    const homeText = ready ? `AI · ${shortModel}` : "离线语料 · 配AI";
    const chatText = ready ? `AI · ${shortModel}` : "离线语料";

    modeBadge.classList.toggle("is-ai", ready);
    modeBadge.querySelector(".mode-badge-text").textContent = homeText;
    chatModeBadge.classList.toggle("is-ai", ready);
    chatModeBadge.querySelector(".mode-badge-text").textContent = chatText;

    if (ready) {
      chatModeHint.textContent = `已连接 ${shortModel}（异常时自动离线兜底）`;
    } else if (state.ai.enabled) {
      chatModeHint.textContent = "未填 API Key，当前使用离线语料";
    } else {
      chatModeHint.textContent = "内置 321 条离线语料陪伴中";
    }
  }

  // Top Controls (PNG/GIF & Sound)
  function updateTopControls() {
    const isGif = state.mode === "gif";
    btnToggleMode.classList.toggle("is-gif", isGif);
    toggleModeLabel.textContent = isGif ? "摇摆 GIF" : "静态 PNG";
    btnToggleSound.textContent = state.sound_enabled ? "🔔" : "🔕";
    btnToggleSound.classList.toggle("is-muted", !state.sound_enabled);
    btnToggleSound.setAttribute("aria-pressed", state.sound_enabled ? "true" : "false");

    for (const radio of duckModeRadios) {
      radio.checked = radio.value === state.mode;
    }
    for (const radio of tapActionRadios) {
      radio.checked = radio.value === state.tap_action;
    }
    btnPet.textContent = state.tap_action === "quack" ? "叫一声 📢" : "摸摸头 ❤️";
    duckCanvas.setAttribute("aria-label", state.tap_action === "quack" ? "叫一声（嘎）" : "摸摸小黄鸭");
    if (state.sound_enabled && state.tap_action === "quack") {
      try {
        quackPlayer.prepare(getAudioContext());
      } catch {
        // Use independent HTML audio elements when Web Audio is unavailable.
      }
    } else {
      quackPlayer.stopAll();
    }
    settingSound.checked = state.sound_enabled;
    settingDnd.checked = state.dnd;
    settingInterval.value = String(state.interval_sec);
  }

  // Wardrobe UI Rendering
  function buildWardrobeUI() {
    presetPills.innerHTML = "";
    for (const key of PRESET_ORDER) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-pill";
      btn.dataset.preset = key;
      btn.textContent = PRESET_LABELS[key] ?? key;
      btn.title = corpus.skins?.[key] ?? PRESET_LABELS[key] ?? key;
      btn.addEventListener("click", () => {
        state.wardrobe = presetToWardrobe(key, wardrobeMeta);
        saveState(state);
        syncDuck();
        updateWardrobeHighlights();
      });
      presetPills.appendChild(btn);
    }

    wardrobeLayers.innerHTML = "";
    for (const layer of LAYER_CONFIG) {
      const row = document.createElement("div");
      row.className = "layer-row";

      const label = document.createElement("span");
      label.className = "layer-label";
      label.textContent = layer.label;

      const chips = document.createElement("div");
      chips.className = "layer-chips";
      chips.setAttribute("role", "group");
      chips.setAttribute("aria-label", layer.label);

      const options = wardrobeMeta[layer.metaKey] ?? {};
      for (const [optKey, fullLabel] of Object.entries(options)) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "layer-chip";
        chip.dataset.layer = layer.key;
        chip.dataset.value = optKey;
        chip.title = fullLabel;
        chip.setAttribute("aria-label", fullLabel);

        if (layer.swatches?.[optKey]) {
          const swatch = document.createElement("span");
          swatch.className = "coat-dot";
          swatch.style.backgroundColor = layer.swatches[optKey];
          chip.appendChild(swatch);
        }

        const txt = document.createElement("span");
        txt.textContent = layer.shortLabels?.[optKey] ?? fullLabel;
        chip.appendChild(txt);

        chip.addEventListener("click", () => {
          state.wardrobe = normalizeWardrobe(
            { ...state.wardrobe, [layer.key]: optKey },
            wardrobeMeta,
          );
          saveState(state);
          syncDuck();
          updateWardrobeHighlights();
        });
        chips.appendChild(chip);
      }

      row.appendChild(label);
      row.appendChild(chips);
      wardrobeLayers.appendChild(row);
    }

    updateWardrobeHighlights();
  }

  function updateWardrobeHighlights() {
    const matched = matchingPreset(state.wardrobe, wardrobeMeta);
    outfitLabel.textContent = matched ? PRESET_LABELS[matched] ?? "经典" : "自定义混搭";

    for (const btn of presetPills.querySelectorAll(".preset-pill")) {
      const active = btn.dataset.preset === matched;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }

    for (const chip of wardrobeLayers.querySelectorAll(".layer-chip")) {
      const active = state.wardrobe[chip.dataset.layer] === chip.dataset.value;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-pressed", active ? "true" : "false");
    }
  }

  // Pet / Quack interactions
  function bounceDuck() {
    duckCanvas.classList.add("is-bouncing");
    setTimeout(() => duckCanvas.classList.remove("is-bouncing"), 180);
  }

  function handlePetDuck() {
    bounceDuck();
    showHappy(2000);
    spawnHearts(5);
    globalThis.navigator?.vibrate?.(18);
    setBubble(engine.petResponse(), { clickable: false });
  }

  function handleQuackDuck() {
    bounceDuck();
    if (state.sound_enabled) quackPlayer.play();
    showExpression("quack", 150);
    globalThis.navigator?.vibrate?.(14);
  }

  function handleTapDuck() {
    if (state.tap_action === "quack") {
      handleQuackDuck();
    } else {
      handlePetDuck();
    }
  }

  // Tab Navigation
  function switchTab(target, { scrollToAi = false } = {}) {
    for (const [key, panel] of Object.entries(tabPanels)) {
      const isActive = key === target;
      panel.hidden = !isActive;
      panel.classList.toggle("is-active", isActive);
    }
    for (const btn of tabBtns) {
      const isActive = btn.dataset.target === target;
      btn.classList.toggle("is-active", isActive);
      if (isActive) {
        btn.setAttribute("aria-current", "page");
      } else {
        btn.removeAttribute("aria-current");
      }
    }

    if (target === "chat") {
      ensureGreeting(chatSubmode);
      renderChat();
    } else if (target === "settings" && scrollToAi) {
      setTimeout(() => {
        aiSettingsCard.scrollIntoView({ behavior: "smooth", block: "start" });
        aiSettingsCard.classList.add("is-highlighted");
        setTimeout(() => aiSettingsCard.classList.remove("is-highlighted"), 1300);
      }, 60);
    } else {
      window.scrollTo({ top: 0, behavior: "auto" });
    }
  }

  // Chat & 5-Step Debug Workbench
  function ensureGreeting(mode) {
    const thread = threads[mode];
    if (thread.greeted || thread.uiMessages.length > 0) {
      return;
    }
    thread.greeted = true;
    if (mode === "chat") {
      thread.uiMessages.push({
        kind: "duck",
        text: "咕嘎~ 想聊点校园日常、今天的心情，还是随手吐个槽？我随时都在听！",
      });
    } else {
      thread.uiMessages.push({
        kind: "duck",
        text: engine.startDebug(),
      });
    }
  }

  function updateComposerState() {
    const thread = threads[chatSubmode];
    const busy = thread.inFlight;
    btnSend.disabled = busy;
    btnSend.textContent = busy ? "思考中…" : "发送";
    chatInput.placeholder =
      chatSubmode === "debug"
        ? "说说你想实现的预期效果或遇到的报错…"
        : "随便说说今天发生的事…";
  }

  function renderChat() {
    const thread = threads[chatSubmode];
    segChat.classList.toggle("is-active", chatSubmode === "chat");
    segChat.setAttribute("aria-selected", chatSubmode === "chat" ? "true" : "false");
    segDebug.classList.toggle("is-active", chatSubmode === "debug");
    segDebug.setAttribute("aria-selected", chatSubmode === "debug" ? "true" : "false");
    debugActions.hidden = chatSubmode !== "debug";

    chatMessages.innerHTML = "";
    for (const msg of thread.uiMessages) {
      const row = document.createElement("div");
      row.className = `msg-row is-${msg.kind}`;
      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";
      bubble.textContent = msg.text;
      row.appendChild(bubble);
      chatMessages.appendChild(row);
    }

    if (thread.inFlight) {
      const row = document.createElement("div");
      row.className = "msg-row is-duck is-thinking";
      const bubble = document.createElement("div");
      bubble.className = "msg-bubble";
      bubble.textContent = "小黄鸭正在思考";
      const dots = document.createElement("span");
      dots.className = "thinking-dots";
      dots.setAttribute("aria-hidden", "true");
      dots.innerHTML = "<span></span><span></span><span></span>";
      bubble.appendChild(dots);
      row.appendChild(bubble);
      chatMessages.appendChild(row);
    }

    updateComposerState();
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function switchChatSubmode(nextMode) {
    if (chatSubmode === nextMode) {
      return;
    }
    chatSubmode = nextMode;
    ensureGreeting(nextMode);
    renderChat();
  }

  function resetThread(mode, { openingMessage = null } = {}) {
    const thread = threads[mode];
    thread.seq += 1; // Stale request guard: discard any in-flight late AI reply
    thread.inFlight = false;
    thread.uiMessages = [];
    thread.aiHistory = [];
    thread.greeted = Boolean(openingMessage);
    if (openingMessage) {
      thread.uiMessages.push({ kind: "duck", text: openingMessage });
    }
    if (chatSubmode === mode) {
      renderChat();
    }
  }

  async function handleSendMessage(rawText) {
    const targetMode = chatSubmode;
    const thread = threads[targetMode];
    if (thread.inFlight) {
      return;
    }
    const text = String(rawText ?? "").trim();
    if (!text) {
      return;
    }

    chatInput.value = "";
    thread.greeted = true;
    thread.uiMessages.push({ kind: "user", text });

    // Offline path when AI disabled or API key blank (except Ollama)
    if (!isAIConfigReady(state.ai)) {
      const reply =
        targetMode === "debug" ? engine.replyDebug(text) : engine.replyChat(text);
      thread.uiMessages.push({ kind: "duck", text: reply });
      renderChat();
      return;
    }

    // Online AI path with per-mode sequence guard
    const reqSeq = ++thread.seq;
    const historySnapshot = thread.aiHistory.slice(-MAX_AI_HISTORY);
    const cfgSnapshot = { ...state.ai };
    thread.inFlight = true;
    renderChat();

    try {
      const reply = await sendChat(cfgSnapshot, historySnapshot, text, targetMode);
      if (reqSeq !== thread.seq) {
        return; // Silently discard stale reply after clear / reset / aha
      }
      thread.inFlight = false;
      thread.aiHistory.push({ role: "user", content: text });
      thread.aiHistory.push({ role: "assistant", content: reply });
      if (thread.aiHistory.length > MAX_AI_HISTORY) {
        thread.aiHistory = thread.aiHistory.slice(-MAX_AI_HISTORY);
      }
      thread.uiMessages.push({ kind: "duck", text: reply });
    } catch (err) {
      if (reqSeq !== thread.seq) {
        return; // Silently discard stale error after clear / reset / aha
      }
      thread.inFlight = false;
      const hint = shortErrorMessage(err);
      thread.uiMessages.push({
        kind: "system",
        text: `AI 暂时不可用（${hint}），已切换离线语料回复~`,
      });
      const fallback =
        targetMode === "debug" ? engine.replyDebug(text) : engine.replyChat(text);
      thread.uiMessages.push({ kind: "duck", text: fallback });
    }

    if (chatSubmode === targetMode) {
      renderChat();
    }
  }

  // Pomodoro Timer (Date.now() end timestamp math for mobile background accuracy)
  function renderPomodoro() {
    const endAt = state.pomo_end_at;
    if (!endAt) {
      pomoTime.textContent = "25:00";
      pomoRingProgress.style.strokeDashoffset = "0";
      pomoStatus.textContent = "45 分钟护眼休息提醒已开启";
      btnPomoToggle.textContent = "开启 25 分钟番茄钟";
      btnPomoToggle.classList.remove("is-running");
      return;
    }

    const remaining = endAt - Date.now();
    if (remaining <= 0) {
      state.pomo_end_at = null;
      saveState(state);
      stopPomoTimer();
      renderPomodoro();
      playChime(true);
      showHappy(2500);
      spawnHearts(6);
      spawnConfetti(30);
      globalThis.navigator?.vibrate?.([30, 60, 30]);
      setBubble("🎉 25 分钟专注完成啦！起来喝口水、远眺 20 秒放松一下吧~", {
        clickable: false,
      });
      return;
    }

    const ratio = Math.min(1, Math.max(0, remaining / POMO_DURATION_MS));
    pomoTime.textContent = formatClock(remaining);
    pomoRingProgress.style.strokeDashoffset = String(
      (POMO_RING_CIRCUMFERENCE * (1 - ratio)).toFixed(2),
    );
    pomoStatus.textContent = "专注中，完成后小黄鸭会轻轻提醒你";
    btnPomoToggle.textContent = "取消番茄钟";
    btnPomoToggle.classList.add("is-running");
  }

  function startPomoTimer() {
    clearInterval(pomoTimer);
    pomoTimer = setInterval(renderPomodoro, 500);
    renderPomodoro();
  }

  function stopPomoTimer() {
    clearInterval(pomoTimer);
    pomoTimer = null;
  }

  function togglePomodoro() {
    if (state.pomo_end_at) {
      state.pomo_end_at = null;
      saveState(state);
      stopPomoTimer();
      renderPomodoro();
      showToast("已取消番茄钟");
      return;
    }
    state.pomo_end_at = Date.now() + POMO_DURATION_MS;
    saveState(state);
    startPomoTimer();
    playSound("pomo_start");
    setBubble("番茄钟开始啦！这 25 分钟我陪你安心专注~", { clickable: false });
  }

  // Periodic Life & Rest Reminder Scheduler
  function scheduleReminder() {
    clearInterval(reminderTimer);
    reminderTimer = setInterval(() => {
      const topic = scheduler.pickTopic({
        now: new Date(),
        dnd: state.dnd,
        force: false,
      });
      if (topic) {
        setBubble(topic, { clickable: true });
      }
    }, state.interval_sec * 1000);
  }

  // Settings & AI Form Binding
  function populateSettingsSelects() {
    aiPreset.innerHTML = "";
    for (const [key, preset] of Object.entries(PROVIDER_PRESETS)) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = preset.name;
      aiPreset.appendChild(opt);
    }

    aiProtocol.innerHTML = "";
    for (const [key, label] of Object.entries(PROTOCOLS)) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = label;
      aiProtocol.appendChild(opt);
    }

    settingInterval.innerHTML = "";
    const intervals = corpus.intervals ?? FALLBACK_CORPUS.intervals;
    for (const [sec, label] of Object.entries(intervals)) {
      const opt = document.createElement("option");
      opt.value = sec;
      opt.textContent = label;
      settingInterval.appendChild(opt);
    }
  }

  function syncAIFormFromState() {
    aiEnabled.checked = state.ai.enabled;
    aiPreset.value = state.ai.provider_preset;
    aiProtocol.value = state.ai.protocol;
    aiBaseUrl.value = state.ai.base_url;
    aiApiKey.value = state.ai.api_key;
    aiModel.value = state.ai.model;
    aiSystemPrompt.value = state.ai.system_prompt;
  }

  function readAIFormConfig() {
    return normalizeAIConfig({
      ...state.ai,
      enabled: aiEnabled.checked,
      provider_preset: aiPreset.value,
      protocol: aiProtocol.value,
      base_url: aiBaseUrl.value,
      api_key: aiApiKey.value,
      model: aiModel.value,
      system_prompt: aiSystemPrompt.value,
    });
  }

  function setAIStatus(text, kind = "info") {
    if (!text) {
      aiStatus.hidden = true;
      aiStatus.textContent = "";
      aiStatus.className = "ai-status";
      return;
    }
    aiStatus.hidden = false;
    aiStatus.textContent = text;
    aiStatus.className = `ai-status${kind === "success" ? " is-success" : kind === "error" ? " is-error" : ""}`;
  }

  function setupInstallGuide() {
    const isStandalone =
      globalThis.matchMedia?.("(display-mode: standalone)").matches === true ||
      globalThis.navigator?.standalone === true;
    const isNative = Boolean(globalThis.Capacitor?.isNativePlatform?.());
    if (isStandalone || isNative) {
      installGuideCard.hidden = true;
      return;
    }
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferredInstallPrompt = event;
      btnInstallPwa.hidden = false;
    });
    window.addEventListener("appinstalled", () => {
      deferredInstallPrompt = null;
      btnInstallPwa.hidden = true;
      installGuideCard.hidden = true;
      showToast("已添加到主屏幕！");
    });
    btnInstallPwa.addEventListener("click", async () => {
      if (!deferredInstallPrompt) {
        return;
      }
      deferredInstallPrompt.prompt();
      await deferredInstallPrompt.userChoice.catch(() => null);
      deferredInstallPrompt = null;
      btnInstallPwa.hidden = true;
    });
  }

  // Event Listeners
  for (const btn of tabBtns) {
    btn.addEventListener("click", () => switchTab(btn.dataset.target));
  }

  modeBadge.addEventListener("click", () => switchTab("settings", { scrollToAi: true }));
  chatModeBadge.addEventListener("click", () => switchTab("settings", { scrollToAi: true }));

  btnToggleMode.addEventListener("click", () => {
    state.mode = state.mode === "gif" ? "png" : "gif";
    saveState(state);
    updateTopControls();
    syncDuck();
  });

  btnToggleSound.addEventListener("click", () => {
    state.sound_enabled = !state.sound_enabled;
    saveState(state);
    updateTopControls();
    if (state.sound_enabled) {
      playChime(false);
    }
    showToast(state.sound_enabled ? "已开启提示音效" : "已静音");
  });

  duckCanvas.addEventListener("click", handleTapDuck);
  duckCanvas.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      handleTapDuck();
    }
  });
  btnPet.addEventListener("click", handleTapDuck);

  btnQuickChat.addEventListener("click", () => {
    chatSubmode = "chat";
    switchTab("chat");
  });

  btnRandomOutfit.addEventListener("click", () => {
    let next = randomWardrobe(wardrobeMeta);
    for (let i = 0; i < 3; i += 1) {
      if (
        next.coat !== state.wardrobe.coat ||
        next.headwear !== state.wardrobe.headwear ||
        next.facewear !== state.wardrobe.facewear ||
        next.neckwear !== state.wardrobe.neckwear
      ) {
        break;
      }
      next = randomWardrobe(wardrobeMeta);
    }
    state.wardrobe = normalizeWardrobe(next, wardrobeMeta);
    saveState(state);
    syncDuck();
    updateWardrobeHighlights();
    setBubble("嘿嘿，刚换的新穿搭好看吗？", { clickable: false });
  });

  btnDismissBubble.addEventListener("click", (event) => {
    event.stopPropagation();
    setBubble("", { clickable: false });
  });

  duckBubble.addEventListener("click", () => {
    if (!bubbleClickable || !bubbleTopicText) {
      return;
    }
    const topic = bubbleTopicText;
    bubbleClickable = false;
    bubbleTopicText = "";
    duckBubble.dataset.clickable = "false";
    chatSubmode = "chat";
    threads.chat.greeted = true;
    const last = threads.chat.uiMessages[threads.chat.uiMessages.length - 1];
    if (!last || last.text !== topic) {
      threads.chat.uiMessages.push({ kind: "duck", text: topic });
    }
    switchTab("chat");
  });

  btnToggleWardrobe.addEventListener("click", () => {
    const nextOpen = wardrobeDrawer.hidden;
    wardrobeDrawer.hidden = !nextOpen;
    btnToggleWardrobe.setAttribute("aria-expanded", nextOpen ? "true" : "false");
  });

  btnPomoToggle.addEventListener("click", togglePomodoro);

  segChat.addEventListener("click", () => switchChatSubmode("chat"));
  segDebug.addEventListener("click", () => switchChatSubmode("debug"));

  btnClearChat.addEventListener("click", () => {
    if (chatSubmode === "debug") {
      const step1 = engine.startDebug();
      resetThread("debug", { openingMessage: step1 });
    } else {
      resetThread("chat", {
        openingMessage: "记录已清空~ 重新聊聊今天的小事吧！",
      });
    }
    showToast("已清空当前对话");
  });

  btnAha.addEventListener("click", () => {
    const celebration = engine.celebrateAha();
    resetThread("debug", { openingMessage: celebration });
    playChime(true);
    showHappy(2200);
    spawnConfetti(38);
    showToast("顿悟时刻！嘎嘎为你鼓掌~");
  });

  btnResetDebug.addEventListener("click", () => {
    const step1 = engine.startDebug();
    resetThread("debug", { openingMessage: step1 });
  });

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    handleSendMessage(chatInput.value);
  });

  // Settings listeners
  aiPreset.addEventListener("change", () => {
    const presetKey = aiPreset.value;
    const preset = PROVIDER_PRESETS[presetKey];
    if (!preset) {
      return;
    }
    if (presetKey !== "custom") {
      aiProtocol.value = preset.protocol;
      aiBaseUrl.value = preset.base_url;
      aiModel.value = preset.model;
    }
    setAIStatus("");
  });

  btnToggleKey.addEventListener("click", () => {
    const showing = aiApiKey.type === "text";
    aiApiKey.type = showing ? "password" : "text";
    btnToggleKey.textContent = showing ? "显示" : "隐藏";
  });

  btnResetPrompt.addEventListener("click", () => {
    aiSystemPrompt.value = DEFAULT_CHAT_SYSTEM_PROMPT;
    showToast("已填入默认人设（记得点击保存）");
  });

  btnTestAi.addEventListener("click", async () => {
    const candidate = readAIFormConfig();
    btnTestAi.disabled = true;
    btnTestAi.textContent = "测试中…";
    setAIStatus("正在连接 AI 服务…", "info");
    try {
      const reply = await testConnection(candidate);
      setAIStatus(`连接成功：${truncateText(reply, 60)}`, "success");
    } catch (err) {
      const msg = err instanceof AIError ? err.message : "连接失败，请检查网络或配置。";
      setAIStatus(`测试未通过：${msg}`, "error");
    } finally {
      btnTestAi.disabled = false;
      btnTestAi.textContent = "测试连接";
    }
  });

  btnSaveAi.addEventListener("click", () => {
    state.ai = readAIFormConfig();
    saveState(state);
    updateModeBadges();
    const ready = isAIConfigReady(state.ai);
    if (ready) {
      setAIStatus(`配置已保存，已启用 AI 模型：${state.ai.model}`, "success");
    } else if (state.ai.enabled) {
      setAIStatus("配置已保存，但尚未填写 API Key（Ollama 除外），当前继续使用离线语料。", "info");
    } else {
      setAIStatus("配置已保存，当前处于离线语料模式。", "info");
    }
    showToast("AI 配置已保存");
  });

  for (const radio of duckModeRadios) {
    radio.addEventListener("change", () => {
      if (!radio.checked) {
        return;
      }
      state.mode = radio.value === "gif" ? "gif" : "png";
      saveState(state);
      updateTopControls();
      syncDuck();
    });
  }

  for (const radio of tapActionRadios) {
    radio.addEventListener("change", () => {
      if (!radio.checked) {
        return;
      }
      state.tap_action = radio.value === "quack" ? "quack" : "pet";
      saveState(state);
      updateTopControls();
      showToast(state.tap_action === "quack" ? "轻点反馈已切为：叫一声（嘎）" : "轻点反馈已切为：摸头（冒爱心）");
    });
  }

  settingInterval.addEventListener("change", () => {
    state.interval_sec = Number(settingInterval.value) || 1800;
    saveState(state);
    scheduleReminder();
    showToast("已更新提醒间隔");
  });

  settingSound.addEventListener("change", () => {
    state.sound_enabled = settingSound.checked;
    saveState(state);
    updateTopControls();
  });

  settingDnd.addEventListener("change", () => {
    state.dnd = settingDnd.checked;
    saveState(state);
    showToast(state.dnd ? "已开启勿扰模式" : "已关闭勿扰模式");
  });

  btnResetAll.addEventListener("click", () => {
    if (!window.confirm("确定重置全部本地数据（包括穿搭、提醒和 AI 配置）吗？")) {
      return;
    }
    clearSavedState();
    resetOverlay();
    state = defaultState();
    stopPomoTimer();
    engine.debugStep = 0;
    resetThread("chat");
    resetThread("debug");
    updateTopControls();
    updateWardrobeHighlights();
    syncAIFormFromState();
    setAIStatus("");
    updateModeBadges();
    renderPomodoro();
    scheduleReminder();
    syncDuck();
    showToast("已重置全部本地数据");
  });

  // Keep Pomodoro accurate on wake from background
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && state.pomo_end_at) {
      renderPomodoro();
    }
  });

  // Boot UI
  populateSettingsSelects();
  buildWardrobeUI();
  updateTopControls();
  syncAIFormFromState();
  updateModeBadges();
  setupInstallGuide();

  const initialTopic = scheduler.pickTopic({
    now: new Date(),
    dnd: state.dnd,
    force: true,
  });
  if (initialTopic) {
    setBubble(initialTopic, { clickable: true });
  }

  if (state.pomo_end_at) {
    startPomoTimer();
  } else {
    renderPomodoro();
  }

  scheduleReminder();
  await syncDuck();
  registerServiceWorker();
}

initApp();
