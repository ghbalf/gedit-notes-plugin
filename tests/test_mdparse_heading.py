from notes.core.mdparse import Span, parse_line_spans


def test_h2_span_covers_line_and_records_level_and_text_start():
    line = "## Hello World"
    spans, _ = parse_line_spans(line, 0, False)
    assert spans == [
        Span("heading", 0, 14, {"level": 2, "text_start": 3})
    ]


def test_h1_with_offset():
    spans, _ = parse_line_spans("# Title", 50, False)
    assert spans == [Span("heading", 50, 57, {"level": 1, "text_start": 52})]


def test_seven_hashes_is_not_a_heading():
    spans, _ = parse_line_spans("####### too many", 0, False)
    assert all(s.kind != "heading" for s in spans)
