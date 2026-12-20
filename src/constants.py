import os
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv

T = TypeVar("T")


def get_env(key: str, default: T) -> str | T:
    """
    Return an environment variable or a default value.
    """
    return os.getenv(key, default)


_TRUE = {"1", "true", "yes", "on", "y", "t"}
_FALSE = {"0", "false", "no", "off", "n", "f", ""}


def get_bool(key: str, default: bool) -> bool:
    """Read a boolean environment variable.

    ``os.getenv`` always returns a string, and every non-empty string is
    truthy -- so ``LOG_CONSOLE="False"`` used to enable console logging.
    This parses the usual spellings instead, falling back to *default*.
    """
    raw = os.getenv(key)

    if raw is None:
        return default

    value = raw.strip().lower()

    if value in _TRUE:
        return True
    if value in _FALSE:
        return False

    return default


def get_int(key: str, default: int) -> int:
    """Read an integer environment variable, falling back to *default*."""
    raw = os.getenv(key)

    if raw is None:
        return default

    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


def get_env_keys(env_file: str | Path = ".env") -> dict[str, str]:
    """
    Load a .env file (if it exists) and return all environment variables.

    Args:
        env_file: Path to the .env file.

    Returns:
        Dictionary of environment variable names and values.
    """
    env_path = Path(env_file)

    if env_path.exists():
        load_dotenv(env_path, override=False)

    return dict(os.environ)


def path(p: str | Path) -> Path:
    """Helper Path function to expand all '~' string paths to full."""
    return Path(p).expanduser()


ENV_PATH = path("~/arc/.env")


def _load_env_files() -> None:
    """Load ``~/arc/.env`` and then a project-local ``.env``.

    The doctor command repairs ``~/arc/.env``, but this module previously
    loaded only ``./.env`` relative to the working directory -- so the file
    doctor wrote was never actually read. Real environment variables keep
    precedence (``override=False``).
    """
    candidates = [ENV_PATH]

    local = Path(".env")
    if local.exists() and local.resolve() != ENV_PATH.resolve():
        candidates.append(local)

    for candidate in candidates:
        if candidate.exists():
            load_dotenv(candidate, override=False)


_load_env_files()

DEFAULT_DOT_ENV = {
    "ARC_DIR": "~/arc",
    "AGENT_WORKSPACE": "~/arc/workspace",
    "LLM_MODEL_STORE": "~/arc/models",
    # ---
    "HF_TOKEN": "YOUR-HUGGINGFACE-TOKEN-OPTIONAL",
    # ---
    "LOG_LEVEL": "INFO",
    "LOG_FILE": "~/arc/workspace/agent.log",
    "LOG_CONSOLE": True,
    "LOG_JSON": False,
    "LOG_ROTATE": True,
    "LOG_MAX_BYTES": 10485760,
    "LOG_BACKUP_COUNT": 2,
    # ---
    "SANDBOX_ALLOW": "READ,WRITE,EXECUTE,NETWORK",
    "SANDBOX_CONFIRM": "DELETE,SYSTEM,INSTALL",
    # ---
    "EXTRACTOR_INPUT_TOKEN_THRESHOLD": 150,
}

_DEV = DEFAULT_DOT_ENV

# Project Directories
ARC_DIR = path(get_env("ARC_DIR", _DEV["ARC_DIR"]))  # pyright: ignore[reportArgumentType]
AGENT_WORKSPACE = path(get_env("AGENT_WORKSPACE", _DEV["AGENT_WORKSPACE"]))  # pyright: ignore[reportArgumentType]

# LLM Model Management
LLM_MODEL_STORE = path(get_env("LLM_MODEL_STORE", _DEV["LLM_MODEL_STORE"]))  # pyright: ignore[reportArgumentType]
HF_TOKEN = get_env("HF_TOKEN", None)


# Logging
LOG_LEVEL = get_env("LOG_LEVEL", _DEV["LOG_LEVEL"])
LOG_FILE = path(get_env("LOG_FILE", _DEV["LOG_FILE"]))  # pyright: ignore[reportArgumentType]
LOG_CONSOLE = get_bool("LOG_CONSOLE", bool(_DEV["LOG_CONSOLE"]))
LOG_JSON = get_bool("LOG_JSON", bool(_DEV["LOG_JSON"]))
LOG_ROTATE = get_bool("LOG_ROTATE", bool(_DEV["LOG_ROTATE"]))
LOG_MAX_BYTES = get_int("LOG_MAX_BYTES", int(_DEV["LOG_MAX_BYTES"]))
LOG_BACKUP_COUNT = get_int("LOG_BACKUP_COUNT", int(_DEV["LOG_BACKUP_COUNT"]))


# Permissions
SANDBOX_ALLOW = get_env("SANDBOX_ALLOW", _DEV["SANDBOX_ALLOW"])
SANDBOX_CONFIRM = get_env("SANDBOX_CONFIRM", _DEV["SANDBOX_CONFIRM"])

# Agent Runtime
EXTRACTOR_INPUT_TOKEN_THRESHOLD = get_int(
    "EXTRACTOR_INPUT_TOKEN_THRESHOLD", int(_DEV["EXTRACTOR_INPUT_TOKEN_THRESHOLD"])
)


def workspace_path(_path: str | None = None) -> Path:
    """Return the agent workspace directory.

    When *_path* is given it is resolved inside the workspace and rejected if
    it escapes it. The original version tested the module-level ``path``
    function for truthiness instead of ``_path``, so a sub-path was always
    resolved (``Path(None)``) and the escape guard never ran.
    """

    _w_space = Path(AGENT_WORKSPACE).expanduser().resolve()
    _w_space.mkdir(parents=True, exist_ok=True)

    if _path is None:
        return _w_space

    full = (_w_space / Path(_path).expanduser()).resolve()

    if not full.is_relative_to(_w_space):
        raise ValueError(f"Path escape blocked: {_path!r} escapes {_w_space}")

    return full


# Backwards-compatible alias for the historical misspelling.
workspcae_path = workspace_path
