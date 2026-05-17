from notes.core.mdparse import Span, parse_spans


def by_kind(spans, kind):
    return [s for s in spans if s.kind == kind]


def test_tag_recognized_after_space_not_in_heading():
    spans = parse_spans("text #project/sub more")
    assert by_kind(spans, "tag") == [Span("tag", 5, 17, {"name": "project/sub"})]


def test_hash_heading_is_not_a_tag():
    spans = parse_spans("# Heading")
    assert by_kind(spans, "tag") == []
    assert by_kind(spans, "heading")


def test_escaped_wikilink_is_ignored():
    spans = parse_spans(r"not a \[[link]] here")
    assert by_kind(spans, "wikilink") == []


def test_parse_spans_tracks_offsets_and_fence_across_lines():
    text = "# T\n[[A]]\n```\n[[B]]\n```\n[[C]]"
    spans = parse_spans(text)
    wl = [s for s in spans if s.kind == "wikilink"]
    assert [s.data["target"] for s in wl] == ["A", "C"]
    assert wl[1].start == 24
