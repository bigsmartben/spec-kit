"""Rich consoles shared by project and workflow CLI adapters."""

from rich.console import Console

console = Console(highlight=False)
err_console = Console(stderr=True, highlight=False)
