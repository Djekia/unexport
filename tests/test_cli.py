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


def test_convert_text_is_default(tmp_path, capsys):
    args = ["convert", str(FIXTURES / "whatsapp"), "-o", str(tmp_path)]
    assert main(args) == 0
    default = capsys.readouterr().out
    assert main([*args, "--format", "text"]) == 0
    assert capsys.readouterr().out == default


def test_convert_json(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "chatgpt"), "-o", str(out), "--format", "json"]) == 0
    result = json.loads(capsys.readouterr().out)
    manifest = (out / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    assert result["written"] == len(manifest) == 1
    assert result["out"] == str(out)
    assert result["items"] == [json.loads(line) for line in manifest]
    assert result["items"][0]["source"] == "chatgpt"
    assert (out / result["items"][0]["path"]).is_file()


def test_convert_json_dry_run(tmp_path, capsys):
    out = tmp_path / "out"
    args = ["convert", str(FIXTURES / "telegram"), "-o", str(out), "--dry-run", "--format", "json"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["written"] == 0
    assert result["items"][0]["source"] == "telegram"
    assert not out.exists()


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


def test_search_command(tmp_path, capsys):
    out = tmp_path / "out"
    (out / "notes").mkdir(parents=True)
    (out / "notes" / "lisbon.md").write_text(
        "---\ntitle: \"Trip notes\"\n---\n\n# Trip notes\n\n"
        "A walk through Lisbon.\nlisbon again\nnothing\n",
        encoding="utf-8",
    )
    (out / "notes" / "other.md").write_text("# Other\n\nNo match here.\n", encoding="utf-8")
    (out / "README.md").write_text("# Index\n\nLisbon\n", encoding="utf-8")
    (out / "manifest.jsonl").write_text('{"title": "Lisbon"}\n', encoding="utf-8")

    assert main(["search", "lisbon", str(out)]) == 0
    text = capsys.readouterr().out
    assert "notes/lisbon.md — Trip notes" in text
    assert "notes/lisbon.md:7: A walk through Lisbon." in text
    assert "notes/lisbon.md:8: lisbon again" in text
    assert "README.md" not in text
    assert "manifest.jsonl" not in text
    assert "other.md" not in text
    assert text.splitlines()[-1] == "2 hits in 1 file"


def test_search_is_case_insensitive(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text("# Note\n\nA walk through LISBON.\n", encoding="utf-8")

    assert main(["search", "LiSbOn", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: A walk through LISBON." in text
    assert text.splitlines()[-1] == "1 hit in 1 file"


def test_search_treats_query_as_literal_text(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text(
        "# Note\n\nversion a.b here\naxb is not the same\n[not a regex\n",
        encoding="utf-8",
    )

    assert main(["search", "a.b", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: version a.b here" in text
    assert "axb" not in text
    assert "1 hit in 1 file" in text

    assert main(["search", "[not", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:5: [not a regex" in text


def test_search_truncates_long_lines_around_the_match(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    line = "x" * 200 + " needle " + "y" * 200
    (out / "long.md").write_text(f"# Long\n\n{line}\n", encoding="utf-8")

    assert main(["search", "needle", str(out)]) == 0
    text = capsys.readouterr().out
    hit_line = next(line for line in text.splitlines() if "long.md:3:" in line)
    snippet = hit_line.split("long.md:3: ", 1)[1]
    assert snippet.startswith("...")
    assert snippet.endswith("...")
    assert "needle" in snippet
    assert len(snippet) <= 126


def test_search_uses_default_output_folder(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "unexported"
    folder.mkdir()
    (folder / "note.md").write_text("# Note\n\nhello world\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert main(["search", "hello"]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: hello world" in text
    assert text.splitlines()[-1] == "1 hit in 1 file"


def test_search_reports_no_matches(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text("# Note\n\nnothing\n", encoding="utf-8")

    assert main(["search", "missing", str(out)]) == 0
    assert capsys.readouterr().out.strip() == "0 hits in 0 files"


def test_search_reports_missing_folder(tmp_path, capsys):
    assert main(["search", "hello", str(tmp_path / "missing")]) == 1
    err = capsys.readouterr().err
    assert "Not found" in err
    assert "missing" in err


def test_search_rejects_empty_query(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    assert main(["search", "   ", str(out)]) == 2
    assert "must not be empty" in capsys.readouterr().err


def test_search_after_convert(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out)]) == 0
    capsys.readouterr()

    assert main(["search", "Alice", str(out)]) == 0
    text = capsys.readouterr().out
    assert "whatsapp/alice.md — Alice" in text
    assert text.splitlines()[-1].endswith("in 1 file")


def test_search_command(tmp_path, capsys):
    out = tmp_path / "out"
    (out / "notes").mkdir(parents=True)
    (out / "notes" / "lisbon.md").write_text(
        "---\ntitle: \"Trip notes\"\n---\n\n# Trip notes\n\n"
        "A walk through Lisbon.\nlisbon again\nnothing\n",
        encoding="utf-8",
    )
    (out / "notes" / "other.md").write_text("# Other\n\nNo match here.\n", encoding="utf-8")
    (out / "README.md").write_text("# Index\n\nLisbon\n", encoding="utf-8")
    (out / "manifest.jsonl").write_text('{"title": "Lisbon"}\n', encoding="utf-8")

    assert main(["search", "lisbon", str(out)]) == 0
    text = capsys.readouterr().out
    assert "notes/lisbon.md — Trip notes" in text
    assert "notes/lisbon.md:7: A walk through Lisbon." in text
    assert "notes/lisbon.md:8: lisbon again" in text
    assert "README.md" not in text
    assert "manifest.jsonl" not in text
    assert "other.md" not in text
    assert text.splitlines()[-1] == "2 hits in 1 file"


def test_search_is_case_insensitive(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text("# Note\n\nA walk through LISBON.\n", encoding="utf-8")

    assert main(["search", "LiSbOn", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: A walk through LISBON." in text
    assert text.splitlines()[-1] == "1 hit in 1 file"


def test_search_treats_query_as_literal_text(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text(
        "# Note\n\nversion a.b here\naxb is not the same\n[not a regex\n",
        encoding="utf-8",
    )

    assert main(["search", "a.b", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: version a.b here" in text
    assert "axb" not in text
    assert "1 hit in 1 file" in text

    assert main(["search", "[not", str(out)]) == 0
    text = capsys.readouterr().out
    assert "note.md:5: [not a regex" in text


def test_search_truncates_long_lines_around_the_match(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    line = "x" * 200 + " needle " + "y" * 200
    (out / "long.md").write_text(f"# Long\n\n{line}\n", encoding="utf-8")

    assert main(["search", "needle", str(out)]) == 0
    text = capsys.readouterr().out
    hit_line = next(line for line in text.splitlines() if "long.md:3:" in line)
    snippet = hit_line.split("long.md:3: ", 1)[1]
    assert snippet.startswith("...")
    assert snippet.endswith("...")
    assert "needle" in snippet
    assert len(snippet) <= 126


def test_search_uses_default_output_folder(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "unexported"
    folder.mkdir()
    (folder / "note.md").write_text("# Note\n\nhello world\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert main(["search", "hello"]) == 0
    text = capsys.readouterr().out
    assert "note.md:3: hello world" in text
    assert text.splitlines()[-1] == "1 hit in 1 file"


def test_search_reports_no_matches(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "note.md").write_text("# Note\n\nnothing\n", encoding="utf-8")

    assert main(["search", "missing", str(out)]) == 0
    assert capsys.readouterr().out.strip() == "0 hits in 0 files"


def test_search_reports_missing_folder(tmp_path, capsys):
    assert main(["search", "hello", str(tmp_path / "missing")]) == 1
    err = capsys.readouterr().err
    assert "Not found" in err
    assert "missing" in err


def test_search_rejects_empty_query(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    assert main(["search", "   ", str(out)]) == 2
    assert "must not be empty" in capsys.readouterr().err


def test_search_after_convert(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out)]) == 0
    capsys.readouterr()

    assert main(["search", "Alice", str(out)]) == 0
    text = capsys.readouterr().out
    assert "whatsapp/alice.md — Alice" in text
    assert text.splitlines()[-1].endswith("in 1 file")
