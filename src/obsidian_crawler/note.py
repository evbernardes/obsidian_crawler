#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Iterator
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, Any
from warnings import warn

if TYPE_CHECKING:
    from .vault import ObsidianVault

import yaml

from .block import MarkdownBlock
from .link import ObsidianLink
from .parsers import fuse_content, parse_blocks, parse_content
from .section import ObsidianDocument


def _remove_dataviewjs_blocks(text: str) -> str:
    return re.sub(r"```dataviewjs\s*[\s\S]*?```", "", text, flags=re.IGNORECASE).strip()


class ObsidianNote:
    def _calculate_hash(self) -> str:
        # if content is None:
        return hashlib.sha256(
            fuse_content(self.fm, self.body).encode("utf-8")
        ).hexdigest()

    def _update_snapshot(self) -> None:
        self._original_content = {"fm": deepcopy(self.fm), "body": self.body}
        self._hash = self._calculate_hash()
        self._links = ObsidianLink.parse(self.body)

    def reset(self) -> None:
        self.fm = deepcopy(self._original_content["fm"])
        self.body = self._original_content["body"]

    def __init__(
        self,
        path: str | Path,
        fm: dict[str, Any] | None = None,
        body: str | None = None,
    ):
        self.path = path
        self.fm = {} if fm is None else fm
        self.body = "" if body is None else body

        self._update_snapshot()

    @classmethod
    def from_file(cls, path: str | Path) -> list[ObsidianNote]:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Note {path} does not exist.")
        content = path.read_text(encoding="utf-8")
        try:
            fm, body = parse_content(content)
        except ValueError:
            # print(f"Error parsing {path}: {e}")
            fm = {}
            body = content
        return cls(path=path, fm=fm, body=body)

    def copy(self) -> ObsidianNote:
        return ObsidianNote(
            path=self.path, fm=deepcopy(self.fm), body=deepcopy(self.body)
        )

    def write(self, path: str | Path | None = None) -> bool:
        target = self.path if path is None else Path(path)

        target.parent.mkdir(parents=True, exist_ok=True)

        # if not self.modified and target == self.path:
        #     return False

        content = fuse_content(self.fm, self.body)
        target.write_text(content, encoding="utf-8", newline="\n")

        self.path = target
        self._update_snapshot()

        return True

    def __repr__(self) -> str:
        return f"<ObsidianNote {self.title}>"

    @property
    def modified(self) -> bool:
        return self._calculate_hash() != self._hash

    @property
    def path(self) -> Path:
        return self._path

    @path.setter
    def path(self, value: str | Path) -> None:
        self._path = Path(value)

    @property
    def fm(self) -> dict[str, Any]:
        return self._fm

    @fm.setter
    def fm(self, value: dict[str, Any]) -> None:
        if not isinstance(value, dict):
            raise TypeError("fm must be a dictionary")
        self._fm = value

    @property
    def body(self) -> str:
        return self._body

    @body.setter
    def body(self, value: str) -> None:
        if not isinstance(value, str):
            raise TypeError("body must be a string")
        self._body = value
        self._links = ObsidianLink.parse(value)

    @property
    def body_without_dataview_blocks(self):
        return _remove_dataviewjs_blocks(self.body)

    @property
    def blocks(self) -> list[MarkdownBlock]:
        return parse_blocks(self.body)

    @property
    def title(self) -> str:
        return self.path.stem

    @title.setter
    def title(self, value: str) -> None:

        if any(char in value for char in [".", "/", ":"]):
            raise ValueError(f"Invalid name '{value}'")

        new_path = self.path.with_stem(value)

        if new_path.parent != self.path.parent:
            raise ValueError(f"Invalid name '{value}'")

        self.path = self.path.with_stem(value)

    @property
    def body_without_dataviewjs(self) -> str:
        return _remove_dataviewjs_blocks(self.body)

    @property
    def tags(self) -> list[str]:
        if "tags" not in self.fm:
            warn("Note does not have 'tags', returning empty list.")
            return []

        if not isinstance(tags := self.fm["tags"], list):
            raise TypeError(f"'tags' property of type {type(tags)}, expected list.")

        return tags

    @property
    def as_json(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "fm": self.fm,
            "body": self.body,
        }

    @property
    def links(self) -> list[ObsidianLink]:
        return self._links

    def as_document(self) -> ObsidianDocument:
        return ObsidianDocument.from_text(self.body)

    def as_link(
        self,
        alias: None | str = None,
        heading: None | str = None,
        block: None | str = None,
    ) -> ObsidianLink:
        if alias == self.title:
            alias = None
        return ObsidianLink(self.title, alias, heading, block)

    def to_links(self) -> dict[str, ObsidianLink]:
        links = {}
        links[self.title] = ObsidianLink(self.title)
        if "aliases" in self.fm:
            aliases = self.fm["aliases"]
            if not isinstance(aliases, list):
                raise TypeError(
                    f"Expected 'aliases' property to be of type list, got '{aliases}'"
                )
            for alias in aliases:
                if alias in links:
                    continue
                links[alias] = ObsidianLink(self.title, alias)
        return links

    def linked_notes(
        self,
        vault: ObsidianVault,
    ) -> Iterator[ObsidianNote]:

        for link in self.links:
            note = vault.resolve_link(link)
            if note is not None:
                yield note

    def show(self) -> None:
        print(
            f"Frontmatter:\n{yaml.dump(self.fm, sort_keys=False)}\nBody:\n{self.body}"
        )

    def has_tags(self, *tags: str) -> list[bool]:
        try:
            return [tag in self.tags for tag in tags]
        except TypeError:
            warn(
                f"Note '{self.title}' has invalid type 'tags', expected list and got {type(self.fm['tags'])}. "
                "Returning False for all values"
            )
            return [False] * len(tags)
