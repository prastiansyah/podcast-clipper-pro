"""
Config Manager - Simpan/load settings (API key, preferences)
"""
import json
from pathlib import Path

CONFIG_FILE = Path.home() / ".podcast_clipper_config.json"

DEFAULTS = {
    "ai_mode": False,
    "api_key": "",
    "api_provider": "anthropic",  # anthropic | openai
    "audio_analysis": True,
    "auto_reframe": False,
    "burn_subtitles": False,
    "generate_thumbnail": True,
    "ai_hook_rewriter": False,
    "ai_scoring_boost": False,
    "whisper_model": "base",
    "language": "id",
    "min_clip_duration": 20,
    "max_clip_duration": 90,
    "max_clips": 5,
    "mode": "normal",
}

def load() -> dict:
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg = DEFAULTS.copy()
            cfg.update(saved)
            return cfg
        except:
            pass
    return DEFAULTS.copy()

def save(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except:
        pass