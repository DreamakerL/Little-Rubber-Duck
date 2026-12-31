"""本地配置读写：默认保存于 %APPDATA%\\DesktopRubberDuck\\settings.json（支持环境变量覆盖）。"""

import json
import os
from pathlib import Path

from ai_client import AIConfig
from wardrobe import DEFAULT_WARDROBE, WardrobeState

VALID_APPEARANCE_MODES = ("png", "gif")
VALID_INTERVALS = (20, 900, 1800, 3600)
VALID_LEFT_CLICK_ACTIONS = ("pet", "quack")
VALID_DOUBLE_CLICK_ACTIONS = ("chat", "repeat", "pet")


def default_settings_path() -> Path:
    """返回配置文件路径，优先使用 DUCK_SETTINGS_PATH 环境变量。"""
    override = os.environ.get("DUCK_SETTINGS_PATH", "").strip()
    if override:
        return Path(override)
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
        return base / "DesktopRubberDuck" / "settings.json"
    return Path.home() / ".config" / "DesktopRubberDuck" / "settings.json"


def default_settings() -> dict:
    """返回默认配置字典的全新副本。"""
    return {
        "skin": "classic",
        "wardrobe": DEFAULT_WARDROBE.to_dict(),
        "appearance_mode": "png",
        "interval": 1800,
        "dnd": False,
        "sound_enabled": True,
        "left_click_action": "pet",
        "double_click_action": "chat",
        "ai": AIConfig().to_dict(),
    }


def _normalize_settings(data: dict) -> dict:
    if "wardrobe" in data and data["wardrobe"] is not None:
        wardrobe_state = WardrobeState.from_dict(data["wardrobe"])
    elif "skin" in data:
        wardrobe_state = WardrobeState.from_preset(data["skin"])
    else:
        wardrobe_state = DEFAULT_WARDROBE

    raw_mode = data.get("appearance_mode")
    appearance_mode = raw_mode if isinstance(raw_mode, str) and raw_mode in VALID_APPEARANCE_MODES else "png"

    raw_interval = data.get("interval")
    interval = (
        raw_interval
        if isinstance(raw_interval, int) and not isinstance(raw_interval, bool) and raw_interval in VALID_INTERVALS
        else 1800
    )

    dnd = data.get("dnd") if isinstance(data.get("dnd"), bool) else False
    sound_enabled = data.get("sound_enabled") if isinstance(data.get("sound_enabled"), bool) else True
    left_click_action = data.get("left_click_action")
    if left_click_action not in VALID_LEFT_CLICK_ACTIONS:
        left_click_action = "pet"
    double_click_action = data.get("double_click_action")
    if double_click_action not in VALID_DOUBLE_CLICK_ACTIONS:
        double_click_action = "chat"

    return {
        "skin": wardrobe_state.matching_preset() or "classic",
        "wardrobe": wardrobe_state.to_dict(),
        "appearance_mode": appearance_mode,
        "interval": interval,
        "dnd": dnd,
        "sound_enabled": sound_enabled,
        "left_click_action": left_click_action,
        "double_click_action": double_click_action,
        "ai": AIConfig.from_dict(data.get("ai")).to_dict(),
    }


def load_settings(path: Path | None = None) -> dict:
    """读取并清洗配置；文件缺失、损坏或结构非法时安全返回默认值。"""
    target = Path(path) if path is not None else default_settings_path()
    try:
        raw_text = target.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError):
        return default_settings()
    if not isinstance(data, dict):
        return default_settings()
    return _normalize_settings(data)


def save_settings(data: dict, path: Path | None = None) -> Path:
    """以 UTF-8 JSON 原子写入配置文件（先写同目录 .tmp 再 os.replace）。"""
    target = Path(path) if path is not None else default_settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f"{target.name}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    try:
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return target
