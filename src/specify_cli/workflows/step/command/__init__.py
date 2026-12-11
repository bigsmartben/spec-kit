"""Command steps request an operation from the Harness."""

from typing import Any

from ...base import StepBase, StepContext, StepResult, StepStatus
from ...expressions import evaluate_expression
from ...handoff import handoff_step, unsupported_step_fields


class CommandStep(StepBase):
    type_key = "command"

    @staticmethod
    def _errors(config: dict[str, Any]) -> list[str]:
        errors = unsupported_step_fields(config)
        command = config.get("command")
        if not isinstance(command, str) or not command.strip():
            errors.append("'command' must be a non-empty string")
        if not isinstance(config.get("input", {}), dict):
            errors.append("'input' must be a mapping")
        return errors

    def validate(self, config: dict[str, Any]) -> list[str]:
        return [*super().validate(config), *self._errors(config)]

    def execute(self, config: dict[str, Any], context: StepContext) -> StepResult:
        errors = self._errors(config)
        if errors:
            return StepResult(StepStatus.FAILED, error="; ".join(errors))
        command = config["command"]
        inputs = {
            key: evaluate_expression(value, context)
            for key, value in config.get("input", {}).items()
        }
        args = inputs.get("args")
        return handoff_step(
            config,
            context,
            kind="command",
            base_output={"command": command, "input": inputs},
            operation=command,
            args="" if args is None else str(args),
        )
