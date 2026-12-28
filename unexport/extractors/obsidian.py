from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from ..core import register
from ..models import Item
from .base import read_text

_WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")


def _scalar(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def _split_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Split an optional YAML frontmatter block from the Markdown body."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text.strip()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return {}, text.strip()

    meta: dict[str, object] = {}
    key = ""
    for raw in lines[1:end]:
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.lstrip()
        if line[:1] in (" ", "\t") and stripped.startswith("- ") and key:
            items = meta.get(key)
            if not isinstance(items, list):
                items = []
            items.append(_scalar(stripped[2:]))
            meta[key] = items
            continue
        if ":" not in line:
            continue
        name, _, value = line.partition(":")
        name = name.strip()
        if not name:
            continue
        key = name
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            meta[key] = [_scalar(part) for part in inner.split(",") if part.strip()] if inner else []
        else:
            meta[key] = _scalar(value)
    return meta, "\n".join(lines[end + 1:]).strip()


def _skip(relative: Path) -> bool:
    return any(part.startswith(".") or part.lower() in ("templates", "_templates") for part in relative.parts)


def _title(meta: dict[str, object], body: str, stem: str) -> str:
    front = meta.get("title")
    if isinstance(front, str) and front.strip():
        return front.strip()
    for line in body.splitlines():
        if line.startswith("# ") and line[2:].strip():
            return line[2:].strip()
    return stem


def _created_at(meta: dict[str, object], path: Path) -> str | None:
    for key in ("created", "created_at", "date"):
        value = meta.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except OSError:
        return None


@register
class ObsidianExtractor:
    name = "obsidian"
    description = "Obsidian vault notes (.md files with optional YAML frontmatter)"
    homepage = "https://obsidian.md/"
    how_to_export = (
        "Point unexport at your vault folder. Notes are the `.md` files; YAML frontmatter "
        "is copied into metadata. `.obsidian/` and `Templates/` folders are skipped."
    )

    @classmethod
    def detect(cls, path: Path) -> bool:
        if not path.is_dir() or not (path / ".obsidian").is_dir():
            return False
        return any(
            not _skip(rel) and rel.suffix.lower() == ".md"
            for rel in (p.relative_to(path) for p in path.rglob("*.md"))
        )

    @classmethod
    def extract(cls, path: Path) -> Iterator[Item]:
        for file in sorted(path.rglob("*.md")):
            relative = file.relative_to(path)
            if _skip(relative):
                continue
            meta, body = _split_frontmatter(read_text(file))
            if not body:
                continue
            links: list[str] = []
            for target in _WIKILINK.findall(body):
                name = target.strip()
                if name and name not in links:
                    links.append(name)
            metadata = dict(meta)
            metadata["path"] = relative.as_posix()
            metadata["wikilinks"] = links
            yield Item(
                source=cls.name,
                kind="note",
                title=_title(meta, body, file.stem),
                body=body,
                created_at=_created_at(meta, file),
                metadata=metadata,
                item_id=relative.with_suffix("").as_posix(),
            )
