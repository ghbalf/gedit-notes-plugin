from notes.core.mdparse import Span, parse_line_spans


def get(spans, kind):
    return [s for s in spans if s.kind == kind]


def test_plain_wikilink():
    spans, _ = parse_line_spans("see [[Note A]] here", 0, False)
    wl = get(spans, "wikilink")
    assert wl == [
        Span("wikilink", 4, 14, {"target": "Note A", "heading": None, "alias": None})
    ]


def test_wikilink_with_alias_and_heading():
    spans, _ = parse_line_spans("[[Target#Sec|Shown]]", 0, False)
    assert get(spans, "wikilink") == [
        Span(
            "wikilink",
            0,
            20,
            {"target": "Target", "heading": "Sec", "alias": "Shown"},
        )
    ]


def test_embed_takes_precedence_over_wikilink():
    spans, _ = parse_line_spans("![[Pic]]", 0, False)
    assert get(spans, "embed") == [
        Span("embed", 0, 8, {"target": "Pic", "heading": None, "alias": None})
    ]
    assert get(spans, "wikilink") == []
