"""Export offline dialogue corpus and wardrobe definitions to mobile/www/data/corpus.json."""
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CODE_DIR = REPO_ROOT / "code"
OUT_PATH = REPO_ROOT / "mobile" / "www" / "data" / "corpus.json"

if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import duck_brain  # noqa: E402
import wardrobe  # noqa: E402


def build_corpus_payload() -> dict:
    """Build JSON-serializable corpus payload directly from Python sources of truth."""
    return {
        "skins": dict(duck_brain.SKINS),
        "intervals": {str(k): v for k, v in duck_brain.INTERVALS.items()},
        "pet_responses": list(duck_brain.PET_RESPONSES),
        "stuck_keywords": list(duck_brain.STUCK_KEYWORDS),
        "empathy_prefixes": list(duck_brain.EMPATHY_PREFIXES),
        "debug_steps": list(duck_brain.DEBUG_STEPS),
        "debug_loop": list(duck_brain.DEBUG_LOOP),
        "aha_celebrations": list(duck_brain.AHA_CELEBRATIONS),
        "chat_intents": [
            {"keywords": list(keywords), "replies": list(replies)}
            for keywords, replies in duck_brain.CHAT_INTENTS
        ],
        "fallback_replies": list(duck_brain.FALLBACK_REPLIES),
        "period_topics": {k: list(v) for k, v in duck_brain.PERIOD_TOPICS.items()},
        "rest_care": list(duck_brain.REST_CARE),
        "wardrobe": {
            "coats": dict(wardrobe.COATS),
            "headwears": dict(wardrobe.HEADWEARS),
            "facewears": dict(wardrobe.FACEWEARS),
            "neckwears": dict(wardrobe.NECKWEARS),
            "opaque_facewears": list(wardrobe.OPAQUE_FACEWEARS),
            "presets": {k: dict(v) for k, v in wardrobe.PRESET_WARDROBES.items()},
        },
    }


def main():
    payload = build_corpus_payload()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    intent_replies = sum(len(item["replies"]) for item in payload["chat_intents"])
    print(
        f"Exported {OUT_PATH} "
        f"({OUT_PATH.stat().st_size:,} bytes; "
        f"{len(payload['chat_intents'])} intents / {intent_replies} intent replies, "
        f"{len(payload['pet_responses'])} pet responses)"
    )


if __name__ == "__main__":
    main()
