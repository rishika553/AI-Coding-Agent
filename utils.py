from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


IGNORED_DIRS = {".git", "node_modules", "build", "dist", "coverage"}


def configure_logging(level: str | None = None) -> None:
    """Configure structured-enough console logging for the agent."""

    logging.basicConfig(
        level=getattr(logging, (level or os.getenv("LOG_LEVEL", "INFO")).upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def is_ignored_path(path: Path) -> bool:
    return any(part in IGNORED_DIRS for part in path.parts)


def read_text(path: Path, *, max_bytes: int = 2_000_000) -> str:
    if not path.exists() or path.is_dir():
        return ""
    data = path.read_bytes()
    if len(data) > max_bytes:
        data = data[:max_bytes]
    return data.decode("utf-8", errors="replace")


def load_json(path: Path) -> dict[str, Any]:
    text = read_text(path)
    if not text.strip():
        return {}
    try:
        payload = json.loads(text)
        return payload if isinstance(payload, dict) else {}
    except json.JSONDecodeError:
        return {}


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def normalize_tags(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        candidates = value.split(",")
    elif isinstance(value, Iterable):
        candidates = list(value)
    else:
        return []
    tags: list[str] = []
    for candidate in candidates:
        text = str(candidate).strip()
        if text and text not in tags:
            tags.append(text)
    return tags


@dataclass(slots=True)
class FileInfo:
    path: Path
    size: int
    kind: str


@dataclass(slots=True)
class RepoSnapshot:
    root: Path
    files: list[FileInfo] = field(default_factory=list)
    readme_path: Path | None = None
    readme_text: str = ""
    package_json_path: Path | None = None
    package_json: dict[str, Any] = field(default_factory=dict)
    tree_text: str = ""


@dataclass(slots=True)
class RepoAnalysis:
    root: Path
    framework: str = "unknown"
    database: str = "unknown"
    architecture: str = "unknown"
    api_structure: list[str] = field(default_factory=list)
    relevant_files: dict[str, list[Path]] = field(default_factory=dict)
    opportunities: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class PlanStep:
    step: str


@dataclass(slots=True)
class SelectionResult:
    files: list[Path] = field(default_factory=list)
    reasons: dict[Path, str] = field(default_factory=dict)


@dataclass(slots=True)
class ModificationResult:
    changed_files: list[Path] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)

