"""Go: a local type declared in a span but named after it (#7776).

The Go dialect does not record a type_declaration as a def and does not
record type_identifier reads as uses, so a span that moves the type can
leave a use of it behind with no dataflow signal. The slicer rejects such
a span; a span that contains the type and all of its uses is fine.
"""

from __future__ import annotations

import textwrap

import pytest

from repowise.core.analysis.health.complexity.languages import get_language_map
from repowise.core.analysis.health.dataflow import analyze_file, find_extractions


def _f(src: str, name: str = "f"):
    try:
        from repowise.core.ingestion.parser import _get_language
    except ImportError:
        pytest.skip("tree-sitter language pack missing for go")
    if _get_language("go") is None:
        pytest.skip("tree-sitter language pack missing for go")
    functions = analyze_file(
        "m.go", "go", ("package m\n" + textwrap.dedent(src).lstrip("\n")).encode(), flagged_only=False
    ).functions
    return next(fn for fn in functions if fn.name == name)


def test_a_span_that_moves_a_local_type_used_after_it_is_rejected():
    fn = _f(
        """
        func f(limit int, maxCol int) int {
            offset := 0
            _ = offset
            rows := 0
            _ = rows
            cols := 0
            _ = cols
            type cell struct {
                index int
                color bool
            }
            cols = limit + maxCol
            if cols > 10 {
                cols = 10
            }
            if cols < 0 {
                cols = 0
            }
            curr := cell{0, false}
            _ = curr
            return cols
        }
        """
    )
    spans = find_extractions(fn, get_language_map("go"))
    # The type is declared inside the function and used after the span end.
    # A span that includes the declaration but ends before the use would leave
    # `cell` undefined in the extracted helper.
    bad = [x for x in spans if x.start_line <= 11 and x.end_line >= 13 and x.end_line < 21]
    assert bad == []


def test_a_span_that_keeps_a_local_type_and_its_uses_is_kept():
    fn = _f(
        """
        func f(limit int, maxCol int) int {
            offset := 0
            _ = offset
            rows := 0
            _ = rows
            pad := 1
            _ = pad
            type cell struct {
                index int
            }
            curr := cell{index: limit}
            v := curr.index
            if v > maxCol {
                v = maxCol
            }
            if v < 0 {
                v = 0
            }
            _ = v
            tail := 0
            _ = tail
            return offset
        }
        """
    )
    spans = find_extractions(fn, get_language_map("go"))
    # The type is declared and its only use is inside the same span window;
    # rejecting it would break a valid extraction.
    assert any(x.start_line <= 9 and x.end_line >= 12 for x in spans)
