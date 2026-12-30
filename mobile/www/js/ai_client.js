/**
 * Multi-protocol AI client for mobile browser PWA and Capacitor Android APK.
 * Pure vanilla ES module matching code/ai_client.py protocol semantics.
 */

export const PROTOCOLS = Object.freeze({
  openai_chat: "OpenAI 兼容（Chat Completions）",
  openai_responses: "OpenAI 新版（Responses）",
  anthropic: "Anthropic Claude（Messages）",
  gemini: "Google Gemini（原生协议）",
});

export const PROVIDER_PRESETS = Object.freeze({
  deepseek: Object.freeze({
    name: "DeepSeek",
    protocol: "openai_chat",
    base_url: "https://api.deepseek.com/v1",
    model: "deepseek-chat",
  }),
  openai: Object.freeze({
    name: "OpenAI",
    protocol: "openai_chat",
    base_url: "https://api.openai.com/v1",
    model: "gpt-4o-mini",
  }),
  openai_responses: Object.freeze({
    name: "OpenAI（Responses 协议）",
    protocol: "openai_responses",
    base_url: "https://api.openai.com/v1",
    model: "gpt-4.1-mini",
  }),
  anthropic: Object.freeze({
    name: "Anthropic Claude",
    protocol: "anthropic",
    base_url: "https://api.anthropic.com",
    model: "claude-3-5-haiku-latest",
  }),
  gemini: Object.freeze({
    name: "Google Gemini",
    protocol: "gemini",
    base_url: "https://generativelanguage.googleapis.com",
    model: "gemini-2.5-flash",
  }),
  siliconflow: Object.freeze({
    name: "硅基流动 SiliconFlow",
    protocol: "openai_chat",
    base_url: "https://api.siliconflow.cn/v1",
    model: "Qwen/Qwen2.5-7B-Instruct",
  }),
  dashscope: Object.freeze({
    name: "通义千问 DashScope",
    protocol: "openai_chat",
    base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "qwen-plus",
  }),
  moonshot: Object.freeze({
    name: "Kimi / Moonshot",
    protocol: "openai_chat",
    base_url: "https://api.moonshot.cn/v1",
    model: "moonshot-v1-8k",
  }),
  zhipu: Object.freeze({
    name: "智谱 GLM",
    protocol: "openai_chat",
    base_url: "https://open.bigmodel.cn/api/paas/v4",
    model: "glm-4-flash",
  }),
  ollama: Object.freeze({
    name: "本地 Ollama（免 Key）",
    protocol: "openai_chat",
    base_url: "http://127.0.0.1:11434/v1",
    model: "qwen2.5:7b",
  }),
  custom: Object.freeze({
    name: "自定义接口",
    protocol: "openai_chat",
    base_url: "",
    model: "",
  }),
});

export const DEFAULT_CHAT_SYSTEM_PROMPT =
  "你是陪伴在电脑桌面一角的小黄鸭，温暖、松弛、有点小幽默，" +
  "熟悉大学校园与写代码/赶论文的日常。请用简洁自然的中文回复，通常 2 到 4 句话，" +
  "多给情绪价值与轻盈的小建议，别说教，也别长篇大论。";

export const DEFAULT_DEBUG_SYSTEM_PROMPT =
  "你是温暖耐心的「小黄鸭调试」伙伴。请用简短的中文先给予一句共情，" +
  "再遵循 5 步苏格拉底式引导（明确目标 → 描述现状 → 缩小范围 → 检验假设 → 最小验证），" +
  "每次只提出 1 个聚焦的小问题帮用户自己理清思路；除非用户明确要求，不要直接甩出大段代码。";

export const MAX_HISTORY_MESSAGES = 20;
const CONNECTION_TEST_PROMPT = "你好，请回复：连接成功";

export class AIError extends Error {
  constructor(kind, message) {
    super(message);
    this.name = "AIError";
    this.kind = kind;
    this.message = message;
  }
}

function sanitizeTemperature(value) {
  if (typeof value === "number" && Number.isFinite(value)) {
    return Math.max(0.0, Math.min(1.5, value));
  }
  return 0.7;
}

function sanitizeTimeout(value) {
  if (typeof value === "number" && Number.isInteger(value)) {
    return Math.max(5, Math.min(120, value));
  }
  return 30;
}

export function defaultAIConfig() {
  return {
    enabled: false,
    provider_preset: "deepseek",
    protocol: "openai_chat",
    base_url: "https://api.deepseek.com/v1",
    api_key: "",
    model: "deepseek-chat",
    system_prompt: "",
    temperature: 0.7,
    timeout_sec: 30,
  };
}

export function normalizeAIConfig(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return defaultAIConfig();
  }
  const enabled = typeof raw.enabled === "boolean" ? raw.enabled : false;
  const provider_preset =
    typeof raw.provider_preset === "string" && Object.hasOwn(PROVIDER_PRESETS, raw.provider_preset)
      ? raw.provider_preset
      : "deepseek";
  const protocol =
    typeof raw.protocol === "string" && Object.hasOwn(PROTOCOLS, raw.protocol)
      ? raw.protocol
      : "openai_chat";
  const base_url =
    typeof raw.base_url === "string" ? raw.base_url : "https://api.deepseek.com/v1";
  const api_key = typeof raw.api_key === "string" ? raw.api_key : "";
  const model = typeof raw.model === "string" ? raw.model : "deepseek-chat";
  const system_prompt = typeof raw.system_prompt === "string" ? raw.system_prompt : "";

  return {
    enabled,
    provider_preset,
    protocol,
    base_url,
    api_key,
    model,
    system_prompt,
    temperature: sanitizeTemperature(raw.temperature),
    timeout_sec: sanitizeTimeout(raw.timeout_sec),
  };
}

export function isAIConfigReady(cfg) {
  if (!cfg || typeof cfg !== "object") {
    return false;
  }
  if (!cfg.enabled) {
    return false;
  }
  if (typeof cfg.protocol !== "string" || !Object.hasOwn(PROTOCOLS, cfg.protocol)) {
    return false;
  }
  const baseUrl = typeof cfg.base_url === "string" ? cfg.base_url.trim() : "";
  const model = typeof cfg.model === "string" ? cfg.model.trim() : "";
  const apiKey = typeof cfg.api_key === "string" ? cfg.api_key.trim() : "";
  return Boolean(baseUrl && model && (apiKey || cfg.provider_preset === "ollama"));
}

export function effectiveSystemPrompt(cfg, mode = "chat") {
  if (mode === "debug") {
    return DEFAULT_DEBUG_SYSTEM_PROMPT;
  }
  const custom = typeof cfg?.system_prompt === "string" ? cfg.system_prompt.trim() : "";
  return custom || DEFAULT_CHAT_SYSTEM_PROMPT;
}

function validateEndpointConfig(cfg) {
  const protocol = cfg?.protocol;
  if (typeof protocol !== "string" || !Object.hasOwn(PROTOCOLS, protocol)) {
    throw new AIError("config", `不支持的协议类型：${protocol}`);
  }
  const baseUrl = typeof cfg?.base_url === "string" ? cfg.base_url.trim() : "";
  if (!baseUrl) {
    throw new AIError("config", "请先填写接口地址（Base URL）。");
  }
  let parsed;
  try {
    parsed = new URL(baseUrl);
  } catch {
    throw new AIError("config", "接口地址（Base URL）必须是有效的 http:// 或 https:// 地址。");
  }
  if ((parsed.protocol !== "http:" && parsed.protocol !== "https:") || !parsed.hostname) {
    throw new AIError("config", "接口地址（Base URL）必须是有效的 http:// 或 https:// 地址。");
  }
  const model = typeof cfg?.model === "string" ? cfg.model.trim() : "";
  if (!model) {
    throw new AIError("config", "请先填写模型名称（Model）。");
  }
  const apiKey = typeof cfg?.api_key === "string" ? cfg.api_key.trim() : "";
  if (cfg?.provider_preset !== "ollama" && !apiKey) {
    throw new AIError("config", "请先填写 API Key（本地 Ollama 预设可留空）。");
  }
}

function trimHistory(history) {
  if (!Array.isArray(history)) {
    return [];
  }
  const cleaned = [];
  for (const item of history) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const { role, content } = item;
    if ((role === "user" || role === "assistant") && typeof content === "string" && content.trim()) {
      cleaned.push({ role, content });
    }
  }
  return cleaned.slice(-MAX_HISTORY_MESSAGES);
}

function resolveEndpoint(protocol, baseUrl, model) {
  const rawUrl = baseUrl.trim().replace(/\/+$/, "");
  const parsed = new URL(rawUrl);
  const pathEmpty = parsed.pathname === "" || parsed.pathname === "/";

  if (protocol === "openai_chat") {
    if (rawUrl.endsWith("/chat/completions")) {
      return rawUrl;
    }
    if (pathEmpty) {
      return `${rawUrl}/v1/chat/completions`;
    }
    return `${rawUrl}/chat/completions`;
  }

  if (protocol === "openai_responses") {
    if (rawUrl.endsWith("/responses")) {
      return rawUrl;
    }
    if (pathEmpty) {
      return `${rawUrl}/v1/responses`;
    }
    return `${rawUrl}/responses`;
  }

  if (protocol === "anthropic") {
    if (rawUrl.endsWith("/messages")) {
      return rawUrl;
    }
    if (rawUrl.endsWith("/v1")) {
      return `${rawUrl}/messages`;
    }
    return `${rawUrl}/v1/messages`;
  }

  if (protocol === "gemini") {
    if (rawUrl.includes(":generateContent")) {
      return rawUrl;
    }
    if (rawUrl.endsWith("/v1beta") || rawUrl.endsWith("/v1")) {
      return `${rawUrl}/models/${model}:generateContent`;
    }
    return `${rawUrl}/v1beta/models/${model}:generateContent`;
  }

  throw new AIError("config", `不支持的协议类型：${protocol}`);
}

export function buildRequest(cfg, history, userText, mode = "chat") {
  validateEndpointConfig(cfg);
  const model = cfg.model.trim();
  const apiKey = typeof cfg.api_key === "string" ? cfg.api_key.trim() : "";
  const temperature =
    typeof cfg.temperature === "number" && Number.isFinite(cfg.temperature) ? cfg.temperature : 0.7;
  const sysPrompt = effectiveSystemPrompt(cfg, mode);
  const conversation = [...trimHistory(history), { role: "user", content: userText }];
  const url = resolveEndpoint(cfg.protocol, cfg.base_url, model);

  if (cfg.protocol === "openai_chat") {
    const headers = { "Content-Type": "application/json" };
    if (apiKey) {
      headers.Authorization = `Bearer ${apiKey}`;
    }
    const body = {
      model,
      messages: [{ role: "system", content: sysPrompt }, ...conversation],
      temperature,
    };
    return { url, headers, body };
  }

  if (cfg.protocol === "openai_responses") {
    const headers = { "Content-Type": "application/json" };
    if (apiKey) {
      headers.Authorization = `Bearer ${apiKey}`;
    }
    const body = {
      model,
      instructions: sysPrompt,
      input: conversation,
      temperature,
    };
    return { url, headers, body };
  }

  if (cfg.protocol === "anthropic") {
    const headers = {
      "x-api-key": apiKey,
      "anthropic-version": "2023-06-01",
      "anthropic-dangerous-direct-browser-access": "true",
      "Content-Type": "application/json",
    };
    const body = {
      model,
      max_tokens: 1024,
      system: sysPrompt,
      messages: conversation,
      temperature,
    };
    return { url, headers, body };
  }

  // Gemini: pass API key strictly in header, never in URL query string
  const headers = {
    "x-goog-api-key": apiKey,
    "Content-Type": "application/json",
  };
  const body = {
    systemInstruction: { parts: [{ text: sysPrompt }] },
    contents: conversation.map((item) => ({
      role: item.role === "assistant" ? "model" : "user",
      parts: [{ text: item.content }],
    })),
    generationConfig: { temperature },
  };
  return { url, headers, body };
}

function joinTextParts(parts, requireType = null) {
  if (!Array.isArray(parts)) {
    return "";
  }
  const texts = [];
  for (const part of parts) {
    if (!part || typeof part !== "object") {
      continue;
    }
    if (requireType !== null && part.type !== requireType) {
      continue;
    }
    if (typeof part.text === "string") {
      texts.push(part.text);
    }
  }
  return texts.join("").trim();
}

export function parseResponse(protocol, payload) {
  if (typeof protocol !== "string" || !Object.hasOwn(PROTOCOLS, protocol)) {
    throw new AIError("config", `不支持的协议类型：${protocol}`);
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new AIError("invalid_response", "接口返回内容不是合法的 JSON 对象。");
  }

  let text = "";
  if (protocol === "openai_chat") {
    const first = Array.isArray(payload.choices) ? payload.choices[0] : null;
    const content = first && typeof first === "object" ? first.message?.content : null;
    if (typeof content === "string") {
      text = content.trim();
    } else if (Array.isArray(content)) {
      text = joinTextParts(content);
    }
  } else if (protocol === "openai_responses") {
    if (typeof payload.output_text === "string" && payload.output_text.trim()) {
      text = payload.output_text.trim();
    } else if (Array.isArray(payload.output)) {
      const chunks = [];
      for (const item of payload.output) {
        if (item && typeof item === "object") {
          const chunk = joinTextParts(item.content);
          if (chunk) {
            chunks.push(chunk);
          }
        }
      }
      text = chunks.join("").trim();
    }
  } else if (protocol === "anthropic") {
    text = joinTextParts(payload.content, "text");
  } else if (protocol === "gemini") {
    const first = Array.isArray(payload.candidates) ? payload.candidates[0] : null;
    if (first && typeof first === "object" && first.content && typeof first.content === "object") {
      text = joinTextParts(first.content.parts);
    }
  }

  if (!text) {
    throw new AIError("invalid_response", "接口已响应，但未解析出有效回复文本。");
  }
  return text;
}

function mapHttpError(status) {
  if (status === 401 || status === 403) {
    return new AIError("auth", `鉴权失败（HTTP ${status}），请检查 API Key 是否正确。`);
  }
  if (status === 404) {
    return new AIError("not_found", "接口地址或模型不存在（HTTP 404），请检查 Base URL 与 Model。");
  }
  if (status === 429) {
    return new AIError("rate_limit", "请求过于频繁或额度不足（HTTP 429），请稍后再试。");
  }
  return new AIError("network", `接口返回异常（HTTP ${status}），请稍后重试或检查服务商状态。`);
}

function getNativeCapacitorHttp(fetchImpl) {
  if (fetchImpl) {
    return null;
  }
  const capacitor = globalThis.Capacitor;
  if (!capacitor) {
    return null;
  }
  const isNative =
    typeof capacitor.isNativePlatform === "function"
      ? capacitor.isNativePlatform()
      : Boolean(capacitor.platform && capacitor.platform !== "web");
  if (!isNative) {
    return null;
  }
  return capacitor.Plugins?.CapacitorHttp ?? null;
}

function parseJsonString(rawText) {
  try {
    return JSON.parse(rawText);
  } catch {
    throw new AIError("invalid_response", "接口返回内容无法按 JSON 解析，请确认接口地址正确。");
  }
}

async function executeChat(cfg, history, userText, mode = "chat", fetchImpl = null) {
  const { url, headers, body } = buildRequest(cfg, history, userText, mode);
  const timeoutSec =
    typeof cfg.timeout_sec === "number" && Number.isFinite(cfg.timeout_sec) && cfg.timeout_sec > 0
      ? cfg.timeout_sec
      : 30;
  const timeoutMs = timeoutSec * 1000;

  const capHttp = getNativeCapacitorHttp(fetchImpl);
  let payload;

  if (capHttp) {
    let response;
    try {
      response = await capHttp.post({
        url,
        headers,
        data: body,
        connectTimeout: timeoutMs,
        readTimeout: timeoutMs,
      });
    } catch (err) {
      if (err instanceof AIError) {
        throw err;
      }
      const msg = String(err?.message ?? "").toLowerCase();
      if (msg.includes("timeout") || msg.includes("timed out")) {
        throw new AIError("timeout", `请求超时（超过 ${timeoutSec} 秒），请检查网络或调大超时时间。`);
      }
      throw new AIError("network", "网络连接失败，请检查 Base URL、网络环境或代理设置。");
    }

    const status = Number(response?.status ?? 0);
    if (status < 200 || status >= 300) {
      throw mapHttpError(status);
    }
    payload = typeof response.data === "string" ? parseJsonString(response.data) : response.data;
  } else {
    const activeFetch = fetchImpl ?? globalThis.fetch;
    if (typeof activeFetch !== "function") {
      throw new AIError("network", "当前运行环境不支持 fetch 网络请求。");
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await activeFetch(url, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      if (!response.ok) {
        throw mapHttpError(response.status);
      }
      try {
        if (typeof response.text === "function") {
          const rawText = await response.text();
          if (controller.signal.aborted) {
            throw new AIError("timeout", `请求超时（超过 ${timeoutSec} 秒），请检查网络或调大超时时间。`);
          }
          payload = parseJsonString(rawText);
        } else if (typeof response.json === "function") {
          payload = await response.json();
          if (controller.signal.aborted) {
            throw new AIError("timeout", `请求超时（超过 ${timeoutSec} 秒），请检查网络或调大超时时间。`);
          }
        } else {
          throw new AIError("invalid_response", "接口返回内容无法按 JSON 解析，请确认接口地址正确。");
        }
      } catch (bodyErr) {
        if (bodyErr instanceof AIError) {
          throw bodyErr;
        }
        if (bodyErr?.name === "AbortError" || controller.signal.aborted) {
          throw new AIError("timeout", `请求超时（超过 ${timeoutSec} 秒），请检查网络或调大超时时间。`);
        }
        throw new AIError("invalid_response", "接口返回内容无法按 JSON 解析，请确认接口地址正确。");
      }
    } catch (err) {
      if (err instanceof AIError) {
        throw err;
      }
      if (err?.name === "AbortError" || controller.signal.aborted) {
        throw new AIError("timeout", `请求超时（超过 ${timeoutSec} 秒），请检查网络或调大超时时间。`);
      }
      if (err instanceof TypeError) {
        throw new AIError(
          "network",
          "网络请求失败，可能是网络断开、接口地址错误，或浏览器拦截了跨域请求（CORS）。使用 Android APK 客户端则不受 CORS 限制。",
        );
      }
      throw new AIError("network", "网络连接失败，请检查 Base URL、网络环境或代理设置。");
    } finally {
      clearTimeout(timer);
    }
  }

  return parseResponse(cfg.protocol, payload);
}

export async function sendChat(cfg, history, userText, mode = "chat", fetchImpl = null) {
  if (!cfg?.enabled) {
    throw new AIError("config", "AI 对话尚未启用。");
  }
  return executeChat(cfg, history, userText, mode, fetchImpl);
}

export async function testConnection(cfg, fetchImpl = null) {
  return executeChat(cfg, [], CONNECTION_TEST_PROMPT, "chat", fetchImpl);
}
