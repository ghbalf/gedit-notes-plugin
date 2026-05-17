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


def test_bold_inactive_hides_both_double_stars():
    # "a **b** c": bold span at 2..7 ("**b**")
    assert plan("a **b** c", set()) == [
        Deco("bold", 2, 7),
        Deco("hidden", 2, 4),
        Deco("hidden", 5, 7),
    ]


def test_bold_active_keeps_stars_visible():
    assert plan("a **b** c", {0}) == [Deco("bold", 2, 7)]


def test_italic_star_and_underscore_hide_single_delimiter():
    # "_i_" span 0..3
    assert plan("_i_", set()) == [
        Deco("italic", 0, 3),
        Deco("hidden", 0, 1),
        Deco("hidden", 2, 3),
    ]


def test_inline_code_hides_single_backticks():
    # "`x`" span 0..3
    assert plan("`x`", set()) == [
        Deco("code", 0, 3),
        Deco("hidden", 0, 1),
        Deco("hidden", 2, 3),
    ]


def test_inline_code_active_reveals_backticks():
    assert plan("`x`", {0}) == [Deco("code", 0, 3)]


def test_italic_star_variant_hides_single_star():
    # code-review follow-up: cover the *...* branch of mdparse's italic regex
    # (the existing italic test only covers _..._)
    assert plan("*i*", set()) == [
        Deco("italic", 0, 3),
        Deco("hidden", 0, 1),
        Deco("hidden", 2, 3),
    ]


def test_tag_inactive_hides_only_the_hash():
    # "see #project here": tag span covers "#project" at 4..12
    assert plan("see #project here", set()) == [
        Deco("tag", 4, 12),
        Deco("hidden", 4, 5),
    ]


def test_tag_active_keeps_hash():
    assert plan("see #project here", {0}) == [Deco("tag", 4, 12)]


def test_wikilink_inactive_hides_double_brackets():
    # "[[Note]]" span 0..8
    assert plan("[[Note]]", set()) == [
        Deco("link", 0, 8),
        Deco("hidden", 0, 2),
        Deco("hidden", 6, 8),
    ]


def test_embed_inactive_hides_bang_brackets_and_close():
    # "![[Note]]" span 0..9 ; opening "![[" = 3 chars, closing "]]" = 2
    assert plan("![[Note]]", set()) == [
        Deco("link", 0, 9),
        Deco("hidden", 0, 3),
        Deco("hidden", 7, 9),
    ]


def test_wikilink_active_reveals_brackets():
    assert plan("[[Note]]", {0}) == [Deco("link", 0, 8)]


def test_fenced_code_block_gets_no_decorations():
    text = "```\n# not a heading\n**not bold**\n```"
    assert plan(text, set()) == []


def test_image_span_is_not_decorated_here():
    # image rendering is Plan 2c; planner must emit nothing for it
    assert plan("![alt](pic.png)", set()) == []


def test_text_after_closing_fence_decorates_again():
    text = "```\ncode\n```\n# Real"
    # only the heading on line 3 is decorated; line 3 inactive
    assert plan(text, set()) == [Deco("h1", 13, 19), Deco("hidden", 13, 15)]


def test_embed_active_reveals_brackets():
    # code-review follow-up: mirror test_wikilink_active_reveals_brackets
    # so the active-embed path is pinned before the later refactor
    assert plan("![[Note]]", {0}) == [Deco("link", 0, 9)]


from notes.core.decorate import plan_from


def test_plan_from_reports_entering_fence_state_per_line():
    text = "# A\n```\ncode\n```\n# B"
    decos, fence_in = plan_from(text, 0, False, set())
    # entering-fence flag for lines 0..4
    assert fence_in == [False, False, True, True, False]
    # both headings decorated (inactive), fence lines untouched
    assert Deco("h1", 0, 3) in decos
    assert Deco("h1", 17, 20) in decos
    assert all(d.tag != "hidden" or d.start != 4 for d in decos)


def test_plan_from_starting_midway_uses_incoming_fence_state():
    text = "x\ncode inside\n```\n# After"
    # resume at line 1 already inside a fence. plan_from returns entries
    # ONLY for the lines it parsed (start_line..end) = lines 1,2,3 -> 3
    # entries. line 3 is a heading at absolute offset 18 (span 18..25).
    decos, fence_in = plan_from(text, 1, True, set())
    assert fence_in == [True, True, False]
    assert Deco("h1", 18, 25) in decos
