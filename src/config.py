import json
import os
import tempfile
from paths import config_file_path

DEFAULT_CONFIG = {
    "idioma": "EN",
    "bth_day": "",
    "bth_month": "",
    "topmost": False
}

VALID_LANGUAGES = {"EN", "ES", "KO"}


def _sanitize_int_field(value, min_val: int, max_val: int) -> str:
    if isinstance(value, bool):
        return ""
    if isinstance(value, int):
        num = value
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped.isdigit():
            return ""
        num = int(stripped)
    else:
        return ""

    if min_val <= num <= max_val:
        return str(num).zfill(2)
    return ""


def _sanitize_config(data) -> dict:
    sanitized = DEFAULT_CONFIG.copy()
    if not isinstance(data, dict):
        return sanitized

    lang = data.get("idioma")
    if isinstance(lang, str):
        lang_norm = lang.strip().upper()
        if lang_norm in VALID_LANGUAGES:
            sanitized["idioma"] = lang_norm

    sanitized["bth_day"] = _sanitize_int_field(data.get("bth_day", ""), 1, 31)
    sanitized["bth_month"] = _sanitize_int_field(data.get("bth_month", ""), 1, 12)

    topmost = data.get("topmost")
    if isinstance(topmost, bool):
        sanitized["topmost"] = topmost

    return sanitized


def load_config() -> dict:
    if not os.path.exists(config_file_path):
        return DEFAULT_CONFIG.copy()
    try:
        with open(config_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return _sanitize_config(data)
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(config_data: dict) -> bool:
    tmp_path = None
    try:
        config_dir = os.path.dirname(config_file_path)
        os.makedirs(config_dir, exist_ok=True)
        sanitized = _sanitize_config(config_data)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=config_dir,
            prefix=".config_",
            suffix=".tmp",
            delete=False,
        ) as f:
            tmp_path = f.name
            json.dump(sanitized, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, config_file_path)
        return True
    except Exception as e:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        print(f"Error saving configuration: {e}")
        return False


def update_config_value(key: str, value) -> bool:
    config = load_config()
    config[key] = value
    return save_config(config)


def get_config_value(key: str, default=None):
    config = load_config()
    return config.get(key, default)
