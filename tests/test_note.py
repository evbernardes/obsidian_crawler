from math import floor
from pathlib import Path

import pytest

from obsidian_crawler.note import ObsidianNote
from obsidian_crawler.parsers import fuse_blocks, parse_content


def test_create_note():

    note = ObsidianNote(
        path="test.md",
        fm={
            "tags": ["task", "test"],
            "status": "ready",
        },
        body="Hello",
    )

    assert note.path == Path("test.md")
    assert note.fm == {
        "tags": ["task", "test"],
        "status": "ready",
    }
    assert note.body == "Hello"


def test_modified_flag():
    note = ObsidianNote(
        path="test.md",
        fm={},
        body="Hello",
    )

    assert not note.modified

    note.body = "Changed"

    assert note.modified


def test_change_title():
    note = ObsidianNote(
        path="test.md",
        fm={},
        body="Hello",
    )

    assert note.title == "test"

    note.title = "Testando"

    assert note.title == "Testando"

    with pytest.raises(ValueError):
        note.title = "Testando.Asd"

    with pytest.raises(ValueError):
        note.title = "Testando/Asd"

    with pytest.raises(ValueError):
        note.title = "Testando:Asd"


def test_reset_restores_original():
    note = ObsidianNote(
        path="test.md",
        fm={"a": 1},
        body="Hello",
    )

    note.fm["a"] = 2
    note.body = "Changed"

    assert note.modified

    note.reset()

    assert note.fm == {"a": 1}
    assert note.body == "Hello"
    assert not note.modified


def test_path_is_always_path():
    note = ObsidianNote(
        path="test.md",
        fm={},
        body="",
    )

    assert isinstance(note.path, Path)

    note.path = "other.md"

    assert isinstance(note.path, Path)
    assert note.path == Path("other.md")


def test_fm_must_be_dict():
    note = ObsidianNote(
        path="test.md",
        fm={},
        body="",
    )

    with pytest.raises(TypeError):
        note.fm = []


def test_reset_restores_nested_fm():
    note = ObsidianNote(
        "note.md",
        fm={"tags": ["a", "b"]},
    )

    note.fm["tags"].append("c")

    assert note.modified

    note.reset()

    assert note.fm == {"tags": ["a", "b"]}


def test_body_must_be_string():
    note = ObsidianNote(
        path="test.md",
        fm={},
        body="",
    )

    with pytest.raises(TypeError):
        note.body = 123


def test_as_json():
    note = ObsidianNote(
        path="test.md",
        fm={"a": 1},
        body="Hello",
    )

    assert note.as_json == {
        "path": "test.md",
        "fm": {"a": 1},
        "body": "Hello",
    }


# ---------------------------------------------------------
# Link
# ---------------------------------------------------------
def test_as_link():
    note = ObsidianNote(path="Testing.md")

    assert note.as_link().to_markdown() == "[[Testing]]"
    assert note.as_link(alias="Test").to_markdown() == "[[Testing|Test]]"

    # Ignores alias if the same as name
    assert note.as_link(alias="Testing").to_markdown() == "[[Testing]]"


def test_to_links():

    note = ObsidianNote(path="Test.md", fm={"aliases": ["A", "B", "Test"]})
    links = note.to_links()

    assert len(links) == 3  # 1 for the title, 2 for the aliases that are different
    assert links["Test"].to_markdown() == "[[Test]]"
    assert links["A"].to_markdown() == "[[Test|A]]"
    assert links["B"].to_markdown() == "[[Test|B]]"


# ---------------------------------------------------------
# Properties
# ---------------------------------------------------------


def test_tags_property():
    note = ObsidianNote(
        path="test.md",
        fm={
            "tags": ["task", "python"],
            "status": "ready",
        },
        body="",
    )

    assert note.tags == ["task", "python"]


def test_tags_defaults_to_empty():
    note = ObsidianNote("note.md")

    with pytest.warns():
        assert note.tags == []


def test_title():
    note = ObsidianNote("/tmp/My Note.md")

    assert note.title == "My Note"


def test_repr():
    note = ObsidianNote("Example.md")

    assert "Example" in repr(note)


# ---------------------------------------------------------
# I/O
# ---------------------------------------------------------
def test_write_creates_parent_directories(tmp_path):
    path = tmp_path / "folder" / "subfolder" / "note.md"

    note = ObsidianNote(path=path)
    note.write()

    assert path.exists()


def test_write_read(tmp_path):
    path = tmp_path / "note.md"

    note = ObsidianNote(
        path=path,
        fm={"tags": ["task"]},
        body="Hello",
    )

    assert note.write()
    assert path.exists()
    loaded = ObsidianNote.from_file(path)

    assert loaded.fm == note.fm
    assert loaded.body == note.body
    assert not loaded.modified

    path2 = tmp_path / "note2.md"
    assert note.write(path2)
    assert path2.exists()

    loaded2 = ObsidianNote.from_file(path2)
    assert loaded2.fm == note.fm
    assert loaded2.body == note.body

    assert path != path2


def test_write_updates_modified_flag(tmp_path):
    path = tmp_path / "note.md"

    note = ObsidianNote(
        path=path,
        fm={},
        body="Hello",
    )

    note.write()

    note.body = "Changed"

    assert note.modified

    note.write()

    assert not note.modified


def test_from_file_without_frontmatter(tmp_path):
    path = tmp_path / "note.md"
    path.write_text("Just some text")

    note = ObsidianNote.from_file(path)

    assert note.fm == {}
    assert note.body == "Just some text"


def test_preserve_spacing_after_frontmatter(tmp_path):
    path = tmp_path / "note.md"

    path.write_text("---\na: 1\n---\n\n\nBody")
    note = ObsidianNote.from_file(path)

    assert note.body == "\n\nBody"


def test_from_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        ObsidianNote.from_file(tmp_path / "missing.md")


def test_parse_time():
    time_input = "11:30"
    content = (
        """---
date: 2026-07-22
time: """
        + time_input
        + """
---

Test
"""
    )
    fm, _ = parse_content(content)
    time = fm["time"]
    assert isinstance(time, int)
    hours = floor(time / 60)
    mins = time - hours * 60
    assert f"{hours}:{mins}" == time_input


def test_blocks_content():
    note = ObsidianNote(
        "note.md",
        body="""Hello

```python
print("Hello")
```

Some text
Test

```dataview
TABLE file.name
```

Bye""",
    )

    blocks = note.blocks

    assert len(blocks) == 5

    assert blocks[0].type == "text"
    assert blocks[0].content.strip() == "Hello"

    assert blocks[1].type == "python"
    assert blocks[1].content.strip() == 'print("Hello")'

    assert blocks[2].type == "text"
    assert blocks[2].content.strip() == "Some text\nTest"

    assert blocks[3].type == "dataview"
    assert blocks[3].content.strip() == "TABLE file.name"

    assert blocks[4].type == "text"
    assert blocks[4].content.strip() == "Bye"

    assert fuse_blocks(note.blocks) == note.body


def test_blocks_alternate():

    text = """
Testando
123"""

    block = """
```python
print("Hello")
```"""

    note = ObsidianNote("note.md", body=f"{text}\n{block}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"{text}\n\n{block}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n\n{text}\n\n\n{block}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"{block}\n{text}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"{block}\n\n{text}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n\n{block}\n\n\n{text}")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n\n{block}\n\n\n{text}\n\n")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n\n{block}\n\n\n\n{block}\n\n{text}\n\n")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n\n{block}{text}\n\n")
    assert fuse_blocks(note.blocks) == note.body

    note = ObsidianNote("note.md", body=f"\n{text}\n{block}\n")
    assert fuse_blocks(note.blocks) != note.body
    assert fuse_blocks(note.blocks).strip() == note.body.strip()


def test_has_tags():
    note = ObsidianNote(".test.md", fm={"tags": ["tag2"]})
    assert note.has_tags("tag1") == [False]
    assert note.has_tags("tag1", "tag3") == [False, False]
    assert note.has_tags("tag1", "tag2", "tag3") == [False, True, False]

    note = ObsidianNote(".test.md", fm={})
    with pytest.warns():  # No tags whatsoever
        assert note.has_tags("tag1", "tag2") == [False, False]

    note = ObsidianNote(".test.md", fm={"tags": 1})
    with pytest.warns():
        assert note.has_tags("tag1", "tag2") == [False, False]


def test_files_are_utf8_with_unix_newlines(tmp_path, monkeypatch):
    encodings = []
    read_text = Path.read_text

    def spy(self, *args, **kwargs):
        encodings.append(kwargs.get("encoding"))
        return read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", spy)

    note = ObsidianNote(tmp_path / "é 🔄.md", {"name": "é"}, "ação\n🔄\n")
    note.write()
    assert b"\r" not in note.path.read_bytes()

    note = ObsidianNote.from_file(note.path)
    assert note.fm == {"name": "é"}
    assert note.body == "ação\n🔄\n"
    assert encodings == ["utf-8"]
