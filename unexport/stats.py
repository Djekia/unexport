"""Summarise an output folder produced by ``unexport convert``."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

MANIFEST_NAME = "manifest.jsonl"


class ManifestError(Exception):
    """Raised when an output folder has no usable manifest."""


@dataclass
class SourceStats:
    source: str
    kinds: Counter[str]
    earliest: str | None
    latest: str | None

    @property
    def total(self) -> int:
        return sum(self.kinds.values())


def read_manifest(outdir: Path) -> list[dict]:
    outdir = Path(outdir)
    if not outdir.is_dir():
        raise ManifestError(f"Not found: {outdir}")
    manifest = outdir / MANIFEST_NAME
    if not manifest.is_file():
        raise ManifestError(
            f"No {MANIFEST_NAME} in {outdir}. Run `unexport convert` first."
        )
    rows: list[dict] = []
    for lineno, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ManifestError(f"{manifest}:{lineno}: invalid JSON ({exc.msg})") from exc
        if not isinstance(row, dict):
            raise ManifestError(f"{manifest}:{lineno}: expected a JSON object")
        rows.append(row)
    return rows


def _date_part(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value:
        return None
    return value[:10]


def collect_stats(rows: list[dict]) -> list[SourceStats]:
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        source = row.get("source")
        if not isinstance(source, str) or not source:
            source = "unknown"
        grouped.setdefault(source, []).append(row)

    stats: list[SourceStats] = []
    for source in sorted(grouped):
        source_rows = grouped[source]
        kinds: Counter[str] = Counter()
        dates: list[str] = []
        for row in source_rows:
            kind = row.get("kind")
            kinds[kind if isinstance(kind, str) and kind else "item"] += 1
            date = _date_part(row.get("created_at"))
            if date:
                dates.append(date)
        stats.append(
            SourceStats(
                source=source,
                kinds=kinds,
                earliest=min(dates) if dates else None,
                latest=max(dates) if dates else None,
            )
        )
    return stats


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    value = float(size)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}"
    return f"{value:.1f} TB"


def _kind_summary(kinds: Counter[str]) -> str:
    parts = []
    for kind, count in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0])):
        suffix = "" if count == 1 else "s"
        parts.append(f"{count} {kind}{suffix}")
    return ", ".join(parts)


def folder_size(outdir: Path) -> int:
    return sum(path.stat().st_size for path in Path(outdir).rglob("*") if path.is_file())


def render_stats(outdir: Path, rows: list[dict]) -> str:
    stats = collect_stats(rows)
    labels = [_kind_summary(item.kinds) for item in stats]
    label_width = max((len(label) for label in labels), default=0)
    source_width = max((len(item.source) for item in stats), default=0)

    lines = []
    for item, label in zip(stats, labels):
        line = f"{item.source:<{source_width}}  {label:<{label_width}}"
        if item.earliest and item.latest:
            line += f"  {item.earliest} -> {item.latest}"
        lines.append(line.rstrip())

    total = sum(item.total for item in stats)
    noun = "item" if total == 1 else "items"
    lines.append(f"total: {total} {noun}, {format_size(folder_size(outdir))}")
    return "\n".join(lines)
