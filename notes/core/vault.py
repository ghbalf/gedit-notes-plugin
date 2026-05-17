"""Pure vault model. No gi imports."""
import os
from dataclasses import dataclass, field


@dataclass
class NoteMeta:
    path: str
    title: str
    links: list = field(default_factory=list)  # raw wikilink/embed targets
    tags: list = field(default_factory=list)   # tag names without '#'
    mtime: float = 0.0


def _stem(path):
    return os.path.splitext(os.path.basename(path))[0]


class VaultModel:
    def __init__(self):
        self._notes = {}  # path -> NoteMeta

    def update_note(self, meta):
        self._notes[meta.path] = meta

    def remove_note(self, path):
        self._notes.pop(path, None)

    def paths(self):
        return list(self._notes)

    def titles(self):
        return [(p, m.title) for p, m in self._notes.items()]
