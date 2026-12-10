"""Compatibility alias for :mod:`specify_cli.core.manifest`.

Removed together with the integrations package.
"""

import sys

from specify_cli.core import manifest as _core_module

sys.modules[__name__] = _core_module
