"""多协议 AI 客户端：仅使用 Python 标准库，支持 4 种协议并默认安全回退。"""

from dataclasses import dataclass
import http.client
import json
import math
import socket
import urllib.error
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# 一、协议、服务商预设与默认人设
# ---------------------------------------------------------------------------

PROTOCOLS = {
    "openai_chat": "OpenAI 兼容（Chat Completions）",
    "openai_responses": "OpenAI 新版（Responses）",
    "anthropic": "Anthropic Claude（Messages）",
    "gemini": "Google Gemini（原生协议）",
}

PROVIDER_PRESETS = {
    "deepseek": {
        "name": "DeepSeek",
        "protocol": "openai_chat",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "openai": {
        "name": "OpenAI",
        "protocol": "openai_chat",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "openai_responses": {
        "name": "OpenAI（Responses 协议）",
        "protocol": "openai_responses",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4.1-mini",
    },
    "anthropic": {
        "name": "Anthropic Claude",
        "protocol": "anthropic",
        "base_url": "https://api.anthropic.com",
        "model": "claude-3-5-haiku-latest",
    },
    "gemini": {
        "name": "Google Gemini",
        "protocol": "gemini",
        "base_url": "https://generativelanguage.googleapis.com",
        "model": "gemini-2.5-flash",
    },
    "siliconflow": {
        "name": "硅基流动 SiliconFlow",
        "protocol": "openai_chat",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": "Qwen/Qwen2.5-7B-Instruct",
    },
    "dashscope": {
        "name": "通义千问 DashScope",
        "protocol": "openai_chat",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "moonshot": {
        "name": "Kimi / Moonshot",
        "protocol": "openai_chat",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
    },
    "zhipu": {
        "name": "智谱 GLM",
        "protocol": "openai_chat",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
    },
    "ollama": {
        "name": "本地 Ollama（免 Key）",
        "protocol": "openai_chat",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5:7b",
    },
    "custom": {
        "name": "自定义接口",
        "protocol": "openai_chat",
        "base_url": "",
        "model": "",
    },
}

DEFAULT_CHAT_SYSTEM_PROMPT = (
    "你是陪伴在电脑桌面一角的小黄鸭，温暖、松弛、有点小幽默，"
    "熟悉大学校园与写代码/赶论文的日常。请用简洁自然的中文回复，通常 2 到 4 句话，"
    "多给情绪价值与轻盈的小建议，别说教，也别长篇大论。"
)

DEFAULT_DEBUG_SYSTEM_PROMPT = (
    "你是温暖耐心的「小黄鸭调试」伙伴。请用简短的中文先给予一句共情，"
    "再遵循 5 步苏格拉底式引导（明确目标 → 描述现状 → 缩小范围 → 检验假设 → 最小验证），"
    "每次只提出 1 个聚焦的小问题帮用户自己理清思路；除非用户明确要求，不要直接甩出大段代码。"
)

MAX_HISTORY_MESSAGES = 20
CONNECTION_TEST_PROMPT = "你好，请回复：连接成功"


# ---------------------------------------------------------------------------
# 二、配置与错误类型
# ---------------------------------------------------------------------------


class AIError(Exception):
    """统一的 AI 请求错误，携带错误分类与友好中文提示。"""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


def _sanitize_temperature(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return max(0.0, min(1.5, float(value)))
    return 0.7


def _sanitize_timeout(value) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return max(5, min(120, value))
    return 30


@dataclass
class AIConfig:
    """AI 接口连接与人设配置。"""

    enabled: bool = False
    provider_preset: str = "deepseek"
    protocol: str = "openai_chat"
    base_url: str = "https://api.deepseek.com/v1"
    api_key: str = ""
    model: str = "deepseek-chat"
    system_prompt: str = ""
    temperature: float = 0.7
    timeout_sec: int = 30

    def is_ready(self) -> bool:
        if not self.enabled:
            return False
        if self.protocol not in PROTOCOLS:
            return False
        if not self.base_url.strip() or not self.model.strip():
            return False
        return bool(self.api_key.strip()) or self.provider_preset == "ollama"

    def effective_system_prompt(self, mode: str = "chat") -> str:
        if mode == "debug":
            return DEFAULT_DEBUG_SYSTEM_PROMPT
        custom = self.system_prompt.strip()
        return custom or DEFAULT_CHAT_SYSTEM_PROMPT

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "provider_preset": self.provider_preset,
            "protocol": self.protocol,
            "base_url": self.base_url,
            "api_key": self.api_key,
            "model": self.model,
            "system_prompt": self.system_prompt,
            "temperature": self.temperature,
            "timeout_sec": self.timeout_sec,
        }

    @classmethod
    def from_dict(cls, data) -> "AIConfig":
        if not isinstance(data, dict):
            return cls()
        enabled = data.get("enabled") if isinstance(data.get("enabled"), bool) else False
        raw_preset = data.get("provider_preset")
        provider_preset = raw_preset if isinstance(raw_preset, str) and raw_preset in PROVIDER_PRESETS else "deepseek"
        raw_protocol = data.get("protocol")
        protocol = raw_protocol if isinstance(raw_protocol, str) and raw_protocol in PROTOCOLS else "openai_chat"
        base_url = data.get("base_url") if isinstance(data.get("base_url"), str) else "https://api.deepseek.com/v1"
        api_key = data.get("api_key") if isinstance(data.get("api_key"), str) else ""
        model = data.get("model") if isinstance(data.get("model"), str) else "deepseek-chat"
        system_prompt = data.get("system_prompt") if isinstance(data.get("system_prompt"), str) else ""
        return cls(
            enabled=enabled,
            provider_preset=provider_preset,
            protocol=protocol,
            base_url=base_url,
            api_key=api_key,
            model=model,
            system_prompt=system_prompt,
            temperature=_sanitize_temperature(data.get("temperature")),
            timeout_sec=_sanitize_timeout(data.get("timeout_sec")),
        )


# ---------------------------------------------------------------------------
# 三、请求构造与响应解析
# ---------------------------------------------------------------------------


def _validate_endpoint_config(cfg: AIConfig) -> None:
    if cfg.protocol not in PROTOCOLS:
        raise AIError("config", f"不支持的协议类型：{cfg.protocol}")
    base_url = cfg.base_url.strip()
    if not base_url:
        raise AIError("config", "请先填写接口地址（Base URL）。")
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise AIError("config", "接口地址（Base URL）必须是有效的 http:// 或 https:// 地址。")
    if not cfg.model.strip():
        raise AIError("config", "请先填写模型名称（Model）。")
    if cfg.provider_preset != "ollama" and not cfg.api_key.strip():
        raise AIError("config", "请先填写 API Key（本地 Ollama 预设可留空）。")


def _trim_history(history) -> list[dict]:
    if not isinstance(history, (list, tuple)):
        return []
    cleaned = []
    for item in history:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            cleaned.append({"role": role, "content": content})
    return cleaned[-MAX_HISTORY_MESSAGES:]


def _resolve_endpoint(protocol: str, base_url: str, model: str) -> str:
    raw_url = base_url.strip().rstrip("/")
    parsed = urllib.parse.urlparse(raw_url)
    path_empty = parsed.path in ("", "/")

    if protocol == "openai_chat":
        if raw_url.endswith("/chat/completions"):
            return raw_url
        if path_empty:
            return f"{raw_url}/v1/chat/completions"
        return f"{raw_url}/chat/completions"

    if protocol == "openai_responses":
        if raw_url.endswith("/responses"):
            return raw_url
        if path_empty:
            return f"{raw_url}/v1/responses"
        return f"{raw_url}/responses"

    if protocol == "anthropic":
        if raw_url.endswith("/messages"):
            return raw_url
        if raw_url.endswith("/v1"):
            return f"{raw_url}/messages"
        return f"{raw_url}/v1/messages"

    if protocol == "gemini":
        if ":generateContent" in raw_url:
            return raw_url
        if raw_url.endswith("/v1beta") or raw_url.endswith("/v1"):
            return f"{raw_url}/models/{model}:generateContent"
        return f"{raw_url}/v1beta/models/{model}:generateContent"

    raise AIError("config", f"不支持的协议类型：{protocol}")


def build_request(
    cfg: AIConfig,
    history: list[dict],
    user_text: str,
    mode: str = "chat",
) -> tuple[str, dict, dict]:
    """根据协议类型构造 (url, headers, json_body)。"""
    _validate_endpoint_config(cfg)
    model = cfg.model.strip()
    api_key = cfg.api_key.strip()
    sys_prompt = cfg.effective_system_prompt(mode)
    trimmed_history = _trim_history(history)
    conversation = [*trimmed_history, {"role": "user", "content": user_text}]
    url = _resolve_endpoint(cfg.protocol, cfg.base_url, model)

    if cfg.protocol == "openai_chat":
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        body = {
            "model": model,
            "messages": [{"role": "system", "content": sys_prompt}, *conversation],
            "temperature": cfg.temperature,
        }
        return url, headers, body

    if cfg.protocol == "openai_responses":
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        body = {
            "model": model,
            "instructions": sys_prompt,
            "input": conversation,
            "temperature": cfg.temperature,
        }
        return url, headers, body

    if cfg.protocol == "anthropic":
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        body = {
            "model": model,
            "max_tokens": 1024,
            "system": sys_prompt,
            "messages": conversation,
            "temperature": cfg.temperature,
        }
        return url, headers, body

    # Gemini：密钥仅通过请求头传递，绝不写入 URL 查询参数
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    body = {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [
            {
                "role": "model" if item["role"] == "assistant" else "user",
                "parts": [{"text": item["content"]}],
            }
            for item in conversation
        ],
        "generationConfig": {"temperature": cfg.temperature},
    }
    return url, headers, body


def _join_text_parts(parts, require_type: str | None = None) -> str:
    if not isinstance(parts, list):
        return ""
    texts = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        if require_type is not None and part.get("type") != require_type:
            continue
        text = part.get("text")
        if isinstance(text, str):
            texts.append(text)
    return "".join(texts).strip()


def parse_response(protocol: str, payload: dict) -> str:
    """从 4 种协议的响应 JSON 中提取回复正文。"""
    if protocol not in PROTOCOLS:
        raise AIError("config", f"不支持的协议类型：{protocol}")
    if not isinstance(payload, dict):
        raise AIError("invalid_response", "接口返回内容不是合法的 JSON 对象。")

    text = ""
    if protocol == "openai_chat":
        choices = payload.get("choices")
        if isinstance(choices, list) and choices and isinstance(choices[0], dict):
            message = choices[0].get("message")
            if isinstance(message, dict):
                content = message.get("content")
                if isinstance(content, str):
                    text = content.strip()
                elif isinstance(content, list):
                    text = _join_text_parts(content)

    elif protocol == "openai_responses":
        output_text = payload.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            text = output_text.strip()
        else:
            output = payload.get("output")
            if isinstance(output, list):
                chunks = []
                for item in output:
                    if isinstance(item, dict):
                        chunk = _join_text_parts(item.get("content"))
                        if chunk:
                            chunks.append(chunk)
                text = "".join(chunks).strip()

    elif protocol == "anthropic":
        text = _join_text_parts(payload.get("content"), require_type="text")

    elif protocol == "gemini":
        candidates = payload.get("candidates")
        if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict):
            content = candidates[0].get("content")
            if isinstance(content, dict):
                text = _join_text_parts(content.get("parts"))

    if not text:
        raise AIError("invalid_response", "接口已响应，但未解析出有效回复文本。")
    return text


# ---------------------------------------------------------------------------
# 四、网络请求与连接测试
# ---------------------------------------------------------------------------


def _map_http_error(code: int) -> AIError:
    if code in (401, 403):
        return AIError("auth", f"鉴权失败（HTTP {code}），请检查 API Key 是否正确。")
    if code == 404:
        return AIError("not_found", "接口地址或模型不存在（HTTP 404），请检查 Base URL 与 Model。")
    if code == 429:
        return AIError("rate_limit", "请求过于频繁或额度不足（HTTP 429），请稍后再试。")
    return AIError("network", f"接口返回异常（HTTP {code}），请稍后重试或检查服务商状态。")


def _execute_chat(cfg: AIConfig, history: list[dict], user_text: str, mode: str = "chat") -> str:
    url, headers, body = build_request(cfg, history, user_text, mode=mode)
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")

    try:
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=cfg.timeout_sec) as resp:
            raw_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        raise _map_http_error(code) from exc
    except (socket.timeout, TimeoutError) as exc:
        raise AIError("timeout", f"请求超时（超过 {cfg.timeout_sec} 秒），请检查网络或调大超时时间。") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise AIError("timeout", f"请求超时（超过 {cfg.timeout_sec} 秒），请检查网络或调大超时时间。") from exc
        raise AIError("network", "网络连接失败，请检查 Base URL、网络环境或代理设置。") from exc
    except (ValueError, http.client.InvalidURL) as exc:
        raise AIError("config", "接口地址或请求头格式无效，请检查 Base URL 与 API Key。") from exc
    except (http.client.HTTPException, OSError) as exc:
        raise AIError("network", "网络连接中断或响应不完整，请稍后重试。") from exc

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AIError("invalid_response", "接口返回内容无法按 JSON 解析，请确认接口地址正确。") from exc

    return parse_response(cfg.protocol, payload)


def send_chat(cfg: AIConfig, history: list[dict], user_text: str, mode: str = "chat") -> str:
    """发送对话请求；未启用或配置不完整时直接抛出 AIError('config')，不发起网络请求。"""
    if not cfg.enabled:
        raise AIError("config", "AI 对话尚未启用。")
    return _execute_chat(cfg, history, user_text, mode=mode)


def test_connection(cfg: AIConfig) -> str:
    """发送轻量连通性测试请求（允许在未勾选启用时直接测试当前填写的参数）。"""
    return _execute_chat(cfg, [], CONNECTION_TEST_PROMPT, mode="chat")
