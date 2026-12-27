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


def _demo_items():
    from unexport.models import Item

    return [
        Item(source="demo", kind="note", title="Old", body="a", created_at="2023-12-31T23:59:59+00:00"),
        Item(source="demo", kind="note", title="Start", body="b", created_at="2024-01-01"),
        Item(source="demo", kind="note", title="Middle", body="c", created_at="2024-06-15T12:00:00Z"),
        Item(source="demo", kind="note", title="End", body="d", created_at="2024-12-31T23:59:59+00:00"),
        Item(source="demo", kind="note", title="Next", body="e", created_at="2025-01-01T00:00:00+00:00"),
        Item(source="demo", kind="note", title="Undated", body="f", created_at=None),
    ]


def test_convert_date_range_is_inclusive(tmp_path, capsys, monkeypatch):
    from unexport import cli

    monkeypatch.setattr(cli, "extract", lambda root, chosen: iter(_demo_items()))
    out = tmp_path / "out"
    args = ["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--format", "json"]
    assert main([*args, "--since", "2024-01-01", "--until", "2024-12-31"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [item["title"] for item in payload["items"]] == ["Start", "Middle", "End"]
    assert sorted(p.name for p in (out / "demo").glob("*.md")) == ["end.md", "middle.md", "start.md"]


def test_convert_since_and_until_work_alone(tmp_path, capsys, monkeypatch):
    from unexport import cli

    monkeypatch.setattr(cli, "extract", lambda root, chosen: iter(_demo_items()))
    out = tmp_path / "out"
    base = ["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--format", "json"]

    assert main([*base, "--since", "2024-06-15T12:00:01Z"]) == 0
    since_titles = [i["title"] for i in json.loads(capsys.readouterr().out)["items"]]
    assert since_titles == ["End", "Next"]

    assert main([*base, "--until", "2024-06-15"]) == 0
    until_titles = [i["title"] for i in json.loads(capsys.readouterr().out)["items"]]
    assert until_titles == ["Old", "Start", "Middle"]


def test_convert_without_dates_keeps_undated_items(tmp_path, capsys, monkeypatch):
    from unexport import cli

    monkeypatch.setattr(cli, "extract", lambda root, chosen: iter(_demo_items()))
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--format", "json"]) == 0
    titles = [i["title"] for i in json.loads(capsys.readouterr().out)["items"]]
    assert titles == ["Old", "Start", "Middle", "End", "Next", "Undated"]


def test_convert_dry_run_applies_date_filters(tmp_path, capsys, monkeypatch):
    from unexport import cli

    monkeypatch.setattr(cli, "extract", lambda root, chosen: iter(_demo_items()))
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--dry-run", "--until", "2023-12-31"]) == 0
    text = capsys.readouterr().out
    assert "Old" in text
    assert "Start" not in text
    assert "1 items would be written" in text
    assert not out.exists()


def test_convert_rejects_bad_dates_with_exit_2(tmp_path, capsys):
    out = tmp_path / "out"
    for flag, value in (("--since", "yesterday"), ("--until", "2024-13-01"), ("--since", "2024-01-01T25:00:00")):
        assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), flag, value]) == 2
        err = capsys.readouterr().err
        assert flag in err
        assert "YYYY-MM-DD" in err
    assert not out.exists()


def test_convert_rejects_since_after_until(tmp_path, capsys):
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--since", "2024-02-01", "--until", "2024-01-31"]) == 2
    assert "--since is after --until" in capsys.readouterr().err


def test_convert_reports_empty_date_range(tmp_path, capsys, monkeypatch):
    from unexport import cli

    monkeypatch.setattr(cli, "extract", lambda root, chosen: iter(_demo_items()))
    out = tmp_path / "out"
    assert main(["convert", str(FIXTURES / "whatsapp"), "-o", str(out), "--since", "2030-01-01"]) == 1
    assert "date range" in capsys.readouterr().err
    assert not out.exists()
