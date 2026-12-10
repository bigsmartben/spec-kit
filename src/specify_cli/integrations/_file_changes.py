"""Compatibility alias for :mod:`specify_cli.core.file_changes`.

Removed together with the integrations package.
"""

import sys

from specify_cli.core import file_changes as _core_module

sys.modules[__name__] = _core_module
