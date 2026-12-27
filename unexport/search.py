"""Search converted Markdown files for a literal, case-insensitive string."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

SNIPPET_LENGTH = 120


@dataclass
class Hit:
    path: str
    line: int
    snippet: str


@dataclass
class FileMatches:
    path: str
    title: str | None
    hits: list[Hit] = field(default_factory=list)


def _title_of(lines: list[str]) -> str | None:
    for line in lines:
        if line.startswith("# "):
            title = line[2:].strip()
            if title:
                return title
    return None


def _snippet(line: str, needle: str) -> str:
    text = line.strip()
    if len(text) <= SNIPPET_LENGTH:
        return text
    index = text.lower().find(needle)
    start = max(0, index - 40) if index >= 0 else 0
    end = min(len(text), start + SNIPPET_LENGTH)
    start = max(0, end - SNIPPET_LENGTH)
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{text[start:end]}{suffix}"


def search_folder(folder: Path, query: str) -> list[FileMatches]:
    """Return matching files under ``folder`` in path order.

    Matching is a case-insensitive literal substring search. The generated
    ``README.md`` index at the root of the output folder is skipped.
    """
    folder = Path(folder)
    needle = query.lower()
    readme = (folder / "README.md").resolve()
    results: list[FileMatches] = []

    for file_path in sorted(folder.rglob("*.md")):
        if not file_path.is_file() or file_path.resolve() == readme:
            continue
        relative = file_path.relative_to(folder).as_posix()
        text = file_path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        hits: list[Hit] = []
        for number, line in enumerate(lines, 1):
            if needle in line.lower():
                hits.append(Hit(relative, number, _snippet(line, needle)))
        if hits:
            results.append(FileMatches(relative, _title_of(lines), hits))

    return results


def render_matches(matches: list[FileMatches]) -> str:
    lines: list[str] = []
    total = 0
    for match in matches:
        header = f"{match.path} — {match.title}" if match.title else match.path
        lines.append(header)
        for hit in match.hits:
            lines.append(f"  {hit.path}:{hit.line}: {hit.snippet}")
            total += 1
    hit_word = "hit" if total == 1 else "hits"
    file_word = "file" if len(matches) == 1 else "files"
    lines.append(f"{total} {hit_word} in {len(matches)} {file_word}")
    return "\n".join(lines)
