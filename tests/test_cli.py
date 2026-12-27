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


def test_convert_format_json(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--format", "json"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.strip().splitlines()
    assert len(lines) == 1

    payload = json.loads(lines[0])
    assert payload["written"] == 1
    assert payload["out"] == str(out)
    item = payload["items"][0]
    assert set(item) == {"path", "source", "kind", "title", "created_at", "item_id"}
    assert item["source"] == "whatsapp"
    assert item["path"].startswith("whatsapp/") and item["path"].endswith(".md")
    assert (out / item["path"]).is_file()
    manifest = [
        json.loads(line)
        for line in (out / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert manifest[0]["path"] == item["path"]


def test_convert_format_text_is_default(tmp_path, capsys):
    default_out = tmp_path / "default"
    explicit_out = tmp_path / "explicit"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(default_out)]) == 0
    default_text = capsys.readouterr().out
    assert main(
        ["convert", str(FIXTURES / "whatsapp"), "-o", str(explicit_out), "--format", "text"]
    ) == 0
    explicit_text = capsys.readouterr().out
    assert explicit_text.replace(str(explicit_out), str(default_out)) == default_text
    assert "Wrote 1 files" in default_text


def test_convert_format_json(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--format", "json"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    lines = captured.out.strip().splitlines()
    assert len(lines) == 1

    payload = json.loads(lines[0])
    assert payload["written"] == 1
    assert payload["out"] == str(out)
    item = payload["items"][0]
    assert set(item) == {"path", "source", "kind", "title", "created_at", "item_id"}
    assert item["source"] == "whatsapp"
    assert item["path"].startswith("whatsapp/") and item["path"].endswith(".md")
    assert (out / item["path"]).is_file()
    manifest = [
        json.loads(line)
        for line in (out / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert manifest[0]["path"] == item["path"]


def test_convert_format_text_is_default(tmp_path, capsys):
    default_out = tmp_path / "default"
    explicit_out = tmp_path / "explicit"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(default_out)]) == 0
    default_text = capsys.readouterr().out
    assert main(
        ["convert", str(FIXTURES / "whatsapp"), "-o", str(explicit_out), "--format", "text"]
    ) == 0
    explicit_text = capsys.readouterr().out
    assert explicit_text.replace(str(explicit_out), str(default_out)) == default_text
    assert "Wrote 1 files" in default_text
