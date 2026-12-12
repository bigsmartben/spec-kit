"""Prompt steps request free-form work from the Harness."""

from typing import Any

from ...base import StepBase, StepContext, StepResult, StepStatus
from ...expressions import evaluate_expression
from ...handoff import handoff_step, unsupported_step_fields


class PromptStep(StepBase):
    type_key = "prompt"

    @staticmethod
    def _errors(config: dict[str, Any]) -> list[str]:
        errors = unsupported_step_fields(config)
        prompt = config.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            errors.append("'prompt' must be a non-empty string")
        return errors

    def validate(self, config: dict[str, Any]) -> list[str]:
        return [*super().validate(config), *self._errors(config)]

    def execute(self, config: dict[str, Any], context: StepContext) -> StepResult:
        errors = self._errors(config)
        if errors:
            return StepResult(StepStatus.FAILED, error="; ".join(errors))
        resolved = evaluate_expression(config["prompt"], context)
        prompt = str(resolved)
        return handoff_step(
            config, context, kind="prompt", base_output={"prompt": prompt}, prompt=prompt,
        )
