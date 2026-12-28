from pathlib import Path

from unexport.core import detect, extract, extract_all
from unexport.extractors.chatgpt import ChatGPTExtractor
from unexport.extractors.google_keep import GoogleKeepExtractor
from unexport.extractors.instagram import InstagramExtractor
from unexport.extractors.obsidian import ObsidianExtractor, _split_frontmatter
from unexport.extractors.telegram import TelegramExtractor
from unexport.extractors.twitter import TwitterExtractor
from unexport.extractors.whatsapp import WhatsAppExtractor, parse_chat

FIXTURES = Path(__file__).parent / "fixtures"


def test_whatsapp():
    items = list(WhatsAppExtractor.extract(FIXTURES / "whatsapp"))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Alice"
    assert "Alice" in item.metadata["participants"]
    assert item.metadata["message_count"] == 4
    assert "> Hey! Did you get the files?" in item.body


def test_whatsapp_multiline_and_android():
    text = "12/03/2024, 14:22 - Bob: line one\ncontinuation\n12/03/2024, 14:23 - You: ok\n"
    messages = parse_chat(text)
    assert messages[0]["text"] == "line one\ncontinuation"
    assert messages[0]["sender"] == "Bob"
    assert len(messages) == 2


def test_chatgpt():
    items = list(ChatGPTExtractor.extract(FIXTURES / "chatgpt"))
    assert len(items) == 1
    assert items[0].title == "Trip to Lisbon"
    assert "### User" in items[0].body
    assert "### Assistant" in items[0].body
    assert "Alfama" in items[0].body
    assert items[0].metadata["message_count"] == 3


def test_telegram():
    items = list(TelegramExtractor.extract(FIXTURES / "telegram"))
    assert len(items) == 1
    assert items[0].title == "Dev Group"
    assert "**Bob**" in items[0].body
    assert "Looks good" in items[0].body
    assert items[0].metadata["message_count"] == 2


def test_google_keep():
    items = list(GoogleKeepExtractor.extract(FIXTURES / "google_keep"))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Groceries"
    assert "- [ ] bread" in item.body
    assert "- [x] eggs" in item.body
    assert item.metadata["labels"] == ["home"]


def test_instagram():
    items = list(InstagramExtractor.extract(FIXTURES / "instagram"))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Alice"
    assert "Salut !" in item.body
    assert "1 photo(s)" in item.body
    assert "Regarde ça" in item.body  # mojibake repaired
    assert item.metadata["message_count"] == 3


def test_twitter():
    items = list(TwitterExtractor.extract(FIXTURES / "twitter"))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Hello world, my first post"
    assert item.kind == "post"
    assert item.created_at == "2024-03-12T14:22:01+00:00"
    assert item.metadata["favorite_count"] == 12


def test_zip_roundtrip(tmp_path):
    import shutil
    import zipfile

    src = FIXTURES / "chatgpt"
    archive = tmp_path / "export.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(src / "conversations.json", "conversations.json")
    items = list(extract(archive))
    assert len(items) == 1
    assert items[0].title == "Trip to Lisbon"
    assert list(extract_all(archive))
    shutil.rmtree(tmp_path, ignore_errors=True)


def test_obsidian_extracts_notes_and_skips_templates():
    vault = FIXTURES / "obsidian"
    assert ObsidianExtractor.detect(vault)
    items = list(ObsidianExtractor.extract(vault))
    assert [item.item_id for item in items] == ["Daily/2024-03-12", "Projects/Reading list"]

    daily = items[0]
    assert daily.source == "obsidian"
    assert daily.kind == "note"
    assert daily.title == "Tuesday standup notes"
    assert daily.created_at == "2024-03-12"
    assert daily.metadata["tags"] == ["daily", "work"]
    assert daily.metadata["aliases"] == ["Standup"]
    assert daily.metadata["path"] == "Daily/2024-03-12.md"
    assert daily.metadata["wikilinks"] == ["Projects/Roadmap", "Mira"]
    assert "Tuesday standup" in daily.body
    assert "title:" not in daily.body

    reading = items[1]
    assert reading.title == "Reading list"
    assert reading.metadata["path"] == "Projects/Reading list.md"
    assert reading.metadata["wikilinks"] == ["Daily/2024-03-12", "Projects/Roadmap"]
    assert reading.created_at  # falls back to the file modification time
    assert all("Meeting template" not in item.body for item in items)


def test_obsidian_detection_needs_the_config_folder_and_a_note(tmp_path):
    (tmp_path / "note.md").write_text("# Just a folder of Markdown\n", encoding="utf-8")
    assert not ObsidianExtractor.detect(tmp_path)
    (tmp_path / ".obsidian").mkdir()
    assert ObsidianExtractor.detect(tmp_path)
    (tmp_path / "note.md").unlink()
    assert not ObsidianExtractor.detect(tmp_path)
    (tmp_path / "Templates").mkdir()
    (tmp_path / "Templates" / "t.md").write_text("# template\n", encoding="utf-8")
    assert not ObsidianExtractor.detect(tmp_path)


def test_obsidian_frontmatter_parser_handles_lists_and_unclosed_blocks():
    meta, body = _split_frontmatter(
        "---\n"
        "tags:\n"
        "  - one\n"
        "  - two\n"
        "title: 'Quoted'\n"
        "---\n"
        "\n"
        "Hello\n"
    )
    assert meta == {"tags": ["one", "two"], "title": "Quoted"}
    assert body == "Hello"
    meta, body = _split_frontmatter("---\ntitle: no closing fence\n# Still body\n")
    assert meta == {}
    assert body.startswith("---")
