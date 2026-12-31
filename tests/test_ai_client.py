"""Unit and local HTTP integration tests for wardrobe, settings_store, and ai_client."""
import http.client
import http.server
import json
import os
import random
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

CODE_DIR = Path(__file__).resolve().parent.parent / "code"
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import ai_client
import settings_store
import wardrobe


class _MockAIHandler(http.server.BaseHTTPRequestHandler):
    """Lightweight local HTTP handler that records requests and returns scripted responses."""

    def log_message(self, format, *args):  # noqa: A002
        return

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else ""
        try:
            body = json.loads(raw_body) if raw_body else None
        except json.JSONDecodeError:
            body = raw_body

        self.server.recorded.append(
            {
                "path": self.path,
                "headers": {k.lower(): v for k, v in self.headers.items()},
                "body": body,
            }
        )

        status, resp_body, delay = self.server.handler_plan(self.path, self.headers, body)
        if delay > 0:
            self.server.stop_event.wait(delay)

        self.send_response(status)
        if isinstance(resp_body, (dict, list)):
            payload = json.dumps(resp_body, ensure_ascii=False).encode("utf-8")
            self.send_header("Content-Type", "application/json; charset=utf-8")
        else:
            payload = str(resp_body).encode("utf-8")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        try:
            self.end_headers()
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return


class _LocalAIServer:
    def __init__(self, handler_plan):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockAIHandler)
        self.server.recorded = []
        self.server.handler_plan = handler_plan
        self.server.stop_event = threading.Event()
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.server.stop_event.set()
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2)

    @property
    def recorded(self):
        return self.server.recorded


class WardrobeTests(unittest.TestCase):
    def test_wardrobe_constants_and_presets_match_spec(self):
        self.assertEqual(
            wardrobe.COATS,
            {"yellow": "经典明黄", "white": "软萌奶白", "black": "星空夜黑"},
        )
        self.assertEqual(
            wardrobe.HEADWEARS,
            {
                "none": "无头饰",
                "crown": "金色小皇冠",
                "beanie": "暖冬毛线帽",
                "sprout": "呆萌小草芽",
                "halo": "天使小光环",
            },
        )
        self.assertEqual(
            wardrobe.FACEWEARS,
            {
                "none": "无脸饰",
                "sunglasses": "酷炫黑墨镜",
                "glasses": "学霸圆框眼镜",
                "pixel_shades": "像素墨镜",
                "blush": "元气腮红",
            },
        )
        self.assertEqual(
            wardrobe.NECKWEARS,
            {
                "none": "无服饰",
                "scarf": "温暖红围巾",
                "bowtie": "绅士蝴蝶结",
                "tie": "早八小领带",
                "bell": "金色小铃铛",
            },
        )
        self.assertEqual(wardrobe.OPAQUE_FACEWEARS, ("sunglasses", "pixel_shades"))
        self.assertEqual(
            wardrobe.PRESET_WARDROBES,
            {
                "classic": {"coat": "yellow", "headwear": "none", "facewear": "none", "neckwear": "none"},
                "sunglasses": {"coat": "yellow", "headwear": "none", "facewear": "sunglasses", "neckwear": "none"},
                "crown": {"coat": "yellow", "headwear": "crown", "facewear": "none", "neckwear": "none"},
                "scarf": {"coat": "yellow", "headwear": "none", "facewear": "none", "neckwear": "scarf"},
                "midnight": {"coat": "black", "headwear": "none", "facewear": "sunglasses", "neckwear": "scarf"},
            },
        )

    def test_wardrobe_defaults_and_to_dict(self):
        self.assertEqual(
            wardrobe.DEFAULT_WARDROBE.to_dict(),
            {"coat": "yellow", "headwear": "none", "facewear": "none", "neckwear": "none"},
        )

    def test_wardrobe_from_dict_sanitizes_invalid_and_non_dict_inputs(self):
        for bad in (None, "classic", 123, ["yellow"]):
            self.assertEqual(wardrobe.WardrobeState.from_dict(bad), wardrobe.DEFAULT_WARDROBE)

        sanitized = wardrobe.WardrobeState.from_dict(
            {
                "coat": "purple",
                "headwear": ["unhashable"],
                "facewear": "glasses",
                "neckwear": 42,
            }
        )
        self.assertEqual(
            sanitized,
            wardrobe.WardrobeState(coat="yellow", headwear="none", facewear="glasses", neckwear="none"),
        )

    def test_wardrobe_from_preset_and_matching_preset(self):
        midnight = wardrobe.WardrobeState.from_preset("midnight")
        self.assertEqual(
            midnight,
            wardrobe.WardrobeState(coat="black", headwear="none", facewear="sunglasses", neckwear="scarf"),
        )
        self.assertEqual(midnight.matching_preset(), "midnight")

        unknown = wardrobe.WardrobeState.from_preset("nonexistent")
        self.assertEqual(unknown, wardrobe.DEFAULT_WARDROBE)
        self.assertEqual(unknown.matching_preset(), "classic")

        custom = wardrobe.WardrobeState(coat="white", headwear="halo", facewear="blush", neckwear="bell")
        self.assertIsNone(custom.matching_preset())

    def test_wardrobe_visible_facewear_happy_hides_opaque_only(self):
        for opaque in ("sunglasses", "pixel_shades"):
            state = wardrobe.WardrobeState(facewear=opaque)
            self.assertEqual(state.visible_facewear(is_happy=False), opaque)
            self.assertEqual(state.visible_facewear(is_happy=True), "none")

        for non_opaque in ("none", "glasses", "blush"):
            state = wardrobe.WardrobeState(facewear=non_opaque)
            self.assertEqual(state.visible_facewear(is_happy=False), non_opaque)
            self.assertEqual(state.visible_facewear(is_happy=True), non_opaque)

    def test_random_wardrobe_returns_valid_state_with_rng(self):
        rng_a = random.Random(2026)
        rng_b = random.Random(2026)
        first = wardrobe.random_wardrobe(rng=rng_a)
        second = wardrobe.random_wardrobe(rng=rng_b)
        self.assertEqual(first, second)
        self.assertIn(first.coat, wardrobe.COATS)
        self.assertIn(first.headwear, wardrobe.HEADWEARS)
        self.assertIn(first.facewear, wardrobe.FACEWEARS)
        self.assertIn(first.neckwear, wardrobe.NECKWEARS)


class SettingsStoreTests(unittest.TestCase):
    def test_default_settings_path_respects_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            override = str(Path(tmp) / "custom_settings.json")
            with mock.patch.dict(os.environ, {"DUCK_SETTINGS_PATH": override}, clear=False):
                self.assertEqual(settings_store.default_settings_path(), Path(override))

    def test_default_settings_path_uses_appdata_on_windows_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if k != "DUCK_SETTINGS_PATH"}
            env["APPDATA"] = tmp
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(os, "name", "nt"):
                self.assertEqual(
                    settings_store.default_settings_path(),
                    Path(tmp) / "DesktopRubberDuck" / "settings.json",
                )

    def test_default_settings_structure(self):
        defaults = settings_store.default_settings()
        self.assertEqual(defaults["skin"], "classic")
        self.assertEqual(defaults["wardrobe"], wardrobe.DEFAULT_WARDROBE.to_dict())
        self.assertEqual(defaults["appearance_mode"], "png")
        self.assertEqual(defaults["interval"], 1800)
        self.assertIs(defaults["dnd"], False)
        self.assertIs(defaults["sound_enabled"], True)
        self.assertEqual(defaults["double_click_action"], "chat")
        self.assertEqual(defaults["left_click_action"], "pet")
        self.assertEqual(defaults["ai"], ai_client.AIConfig().to_dict())

    def test_load_settings_missing_and_corrupt_and_non_dict_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does_not_exist.json"
            self.assertEqual(settings_store.load_settings(missing), settings_store.default_settings())

            corrupt = Path(tmp) / "corrupt.json"
            corrupt.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(settings_store.load_settings(corrupt), settings_store.default_settings())

            non_dict = Path(tmp) / "list.json"
            non_dict.write_text("[1, 2, 3]", encoding="utf-8")
            self.assertEqual(settings_store.load_settings(non_dict), settings_store.default_settings())

    def test_load_settings_sanitizes_invalid_enums_and_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad_fields.json"
            path.write_text(
                json.dumps(
                    {
                        "skin": "bogus",
                        "wardrobe": {"coat": "white", "headwear": "invalid", "facewear": "blush", "neckwear": "bell"},
                        "appearance_mode": "webp",
                        "interval": True,
                        "dnd": "false",
                        "sound_enabled": 0,
                        "double_click_action": "quack",
                        "left_click_action": ["quack"],
                        "ai": {"enabled": "yes", "protocol": "xml", "temperature": 9.9, "timeout_sec": False},
                    }
                ),
                encoding="utf-8",
            )
            loaded = settings_store.load_settings(path)
            self.assertEqual(
                loaded["wardrobe"],
                {"coat": "white", "headwear": "none", "facewear": "blush", "neckwear": "bell"},
            )
            self.assertEqual(loaded["skin"], "classic")
            self.assertEqual(loaded["appearance_mode"], "png")
            self.assertEqual(loaded["interval"], 1800)
            self.assertIs(loaded["dnd"], False)
            self.assertIs(loaded["sound_enabled"], True)
            self.assertEqual(loaded["left_click_action"], "pet")
            self.assertEqual(loaded["double_click_action"], "chat")
            self.assertIs(loaded["ai"]["enabled"], False)
            self.assertEqual(loaded["ai"]["protocol"], "openai_chat")
            self.assertEqual(loaded["ai"]["temperature"], 1.5)
            self.assertEqual(loaded["ai"]["timeout_sec"], 30)

    def test_load_settings_legacy_skin_migrates_to_wardrobe(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.json"
            path.write_text(json.dumps({"skin": "midnight", "interval": 900}), encoding="utf-8")
            loaded = settings_store.load_settings(path)
            self.assertEqual(loaded["skin"], "midnight")
            self.assertEqual(loaded["wardrobe"], wardrobe.PRESET_WARDROBES["midnight"])
            self.assertEqual(loaded["interval"], 900)
            self.assertEqual(loaded["double_click_action"], "chat")

    def test_save_settings_atomic_roundtrip_and_no_tmp_leftover(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "dir" / "settings.json"
            data = settings_store.default_settings()
            data["wardrobe"] = {"coat": "black", "headwear": "crown", "facewear": "glasses", "neckwear": "tie"}
            data["appearance_mode"] = "gif"
            data["interval"] = 20
            data["dnd"] = True
            data["sound_enabled"] = False
            data["double_click_action"] = "repeat"
            data["ai"]["enabled"] = True
            data["ai"]["api_key"] = "sk-test-local"

            written = settings_store.save_settings(data, target)
            self.assertEqual(written, target)
            self.assertTrue(target.exists())
            self.assertFalse(target.with_name(f"{target.name}.tmp").exists())

            loaded = settings_store.load_settings(target)
            self.assertEqual(loaded["wardrobe"], data["wardrobe"])
            self.assertEqual(loaded["skin"], "classic")
            self.assertEqual(loaded["appearance_mode"], "gif")
            self.assertEqual(loaded["interval"], 20)
            self.assertIs(loaded["dnd"], True)
            self.assertIs(loaded["sound_enabled"], False)
            self.assertEqual(loaded["double_click_action"], "repeat")
            self.assertEqual(loaded["ai"]["api_key"], "sk-test-local")


class AIClientConfigAndRequestTests(unittest.TestCase):
    def test_protocols_and_provider_presets_match_spec(self):
        self.assertEqual(
            ai_client.PROTOCOLS,
            {
                "openai_chat": "OpenAI 兼容（Chat Completions）",
                "openai_responses": "OpenAI 新版（Responses）",
                "anthropic": "Anthropic Claude（Messages）",
                "gemini": "Google Gemini（原生协议）",
            },
        )
        expected_presets = [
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
        ]
        self.assertEqual(list(ai_client.PROVIDER_PRESETS.keys()), expected_presets)
        self.assertEqual(ai_client.PROVIDER_PRESETS["zhipu"]["base_url"], "https://open.bigmodel.cn/api/paas/v4")
        self.assertEqual(ai_client.PROVIDER_PRESETS["ollama"]["base_url"], "http://127.0.0.1:11434/v1")
        self.assertEqual(ai_client.PROVIDER_PRESETS["anthropic"]["protocol"], "anthropic")
        self.assertEqual(ai_client.PROVIDER_PRESETS["gemini"]["protocol"], "gemini")
        self.assertEqual(ai_client.PROVIDER_PRESETS["openai_responses"]["protocol"], "openai_responses")
        self.assertEqual(ai_client.PROVIDER_PRESETS["custom"]["base_url"], "")
        self.assertEqual(ai_client.PROVIDER_PRESETS["custom"]["model"], "")

    def test_ai_config_is_ready_rules(self):
        self.assertFalse(ai_client.AIConfig(enabled=False, api_key="sk-123").is_ready())
        self.assertFalse(ai_client.AIConfig(enabled=True, protocol="xml", api_key="sk").is_ready())
        self.assertFalse(ai_client.AIConfig(enabled=True, provider_preset="deepseek", api_key="   ").is_ready())
        self.assertTrue(
            ai_client.AIConfig(
                enabled=True,
                provider_preset="deepseek",
                base_url="https://api.deepseek.com/v1",
                model="deepseek-chat",
                api_key="sk-123",
            ).is_ready()
        )
        self.assertTrue(
            ai_client.AIConfig(
                enabled=True,
                provider_preset="ollama",
                base_url="http://127.0.0.1:11434/v1",
                model="qwen2.5:7b",
                api_key="",
            ).is_ready()
        )
        self.assertFalse(
            ai_client.AIConfig(enabled=True, provider_preset="ollama", base_url="", model="qwen2.5:7b").is_ready()
        )
        self.assertFalse(
            ai_client.AIConfig(enabled=True, provider_preset="ollama", base_url="http://127.0.0.1:11434/v1", model="").is_ready()
        )

    def test_ai_config_effective_system_prompt_chat_and_debug(self):
        cfg = ai_client.AIConfig(system_prompt="  自定义人设  ")
        self.assertEqual(cfg.effective_system_prompt("chat"), "自定义人设")
        self.assertEqual(cfg.effective_system_prompt("debug"), ai_client.DEFAULT_DEBUG_SYSTEM_PROMPT)

        empty_cfg = ai_client.AIConfig(system_prompt="   ")
        self.assertEqual(empty_cfg.effective_system_prompt("chat"), ai_client.DEFAULT_CHAT_SYSTEM_PROMPT)

    def test_ai_config_from_dict_sanitizes_invalid_values(self):
        self.assertEqual(ai_client.AIConfig.from_dict("bad"), ai_client.AIConfig())
        cfg = ai_client.AIConfig.from_dict(
            {
                "enabled": "true",
                "provider_preset": "unknown",
                "protocol": "soap",
                "base_url": "",
                "model": "",
                "temperature": float("nan"),
                "timeout_sec": -5,
            }
        )
        self.assertIs(cfg.enabled, False)
        self.assertEqual(cfg.provider_preset, "deepseek")
        self.assertEqual(cfg.protocol, "openai_chat")
        self.assertEqual(cfg.base_url, "")
        self.assertEqual(cfg.model, "")
        self.assertEqual(cfg.temperature, 0.7)
        self.assertEqual(cfg.timeout_sec, 5)

        self.assertEqual(ai_client.AIConfig.from_dict({"temperature": -0.5}).temperature, 0.0)
        self.assertEqual(ai_client.AIConfig.from_dict({"temperature": 2.0}).temperature, 1.5)
        self.assertEqual(ai_client.AIConfig.from_dict({"timeout_sec": 1}).timeout_sec, 5)
        self.assertEqual(ai_client.AIConfig.from_dict({"timeout_sec": 300}).timeout_sec, 120)

    def test_build_request_openai_chat_endpoint_normalization(self):
        cases = [
            ("https://api.openai.com", "https://api.openai.com/v1/chat/completions"),
            ("https://api.openai.com/", "https://api.openai.com/v1/chat/completions"),
            ("https://api.deepseek.com/v1/", "https://api.deepseek.com/v1/chat/completions"),
            ("https://open.bigmodel.cn/api/paas/v4/", "https://open.bigmodel.cn/api/paas/v4/chat/completions"),
            ("https://example.com/custom/chat/completions/", "https://example.com/custom/chat/completions"),
        ]
        for base_url, expected_url in cases:
            cfg = ai_client.AIConfig(
                enabled=True,
                protocol="openai_chat",
                base_url=base_url,
                api_key="sk-abc",
                model="test-model",
                temperature=0.5,
            )
            url, headers, body = ai_client.build_request(cfg, [], "你好")
            self.assertEqual(url, expected_url)
            self.assertEqual(headers["Authorization"], "Bearer sk-abc")
            self.assertEqual(headers["Content-Type"], "application/json")
            self.assertEqual(body["model"], "test-model")
            self.assertEqual(body["temperature"], 0.5)
            self.assertEqual(body["messages"][0]["role"], "system")
            self.assertEqual(body["messages"][-1], {"role": "user", "content": "你好"})

        ollama_cfg = ai_client.AIConfig(
            enabled=True,
            provider_preset="ollama",
            protocol="openai_chat",
            base_url="http://127.0.0.1:11434/v1/",
            api_key="",
            model="qwen2.5:7b",
        )
        url, headers, _ = ai_client.build_request(ollama_cfg, [], "hi")
        self.assertEqual(url, "http://127.0.0.1:11434/v1/chat/completions")
        self.assertNotIn("Authorization", headers)

    def test_build_request_openai_responses_endpoint_and_payload(self):
        cases = [
            ("https://api.openai.com", "https://api.openai.com/v1/responses"),
            ("https://api.openai.com/", "https://api.openai.com/v1/responses"),
            ("https://api.openai.com/v1/", "https://api.openai.com/v1/responses"),
            ("https://proxy.example.com/custom/responses/", "https://proxy.example.com/custom/responses"),
        ]
        for base_url, expected_url in cases:
            cfg = ai_client.AIConfig(
                enabled=True,
                protocol="openai_responses",
                base_url=base_url,
                api_key="sk-resp",
                model="gpt-4.1-mini",
            )
            url, headers, body = ai_client.build_request(
                cfg,
                [{"role": "user", "content": "早安"}, {"role": "assistant", "content": "早安呀"}],
                "今天好冷",
            )
            self.assertEqual(url, expected_url)
            self.assertEqual(headers["Authorization"], "Bearer sk-resp")
            self.assertEqual(body["instructions"], ai_client.DEFAULT_CHAT_SYSTEM_PROMPT)
            self.assertEqual(
                body["input"],
                [
                    {"role": "user", "content": "早安"},
                    {"role": "assistant", "content": "早安呀"},
                    {"role": "user", "content": "今天好冷"},
                ],
            )

    def test_build_request_anthropic_endpoint_headers_and_payload(self):
        cases = [
            ("https://api.anthropic.com", "https://api.anthropic.com/v1/messages"),
            ("https://api.anthropic.com/", "https://api.anthropic.com/v1/messages"),
            ("https://api.anthropic.com/v1/", "https://api.anthropic.com/v1/messages"),
            ("https://proxy.example.com/anthropic/v1/messages/", "https://proxy.example.com/anthropic/v1/messages"),
        ]
        for base_url, expected_url in cases:
            cfg = ai_client.AIConfig(
                enabled=True,
                provider_preset="anthropic",
                protocol="anthropic",
                base_url=base_url,
                api_key="sk-ant",
                model="claude-3-5-haiku-latest",
            )
            url, headers, body = ai_client.build_request(cfg, [], "帮我看看思路")
            self.assertEqual(url, expected_url)
            self.assertEqual(headers["x-api-key"], "sk-ant")
            self.assertEqual(headers["anthropic-version"], "2023-06-01")
            self.assertEqual(headers["Content-Type"], "application/json")
            self.assertEqual(body["max_tokens"], 1024)
            self.assertEqual(body["system"], ai_client.DEFAULT_CHAT_SYSTEM_PROMPT)
            self.assertEqual(body["messages"], [{"role": "user", "content": "帮我看看思路"}])

    def test_build_request_gemini_endpoint_headers_and_payload(self):
        cases = [
            (
                "https://generativelanguage.googleapis.com",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            ),
            (
                "https://generativelanguage.googleapis.com/v1beta/",
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
            ),
            (
                "https://generativelanguage.googleapis.com/v1/",
                "https://generativelanguage.googleapis.com/v1/models/gemini-2.5-flash:generateContent",
            ),
            (
                "https://proxy.example.com/v1beta/models/custom:generateContent/",
                "https://proxy.example.com/v1beta/models/custom:generateContent",
            ),
        ]
        for base_url, expected_url in cases:
            cfg = ai_client.AIConfig(
                enabled=True,
                provider_preset="gemini",
                protocol="gemini",
                base_url=base_url,
                api_key="gem-secret-key",
                model="gemini-2.5-flash",
                temperature=0.6,
            )
            url, headers, body = ai_client.build_request(
                cfg,
                [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "咕嘎~"}],
                "晚上吃什么",
            )
            self.assertEqual(url, expected_url)
            self.assertNotIn("gem-secret-key", url)
            self.assertNotIn("?key=", url)
            self.assertEqual(headers["x-goog-api-key"], "gem-secret-key")
            self.assertEqual(headers["Content-Type"], "application/json")
            self.assertEqual(
                body["systemInstruction"],
                {"parts": [{"text": ai_client.DEFAULT_CHAT_SYSTEM_PROMPT}]},
            )
            self.assertEqual(
                body["contents"],
                [
                    {"role": "user", "parts": [{"text": "你好"}]},
                    {"role": "model", "parts": [{"text": "咕嘎~"}]},
                    {"role": "user", "parts": [{"text": "晚上吃什么"}]},
                ],
            )
            self.assertEqual(body["generationConfig"], {"temperature": 0.6})

    def test_build_request_trims_history_to_20_and_filters_invalid_items(self):
        cfg = ai_client.AIConfig(enabled=True, api_key="sk-123")
        raw_history = [
            {"role": "system", "content": "injected"},
            "bad-entry",
            {"role": "user", "content": 123},
            {"role": "user", "content": "   "},
        ]
        for i in range(26):
            raw_history.append({"role": "user" if i % 2 == 0 else "assistant", "content": f"msg-{i}"})

        _, _, body = ai_client.build_request(cfg, raw_history, "latest")
        # 1 system + 20 trimmed history + 1 user_text = 22 messages
        self.assertEqual(len(body["messages"]), 22)
        self.assertEqual(body["messages"][1]["content"], "msg-6")
        self.assertEqual(body["messages"][20]["content"], "msg-25")
        self.assertEqual(body["messages"][21]["content"], "latest")

    def test_build_request_uses_debug_system_prompt_in_debug_mode(self):
        cfg = ai_client.AIConfig(enabled=True, api_key="sk-123", system_prompt="自定义闲聊")
        _, _, body = ai_client.build_request(cfg, [], "报错了", mode="debug")
        self.assertEqual(body["messages"][0]["content"], ai_client.DEFAULT_DEBUG_SYSTEM_PROMPT)

    def test_build_request_config_validation_errors(self):
        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.build_request(ai_client.AIConfig(protocol="bad", api_key="sk"), [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.build_request(ai_client.AIConfig(base_url="  ", api_key="sk"), [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.build_request(ai_client.AIConfig(model="  ", api_key="sk"), [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.build_request(ai_client.AIConfig(provider_preset="deepseek", api_key=""), [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

    def test_build_request_rejects_invalid_url_scheme_or_host(self):
        for bad_url in (
            "file:///etc/passwd",
            "ftp://example.com/v1",
            "api.deepseek.com/v1",
            "https://",
            "http:///v1",
        ):
            cfg = ai_client.AIConfig(enabled=True, base_url=bad_url, api_key="sk-1", model="deepseek-chat")
            with self.assertRaises(ai_client.AIError, msg=f"Should reject {bad_url!r}") as ctx:
                ai_client.build_request(cfg, [], "hi")
            self.assertEqual(ctx.exception.kind, "config")


class AIClientParseTests(unittest.TestCase):
    def test_parse_response_openai_chat_string_and_parts(self):
        self.assertEqual(
            ai_client.parse_response("openai_chat", {"choices": [{"message": {"content": " 咕嘎！ "}}]}),
            "咕嘎！",
        )
        self.assertEqual(
            ai_client.parse_response(
                "openai_chat",
                {"choices": [{"message": {"content": [{"type": "text", "text": "前半"}, {"type": "text", "text": "后半"}]}}]},
            ),
            "前半后半",
        )

    def test_parse_response_openai_responses_output_text_and_blocks(self):
        self.assertEqual(
            ai_client.parse_response("openai_responses", {"output_text": "直接文本"}),
            "直接文本",
        )
        self.assertEqual(
            ai_client.parse_response(
                "openai_responses",
                {
                    "output_text": "",
                    "output": [
                        {
                            "content": [
                                {"type": "output_text", "text": "第一段"},
                                {"type": "output_text", "text": "第二段"},
                            ]
                        }
                    ],
                },
            ),
            "第一段第二段",
        )

    def test_parse_response_anthropic_text_blocks_only(self):
        payload = {
            "content": [
                {"type": "thinking", "thinking": "ignored"},
                {"type": "text", "text": "你好"},
                {"type": "text", "text": "鸭！"},
            ]
        }
        self.assertEqual(ai_client.parse_response("anthropic", payload), "你好鸭！")

    def test_parse_response_gemini_parts(self):
        payload = {
            "candidates": [
                {"content": {"parts": [{"text": "早八"}, {"text": "加油"}]}}
            ]
        }
        self.assertEqual(ai_client.parse_response("gemini", payload), "早八加油")

    def test_parse_response_empty_or_invalid_raises_ai_error(self):
        for protocol, payload in (
            ("openai_chat", {}),
            ("openai_chat", {"choices": [{"message": {"content": "   "}}]}),
            ("openai_responses", {"output": []}),
            ("anthropic", {"content": [{"type": "thinking", "thinking": "no text"}]}),
            ("gemini", {"candidates": [{"content": {"parts": []}}]}),
            ("openai_chat", "not-a-dict"),
        ):
            with self.assertRaises(ai_client.AIError) as ctx:
                ai_client.parse_response(protocol, payload)
            self.assertEqual(ctx.exception.kind, "invalid_response")


class AIClientHttpIntegrationTests(unittest.TestCase):
    def test_send_chat_all_4_protocols_end_to_end(self):
        def plan(path, headers, body):
            if path == "/v1/chat/completions":
                return 200, {"choices": [{"message": {"content": "chat-ok"}}]}, 0
            if path == "/v1/responses":
                return 200, {"output_text": "resp-ok"}, 0
            if path == "/v1/messages":
                return 200, {"content": [{"type": "text", "text": "claude-ok"}]}, 0
            if path == "/v1beta/models/gemini-2.5-flash:generateContent":
                return 200, {"candidates": [{"content": {"parts": [{"text": "gemini-ok"}]}}]}, 0
            return 404, {"error": "unknown path"}, 0

        with _LocalAIServer(plan) as srv:
            cases = [
                ("openai_chat", "deepseek", "deepseek-chat", "chat-ok", "authorization", "Bearer sk-1"),
                ("openai_responses", "openai_responses", "gpt-4.1-mini", "resp-ok", "authorization", "Bearer sk-1"),
                ("anthropic", "anthropic", "claude-3-5-haiku-latest", "claude-ok", "x-api-key", "sk-1"),
                ("gemini", "gemini", "gemini-2.5-flash", "gemini-ok", "x-goog-api-key", "sk-1"),
            ]
            for protocol, preset, model, expected_reply, header_name, header_val in cases:
                cfg = ai_client.AIConfig(
                    enabled=True,
                    provider_preset=preset,
                    protocol=protocol,
                    base_url=srv.base_url,
                    api_key="sk-1",
                    model=model,
                    timeout_sec=5,
                )
                reply = ai_client.send_chat(cfg, [{"role": "user", "content": "hi"}], "测试")
                self.assertEqual(reply, expected_reply)
                last = srv.recorded[-1]
                self.assertEqual(last["headers"].get(header_name), header_val)
                if protocol == "gemini":
                    self.assertNotIn("sk-1", last["path"])
                    self.assertEqual(last["body"]["contents"][-1]["role"], "user")
                elif protocol == "anthropic":
                    self.assertEqual(last["headers"].get("anthropic-version"), "2023-06-01")

    def test_send_chat_disabled_or_missing_key_raises_without_network_call(self):
        with _LocalAIServer(lambda *_: (200, {}, 0)) as srv:
            disabled = ai_client.AIConfig(
                enabled=False,
                base_url=srv.base_url,
                api_key="sk-1",
                model="m",
            )
            with self.assertRaises(ai_client.AIError) as ctx:
                ai_client.send_chat(disabled, [], "hi")
            self.assertEqual(ctx.exception.kind, "config")
            self.assertEqual(len(srv.recorded), 0)

    def test_test_connection_works_even_when_disabled(self):
        def plan(path, headers, body):
            self.assertEqual(path, "/v1/chat/completions")
            self.assertEqual(body["messages"][-1]["content"], "你好，请回复：连接成功")
            return 200, {"choices": [{"message": {"content": "连接成功"}}]}, 0

        with _LocalAIServer(plan) as srv:
            cfg = ai_client.AIConfig(
                enabled=False,
                provider_preset="deepseek",
                protocol="openai_chat",
                base_url=srv.base_url,
                api_key="sk-test",
                model="deepseek-chat",
                timeout_sec=5,
            )
            self.assertEqual(ai_client.test_connection(cfg), "连接成功")

    def test_send_chat_http_error_mapping(self):
        status_holder = {"code": 401}

        def plan(path, headers, body):
            return status_holder["code"], {"error": {"message": "boom"}}, 0

        with _LocalAIServer(plan) as srv:
            cfg = ai_client.AIConfig(
                enabled=True,
                base_url=srv.base_url,
                api_key="sk-1",
                model="deepseek-chat",
                timeout_sec=5,
            )
            for code, expected_kind in (
                (401, "auth"),
                (403, "auth"),
                (404, "not_found"),
                (429, "rate_limit"),
                (500, "network"),
            ):
                status_holder["code"] = code
                with self.assertRaises(ai_client.AIError) as ctx:
                    ai_client.send_chat(cfg, [], "hi")
                self.assertEqual(ctx.exception.kind, expected_kind, f"HTTP {code} mapped wrongly")

    def test_send_chat_invalid_json_maps_to_invalid_response(self):
        with _LocalAIServer(lambda *_: (200, "<html>not json</html>", 0)) as srv:
            cfg = ai_client.AIConfig(
                enabled=True,
                base_url=srv.base_url,
                api_key="sk-1",
                model="deepseek-chat",
                timeout_sec=5,
            )
            with self.assertRaises(ai_client.AIError) as ctx:
                ai_client.send_chat(cfg, [], "hi")
            self.assertEqual(ctx.exception.kind, "invalid_response")

    def test_send_chat_timeout_maps_to_timeout(self):
        with _LocalAIServer(lambda *_: (200, {"choices": [{"message": {"content": "late"}}]}, 1.5)) as srv:
            cfg = ai_client.AIConfig(
                enabled=True,
                base_url=srv.base_url,
                api_key="sk-1",
                model="deepseek-chat",
                timeout_sec=1,
            )
            with self.assertRaises(ai_client.AIError) as ctx:
                ai_client.send_chat(cfg, [], "hi")
            self.assertEqual(ctx.exception.kind, "timeout")

    def test_send_chat_unreachable_port_maps_to_network(self):
        # Bind and immediately close to get a guaranteed unused local port.
        with _LocalAIServer(lambda *_: (200, {}, 0)) as srv:
            dead_url = srv.base_url
        cfg = ai_client.AIConfig(
            enabled=True,
            base_url=dead_url,
            api_key="sk-1",
            model="deepseek-chat",
            timeout_sec=5,
        )
        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.send_chat(cfg, [], "hi")
        self.assertEqual(ctx.exception.kind, "network")

    def test_send_chat_rejects_malformed_header_or_url_as_config_error(self):
        crlf_cfg = ai_client.AIConfig(
            enabled=True,
            base_url="http://127.0.0.1:9/v1",
            api_key="sk-bad\r\nX-Injected: 1",
            model="deepseek-chat",
            timeout_sec=2,
        )
        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.send_chat(crlf_cfg, [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

        bad_port_cfg = ai_client.AIConfig(
            enabled=True,
            base_url="http://127.0.0.1:notaport/v1",
            api_key="sk-1",
            model="deepseek-chat",
            timeout_sec=2,
        )
        with self.assertRaises(ai_client.AIError) as ctx:
            ai_client.send_chat(bad_port_cfg, [], "hi")
        self.assertEqual(ctx.exception.kind, "config")

    def test_send_chat_mid_response_http_exception_and_reset_map_to_network(self):
        def serve_once(raw_response: bytes):
            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]

            def worker():
                try:
                    conn, _ = listener.accept()
                    with conn:
                        conn.recv(4096)
                        conn.sendall(raw_response)
                finally:
                    listener.close()

            thread = threading.Thread(target=worker, daemon=True)
            thread.start()
            return f"http://127.0.0.1:{port}", thread

        # Truncated HTTP body triggers http.client.IncompleteRead; invalid status triggers BadStatusLine.
        for raw_payload in (
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 200\r\n\r\n{\"partial\":",
            b"NOT_AN_HTTP_RESPONSE\r\n\r\n",
        ):
            base_url, thread = serve_once(raw_payload)
            try:
                cfg = ai_client.AIConfig(
                    enabled=True,
                    base_url=base_url,
                    api_key="sk-1",
                    model="deepseek-chat",
                    timeout_sec=5,
                )
                with self.assertRaises(ai_client.AIError) as ctx:
                    ai_client.send_chat(cfg, [], "hi")
                self.assertEqual(ctx.exception.kind, "network")
            finally:
                thread.join(timeout=2)

        # Also cover ConnectionResetError raised mid-read from resp.read().
        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.read.side_effect = ConnectionResetError("connection dropped")
        cfg = ai_client.AIConfig(
            enabled=True,
            base_url="http://127.0.0.1:1/v1",
            api_key="sk-1",
            model="deepseek-chat",
            timeout_sec=5,
        )
        with mock.patch("urllib.request.urlopen", return_value=fake_resp):
            with self.assertRaises(ai_client.AIError) as ctx:
                ai_client.send_chat(cfg, [], "hi")
            self.assertEqual(ctx.exception.kind, "network")


if __name__ == "__main__":
    unittest.main()
