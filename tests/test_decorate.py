from notes.core.decorate import Deco, plan


def test_heading_inactive_styles_line_and_hides_prefix():
    # "# Hi" -> h1 over whole line; "# " (offsets 0..2) hidden.
    assert plan("# Hi", set()) == [Deco("h1", 0, 4), Deco("hidden", 0, 2)]


def test_heading_active_line_reveals_prefix():
    assert plan("# Hi", {0}) == [Deco("h1", 0, 4)]


def test_heading_level_and_second_line_offsets():
    text = "# A\n### Bee"
    # line 0 inactive: h1 0..3 + hidden 0..2
    # line 1 active:   h3 4..11 (text_start = 4 + len("### ") = 8), no hidden
    assert plan(text, {1}) == [
        Deco("h1", 0, 3),
        Deco("hidden", 0, 2),
        Deco("h3", 4, 11),
    ]
