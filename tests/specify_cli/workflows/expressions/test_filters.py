"""Filter table: arity, registration, evaluation and handler adaptation."""

from __future__ import annotations

import pytest

from specify_cli.workflows.base import StepContext
from specify_cli.workflows.expressions import (
    FILTER_TABLE,
    _REGISTERED_FILTERS,
    evaluate_expression,
)


BUILTIN_NAMES = (
    "default", "join", "map", "contains", "split",
    "from_json", "upper", "lower", "length", "to_json",
)
BUILTIN_LIST = (
    "default or default('x'), join('sep'), map('attr'), contains('s'), "
    "split('sep'), from_json, upper, lower, length, or to_json"
)


def ctx(**inputs):
    return StepContext(inputs=inputs)


# -- Arity refactor: built-in behaviour and messages are unchanged -----------


class TestBuiltinFiltersUnchanged:
    def test_builtin_snapshot_and_registered_names(self):
        assert tuple(FILTER_TABLE) == BUILTIN_NAMES
        assert _REGISTERED_FILTERS == BUILTIN_NAMES
        assert {n: (s.min_args, s.max_args) for n, s in FILTER_TABLE.items()} == {
            "default": (0, 1), "join": (1, 1), "map": (1, 1), "contains": (1, 1),
            "split": (1, 1), "from_json": (0, 0), "upper": (0, 0),
            "lower": (0, 0), "length": (0, 0), "to_json": (0, 0),
        }

    def test_builtin_snapshot_is_read_only(self):
        with pytest.raises(TypeError):
            FILTER_TABLE["x"] = FILTER_TABLE["upper"]  # type: ignore[index]

    @pytest.mark.parametrize(
        ("template", "message"),
        [
            (
                "{{ inputs.s | bogus }}",
                f"unknown filter 'bogus': expected one of {BUILTIN_LIST} (got '| bogus')",
            ),
            (
                "{{ inputs.s | join }}",
                "filter 'join' used in an unsupported form (got '| join'): "
                f"expected one of {BUILTIN_LIST}",
            ),
            (
                "{{ inputs.s | default() }}",
                "filter 'default' used in an unsupported form "
                f"(got '| default(...)'): expected one of {BUILTIN_LIST}",
            ),
            (
                "{{ inputs.s | upper() }}",
                "upper: expected '| upper' with no arguments or trailing tokens, "
                "got '| upper(...)'",
            ),
        ],
    )
    def test_builtin_messages_are_byte_identical(self, template, message):
        with pytest.raises(ValueError) as info:
            evaluate_expression(template, ctx(s="x"))
        assert str(info.value) == message

    def test_builtins_still_evaluate(self):
        context = ctx(s="ab", missing=None, items=["a", "b"])
        assert evaluate_expression("{{ inputs.s | upper }}", context) == "AB"
        assert evaluate_expression("{{ inputs.items | join('-') }}", context) == "a-b"
        assert evaluate_expression("{{ inputs.nope | default }}", context) in (None, "")
        assert evaluate_expression("{{ inputs.nope | default('z') }}", context) == "z"


# -- Usage formatter ----------------------------------------------------------


# -- Registration API ---------------------------------------------------------


# -- Evaluation ---------------------------------------------------------------


# -- Validation parity (same set of filters as evaluation) -------------------


# -- Handler adapter (D7) ------------------------------------------------------


# -- Return values (D8): no function-specific validation ----------------------
