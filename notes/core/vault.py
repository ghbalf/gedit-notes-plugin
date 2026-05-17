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

    def resolve(self, target):
        target = (target or "").strip()
        if target.endswith(".md"):
            target = target[:-3]
        if not target:
            return None
        cands = list(self._notes)

        def pick(matches):
            return min(matches, key=lambda p: (p.count("/"), p)) if matches else None

        exact = [p for p in cands if _stem(p) == target]
        if exact:
            return pick(exact)
        ci = [p for p in cands if _stem(p).lower() == target.lower()]
        if ci:
            return pick(ci)
        tl = target.lower()
        fq = [
            p for p in cands
            if os.path.splitext(p)[0].lower().replace(os.sep, "/").endswith(tl)
        ]
        return pick(fq)

    def backlinks(self, path):
        out = []
        for src, meta in self._notes.items():
            if src == path:
                continue
            if any(self.resolve(t) == path for t in meta.links):
                out.append(src)
        return sorted(out)

    def tags(self):
        result = {}
        for p, meta in self._notes.items():
            for t in meta.tags:
                result.setdefault(t, []).append(p)
        return {t: sorted(ps) for t, ps in sorted(result.items())}
