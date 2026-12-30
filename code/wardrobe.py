"""共享衣橱数据模型：3 种鸭色与 4 层自由混搭装扮定义。"""

from dataclasses import dataclass
import random

# ---------------------------------------------------------------------------
# 一、衣橱槽位与预设映射
# ---------------------------------------------------------------------------

COATS = {
    "yellow": "经典明黄",
    "white": "软萌奶白",
    "black": "星空夜黑",
}

HEADWEARS = {
    "none": "无头饰",
    "crown": "金色小皇冠",
    "beanie": "暖冬毛线帽",
    "sprout": "呆萌小草芽",
    "halo": "天使小光环",
}

FACEWEARS = {
    "none": "无脸饰",
    "sunglasses": "酷炫黑墨镜",
    "glasses": "学霸圆框眼镜",
    "pixel_shades": "像素墨镜",
    "blush": "元气腮红",
}

NECKWEARS = {
    "none": "无服饰",
    "scarf": "温暖红围巾",
    "bowtie": "绅士蝴蝶结",
    "tie": "早八小领带",
    "bell": "金色小铃铛",
}

OPAQUE_FACEWEARS = ("sunglasses", "pixel_shades")

PRESET_WARDROBES = {
    "classic": {"coat": "yellow", "headwear": "none", "facewear": "none", "neckwear": "none"},
    "sunglasses": {"coat": "yellow", "headwear": "none", "facewear": "sunglasses", "neckwear": "none"},
    "crown": {"coat": "yellow", "headwear": "crown", "facewear": "none", "neckwear": "none"},
    "scarf": {"coat": "yellow", "headwear": "none", "facewear": "none", "neckwear": "scarf"},
    "midnight": {"coat": "black", "headwear": "none", "facewear": "sunglasses", "neckwear": "scarf"},
}


# ---------------------------------------------------------------------------
# 二、装扮状态与辅助函数
# ---------------------------------------------------------------------------


def _pick_valid(value, options, default):
    if isinstance(value, str) and value in options:
        return value
    return default


@dataclass(frozen=True)
class WardrobeState:
    """描述小黄鸭当前穿戴的 4 层装扮组合。"""

    coat: str = "yellow"
    headwear: str = "none"
    facewear: str = "none"
    neckwear: str = "none"

    def to_dict(self) -> dict:
        return {
            "coat": self.coat,
            "headwear": self.headwear,
            "facewear": self.facewear,
            "neckwear": self.neckwear,
        }

    @classmethod
    def from_dict(cls, data) -> "WardrobeState":
        if not isinstance(data, dict):
            return cls()
        return cls(
            coat=_pick_valid(data.get("coat"), COATS, "yellow"),
            headwear=_pick_valid(data.get("headwear"), HEADWEARS, "none"),
            facewear=_pick_valid(data.get("facewear"), FACEWEARS, "none"),
            neckwear=_pick_valid(data.get("neckwear"), NECKWEARS, "none"),
        )

    @classmethod
    def from_preset(cls, preset_key: str) -> "WardrobeState":
        if isinstance(preset_key, str) and preset_key in PRESET_WARDROBES:
            return cls.from_dict(PRESET_WARDROBES[preset_key])
        return cls.from_dict(PRESET_WARDROBES["classic"])

    def matching_preset(self) -> str | None:
        current = self.to_dict()
        for key, preset in PRESET_WARDROBES.items():
            if current == preset:
                return key
        return None

    def visible_facewear(self, is_happy: bool) -> str:
        # 开心眨眼/爱心眼状态下隐藏不透明墨镜，避免遮挡表情
        if is_happy and self.facewear in OPAQUE_FACEWEARS:
            return "none"
        return self.facewear


DEFAULT_WARDROBE = WardrobeState()


def random_wardrobe(rng=None) -> WardrobeState:
    """随机生成一套合法的四层装扮组合。"""
    picker = rng if rng is not None else random
    return WardrobeState(
        coat=picker.choice(tuple(COATS.keys())),
        headwear=picker.choice(tuple(HEADWEARS.keys())),
        facewear=picker.choice(tuple(FACEWEARS.keys())),
        neckwear=picker.choice(tuple(NECKWEARS.keys())),
    )
