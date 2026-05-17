from notes.core.mdparse import Span, parse_line_spans


def test_fence_line_is_code_fence_and_toggles_state():
    spans, in_fence = parse_line_spans("```python", 0, False)
    assert spans == [Span("code_fence", 0, 9, {})]
    assert in_fence is True


def test_inside_fence_whole_line_is_code_fence():
    spans, in_fence = parse_line_spans("x = [[not a link]]", 100, True)
    assert spans == [Span("code_fence", 100, 118, {})]
    assert in_fence is True


def test_closing_fence_toggles_off():
    spans, in_fence = parse_line_spans("```", 0, True)
    assert spans == [Span("code_fence", 0, 3, {})]
    assert in_fence is False
