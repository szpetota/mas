"""Autonomiczny, samodoskonalący się system wieloagentowy (MAS).

Public API:

>>> from mas.api import MultiAgentSystem, SystemConfig
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("autonomous-mas")
except PackageNotFoundError:  # pragma: no cover - środowisko deweloperskie
    __version__ = "0.1.0"

__all__ = ["__version__"]
