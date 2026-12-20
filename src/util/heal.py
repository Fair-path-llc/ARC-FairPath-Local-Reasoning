"""Helpers for inspecting and repairing the ARC ``.env`` file.

The previous implementation decided whether a line was "known" with a
substring test (``key in line``), so ``LOG_LEVEL_EXTRA=1`` matched
``LOG_LEVEL`` and any comment mentioning a key counted as present. Parsing is
now exact: a line is ``KEY``/``VALUE`` only when it splits on the first ``=``.
"""

from collections.abc import Iterable

from src.constants import DEFAULT_DOT_ENV, ENV_PATH


def ensure_dot_env() -> bool:
    """Return True when the ARC ``.env`` file exists."""
    return ENV_PATH.exists()


def parse_env_line(line: str) -> tuple[str, str] | None:
    """Parse one ``KEY=value`` line.

    Returns ``None`` for blank lines, comments, and anything without ``=``.
    Quotes around the value are stripped.
    """
    stripped = line.strip()

    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return None

    key, _, value = stripped.partition("=")
    key = key.strip()

    if not key:
        return None

    return key, value.strip().strip('"').strip("'")


def find_key(text: str, keys: Iterable[str]) -> str | None:
    """Return the key declared by *text*, if it is one of *keys*.

    Exact match only -- see the module docstring for why substring matching
    was a bug.
    """
    parsed = parse_env_line(text)

    if parsed is None:
        return None

    key = parsed[0]
    return key if key in keys else None


def check_missing_dot_env_entrys() -> tuple[list[str], list[str]]:
    """Compare the current ``.env`` against :data:`DEFAULT_DOT_ENV`.

    :returns: ``(wrong, missing)`` where *wrong* holds lines whose key is
        unknown and *missing* holds default keys absent from the file. Both
        are always lists, so callers no longer have to handle ``None``.
    """
    wrong: list[str] = []
    present: set[str] = set()

    expected = DEFAULT_DOT_ENV.keys()

    with ENV_PATH.open(encoding="utf-8") as handle:
        for line in handle:
            parsed = parse_env_line(line)

            if parsed is None:
                # Blank lines and comments are neither right nor wrong.
                continue

            key = parsed[0]

            if key in expected:
                present.add(key)
            else:
                wrong.append(line.strip())

    missing = [key for key in expected if key not in present]

    return wrong, missing


def repair_dot_env(missing: list[str], wrong: list[str]) -> None:
    """Drop *wrong* keys from ``.env`` and append *missing* ones with defaults."""
    if not ENV_PATH.exists():
        ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
        ENV_PATH.write_text("", encoding="utf-8")

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines()

    drop = set(wrong)
    kept = [line for line in lines if line.strip() not in drop]

    existing = {
        parsed[0] for parsed in (parse_env_line(line) for line in kept) if parsed
    }

    for key in missing:
        if key in existing:
            continue

        default_value = DEFAULT_DOT_ENV.get(key, "")
        kept.append(f'{key}="{default_value}"')

    ENV_PATH.write_text("\n".join(kept) + "\n", encoding="utf-8")
