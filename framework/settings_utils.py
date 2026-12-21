"""
Functions that read settings from .env with validation and clear messages.
Used by init_all_settings and by the logger (which is set up before INIT).
"""
import os
from pathlib import Path

# Project root folder (where main.py lives). Relative paths in .env are resolved
# from it, not from the current folder: a scheduler (e.g. Task Scheduler) may
# start the robot with the current folder set to C:\Windows\System32.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Example value from .env.example: if it is still in .env, the setting was not filled in.
_PLACEHOLDER_PREFIX = "INSERT_HERE"


def env_get(name: str) -> str | None:
    """Reads the environment variable. Empty or example values count as not set."""
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    if not value or value.upper().startswith(_PLACEHOLDER_PREFIX):
        return None
    return value


def env_required(name: str) -> str:
    """Required setting: fails with a clear message if it is not in .env."""
    value = env_get(name)
    if value is None:
        raise ValueError(f"Required setting '{name}' is not set in .env.")
    return value


def env_optional(name: str, default: str | None = None) -> str | None:
    value = env_get(name)
    return default if value is None else value


def env_int(name: str, default: int, minimum: int) -> int:
    """Optional whole number, with a default and a minimum value."""
    raw = env_get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(
            f"Setting '{name}' must be a whole number (current value: '{raw}')."
        ) from None
    if value < minimum:
        raise ValueError(f"Setting '{name}' must be at least {minimum} (current value: {value}).")
    return value


def env_float(name: str, default: float, minimum: float) -> float:
    """Optional decimal number, with a default and a minimum value."""
    raw = env_get(name)
    if raw is None:
        return default
    try:
        value = float(raw.replace(",", "."))
    except ValueError:
        raise ValueError(
            f"Setting '{name}' must be a number (current value: '{raw}')."
        ) from None
    if value < minimum:
        raise ValueError(f"Setting '{name}' must be at least {minimum} (current value: {value}).")
    return value


def env_bool(name: str, default: bool) -> bool:
    """Optional true/false: accepts true/false, 1/0, yes/no."""
    raw = env_get(name)
    if raw is None:
        return default
    value = raw.lower()
    if value in ("true", "1", "yes", "y"):
        return True
    if value in ("false", "0", "no", "n"):
        return False
    raise ValueError(f"Setting '{name}' must be true or false (current value: '{raw}').")


def resolve_path(value: str) -> Path:
    """Path from .env: absolute as is; relative, from the project root."""
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
