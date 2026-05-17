"""Pure Markdown span parser. No gi imports. Character offsets throughout."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    kind: str   # heading|bold|italic|code_inline|code_fence|wikilink|embed|tag|image
    start: int  # inclusive character offset
    end: int    # exclusive character offset
    data: dict


_FENCE_RE = re.compile(r"^\s*```")
_HEADING_RE = re.compile(r"^(#{1,6})([ \t]+)(?=\S)")

_INLINE = [
    ("embed", re.compile(r"!\[\[([^\]|#]+?)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")),
    ("wikilink", re.compile(r"\[\[([^\]|#]+?)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")),
    ("image", re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")),
    ("code_inline", re.compile(r"`([^`]+)`")),
    ("bold", re.compile(r"\*\*(.+?)\*\*")),
    ("italic", re.compile(r"\*(.+?)\*|_(.+?)_")),
    ("tag", re.compile(r"(?<![^\s])#([A-Za-z0-9_][A-Za-z0-9_/-]*)")),
]


def _make_span(kind, m, base):
    s, e = base + m.start(), base + m.end()
    if kind in ("wikilink", "embed"):
        return Span(
            kind,
            s,
            e,
            {
                "target": m.group(1).strip(),
                "heading": (m.group(2) or "").strip() or None,
                "alias": (m.group(3) or "").strip() or None,
            },
        )
    if kind == "image":
        return Span(kind, s, e, {"alt": m.group(1), "src": m.group(2)})
    if kind == "tag":
        return Span(kind, s, e, {"name": m.group(1)})
    return Span(kind, s, e, {})


def _scan_inline(line, line_start):
    spans = []
    i, n = 0, len(line)
    while i < n:
        best = None
        for idx, (kind, rx) in enumerate(_INLINE):
            m = rx.search(line, i)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), idx, m, kind)
        if best is None:
            break
        _start, _idx, m, kind = best
        bs = 0
        k = m.start() - 1
        while k >= 0 and line[k] == "\\":
            bs += 1
            k -= 1
        if bs % 2 == 1:
            i = m.start() + 1
            continue
        spans.append(_make_span(kind, m, line_start))
        i = m.end()
    return spans


def parse_line_spans(line, line_start, in_fence):
    """Parse one line. Returns (spans, new_in_fence)."""
    if _FENCE_RE.match(line):
        return [Span("code_fence", line_start, line_start + len(line), {})], (
            not in_fence
        )
    if in_fence:
        return [Span("code_fence", line_start, line_start + len(line), {})], in_fence
    m = _HEADING_RE.match(line)
    if m:
        return [
            Span(
                "heading",
                line_start,
                line_start + len(line),
                {"level": len(m.group(1)), "text_start": line_start + m.end(2)},
            )
        ], in_fence
    return _scan_inline(line, line_start), in_fence


def parse_spans(text):
    """Parse a whole document. Character offsets are absolute."""
    spans = []
    in_fence = False
    offset = 0
    for line in text.split("\n"):
        line_spans, in_fence = parse_line_spans(line, offset, in_fence)
        spans.extend(line_spans)
        offset += len(line) + 1  # +1 for the '\n' consumed by split
    return spans
