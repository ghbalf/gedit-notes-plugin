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
    return [], in_fence
