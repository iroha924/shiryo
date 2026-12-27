"""User defaults and self-contained theme assets."""
import json
from pathlib import Path

from core.model import DEFAULT_FONT, THEMES, font_name, require
from core.fonts import resolve
from core.storage import write_complete


def settings(decode, choice=None, font=None):
    path = Path.home() / ".config/shiryo/settings.json"
    require(not path.is_symlink(), f"settings must be a regular file: {path}")
    try:
        if not path.is_file() and path.exists():
            raise ValueError(f"expected a settings file: {path}")
        data = decode(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"invalid settings in {path}: {error}") from error
    except FileNotFoundError:
        data = {"version": 2, "theme": "classic", "font": DEFAULT_FONT}
    require(type(data.get("version")) is int, f"invalid settings version in {path}")
    if data["version"] == 1:
        require(set(data) == {"version", "theme"} and data["theme"] == "classic",
                f"invalid v1 settings in {path}")
        data = {"version": 2, "theme": "classic", "font": DEFAULT_FONT}
    require(set(data) == {"version", "theme", "font"} and data["version"] == 2
            and data["theme"] in THEMES, f"invalid settings in {path}")
    font_name(data["font"])
    if font is not None:
        resolve(font)
        data["font"] = font
    if choice is not None:
        require(choice in THEMES, "invalid theme")
        data["theme"] = choice
    if choice is not None or font is not None:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        write_complete(path, (json.dumps(data, indent=2) + "\n").encode(), overwrite=True)
    return data
