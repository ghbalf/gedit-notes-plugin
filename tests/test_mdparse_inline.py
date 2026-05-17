from notes.core.mdparse import Span, parse_line_spans


def kinds(spans):
    return sorted(s.kind for s in spans)


def test_markdown_image():
    spans, _ = parse_line_spans("![alt text](img/p.png)", 0, False)
    img = [s for s in spans if s.kind == "image"]
    assert img == [
        Span("image", 0, 22, {"alt": "alt text", "src": "img/p.png"})
    ]


def test_bold_beats_italic_at_same_position():
    spans, _ = parse_line_spans("**strong**", 0, False)
    assert kinds(spans) == ["bold"]


def test_italic_underscore_and_inline_code():
    spans, _ = parse_line_spans("_em_ and `code`", 0, False)
    assert kinds(spans) == ["code_inline", "italic"]
