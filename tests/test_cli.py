import json
import json
from pathlib import Path

from unexport.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_list(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert "whatsapp" in out and "chatgpt" in out


def test_detect_command(capsys):
    assert main(["detect", str(FIXTURES / "chatgpt")]) == 0
    assert "chatgpt" in capsys.readouterr().out


def test_convert_command(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out)]) == 0
    assert list((out / "whatsapp").glob("*.md"))
    assert (out / "README.md").exists()
    assert (out / "manifest.jsonl").exists()
    assert "Wrote 1 files" in capsys.readouterr().out


def test_convert_dry_run(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "telegram"), "-o", str(out), "--dry-run"]) == 0
    assert not out.exists()
    assert "1 items would be written" in capsys.readouterr().out


def test_anonymize_command(tmp_path, capsys):
    src = tmp_path / "note.txt"
    src.write_text("contact: bob@example.com", encoding="utf-8")
    dst = tmp_path / "clean.txt"
    assert main(["anonymize", str(src), "-o", str(dst)]) == 0
    assert "bob@example.com" not in dst.read_text(encoding="utf-8")


def write_manifest(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row) for row in rows]
    (folder / "manifest.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_stats_command(tmp_path, capsys):
    out = tmp_path / "out"
    write_manifest(
        out,
        [
            {"path": "whatsapp/a.md", "source": "whatsapp", "kind": "conversation", "created_at": "2024-01-02T10:00:00Z"},
            {"path": "whatsapp/b.md", "source": "whatsapp", "kind": "conversation", "created_at": "2024-11-30T09:30:00Z"},
            {"path": "chatgpt/c.md", "source": "chatgpt", "kind": "conversation", "created_at": "2023-11-14T08:00:00Z"},
            {"path": "chatgpt/d.md", "source": "chatgpt", "kind": "message", "created_at": "2023-11-15T08:00:00Z"},
        ],
    )
    (out / "whatsapp").mkdir()
    (out / "whatsapp" / "a.md").write_bytes(b"x" * 2048)

    assert main(["stats", str(out)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["chatgpt", "1", "conversation,", "1", "message", "2023-11-14", "->", "2023-11-15"]
    assert lines[1].split() == ["whatsapp", "2", "conversations", "2024-01-02", "->", "2024-11-30"]
    assert lines[2].startswith("total: 4 items, ")
    assert lines[2].endswith("KB")


def test_stats_uses_default_output_folder(tmp_path, monkeypatch, capsys):
    write_manifest(
        tmp_path / "unexported",
        [{"path": "notes/a.md", "source": "notes", "kind": "note", "created_at": None}],
    )
    monkeypatch.chdir(tmp_path)
    assert main(["stats"]) == 0
    out = capsys.readouterr().out
    assert "notes" in out
    assert "1 note" in out
    assert "total: 1 item, " in out
    assert "->" not in out


def test_stats_after_convert(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out)]) == 0
    capsys.readouterr()
    assert main(["stats", str(out)]) == 0
    text = capsys.readouterr().out
    assert "whatsapp" in text
    assert "total: 1 item, " in text


def test_stats_handles_empty_manifest(tmp_path, capsys):
    write_manifest(tmp_path / "out", [])
    assert main(["stats", str(tmp_path / "out")]) == 0
    assert capsys.readouterr().out.startswith("total: 0 items, ")


def test_stats_reports_missing_folder(tmp_path, capsys):
    assert main(["stats", str(tmp_path / "missing")]) == 1
    err = capsys.readouterr().err
    assert "Not found" in err
    assert "missing" in err


def test_stats_reports_missing_manifest(tmp_path, capsys):
    folder = tmp_path / "out"
    folder.mkdir()
    assert main(["stats", str(folder)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl" in err
    assert "unexport convert" in err


def test_stats_reports_invalid_manifest(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.jsonl").write_text('{"source": "notes"}\nnot json\n', encoding="utf-8")
    assert main(["stats", str(out)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl:2" in err
    assert "invalid JSON" in err


def test_stats_rejects_non_object_manifest_line(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.jsonl").write_text('["not", "an", "object"]\n', encoding="utf-8")
    assert main(["stats", str(out)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl:1" in err
    assert "JSON object" in err


def write_manifest(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row) for row in rows]
    (folder / "manifest.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_stats_command(tmp_path, capsys):
    out = tmp_path / "out"
    write_manifest(
        out,
        [
            {"path": "whatsapp/a.md", "source": "whatsapp", "kind": "conversation", "created_at": "2024-01-02T10:00:00Z"},
            {"path": "whatsapp/b.md", "source": "whatsapp", "kind": "conversation", "created_at": "2024-11-30T09:30:00Z"},
            {"path": "chatgpt/c.md", "source": "chatgpt", "kind": "conversation", "created_at": "2023-11-14T08:00:00Z"},
            {"path": "chatgpt/d.md", "source": "chatgpt", "kind": "message", "created_at": "2023-11-15T08:00:00Z"},
        ],
    )
    (out / "whatsapp").mkdir()
    (out / "whatsapp" / "a.md").write_bytes(b"x" * 2048)

    assert main(["stats", str(out)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].split() == ["chatgpt", "1", "conversation,", "1", "message", "2023-11-14", "->", "2023-11-15"]
    assert lines[1].split() == ["whatsapp", "2", "conversations", "2024-01-02", "->", "2024-11-30"]
    assert lines[2].startswith("total: 4 items, ")
    assert lines[2].endswith("KB")


def test_stats_uses_default_output_folder(tmp_path, monkeypatch, capsys):
    write_manifest(
        tmp_path / "unexported",
        [{"path": "notes/a.md", "source": "notes", "kind": "note", "created_at": None}],
    )
    monkeypatch.chdir(tmp_path)
    assert main(["stats"]) == 0
    out = capsys.readouterr().out
    assert "notes" in out
    assert "1 note" in out
    assert "total: 1 item, " in out
    assert "->" not in out


def test_stats_after_convert(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out)]) == 0
    capsys.readouterr()
    assert main(["stats", str(out)]) == 0
    text = capsys.readouterr().out
    assert "whatsapp" in text
    assert "total: 1 item, " in text


def test_stats_handles_empty_manifest(tmp_path, capsys):
    write_manifest(tmp_path / "out", [])
    assert main(["stats", str(tmp_path / "out")]) == 0
    assert capsys.readouterr().out.startswith("total: 0 items, ")


def test_stats_reports_missing_folder(tmp_path, capsys):
    assert main(["stats", str(tmp_path / "missing")]) == 1
    err = capsys.readouterr().err
    assert "Not found" in err
    assert "missing" in err


def test_stats_reports_missing_manifest(tmp_path, capsys):
    folder = tmp_path / "out"
    folder.mkdir()
    assert main(["stats", str(folder)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl" in err
    assert "unexport convert" in err


def test_stats_reports_invalid_manifest(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.jsonl").write_text('{"source": "notes"}\nnot json\n', encoding="utf-8")
    assert main(["stats", str(out)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl:2" in err
    assert "invalid JSON" in err


def test_stats_rejects_non_object_manifest_line(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "manifest.jsonl").write_text('["not", "an", "object"]\n', encoding="utf-8")
    assert main(["stats", str(out)]) == 1
    err = capsys.readouterr().err
    assert "manifest.jsonl:1" in err
    assert "JSON object" in err
