from pathlib import Path


def ensure_absolute_path(path: str) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        raise ValueError(f"Path must be absolute: {path}")
    return candidate


def ensure_directory_path(path: str) -> Path:
    candidate = ensure_absolute_path(path)

    if not candidate.exists():
        raise ValueError(f"Directory does not exist: {path}")
    if not candidate.is_dir():
        raise ValueError(f"Path exists but is not a directory: {path}")

    return candidate


def ensure_existing_path(path: str) -> Path:
    candidate = ensure_absolute_path(path)

    if not candidate.exists():
        raise ValueError(f"Path does not exist: {path}")

    return candidate


def ensure_existing_file_path(path: str) -> Path:
    candidate = ensure_absolute_path(path)

    if not candidate.exists():
        raise ValueError(f"File does not exist: {path}")
    if not candidate.is_file():
        raise ValueError(f"Path exists but is not a file: {path}")

    return candidate


def truncate_text(text: str, max_chars: int) -> tuple[str, bool]:
    if len(text) <= max_chars:
        return text, False

    truncated_chars = len(text) - max_chars
    return f"{text[:max_chars]}\n... [truncated {truncated_chars} chars]", True
