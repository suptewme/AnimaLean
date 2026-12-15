"""AnimaLean — convert videos, GIFs and images into lightweight animated assets.

The public surface is intentionally small: consumers should import from the
sub-packages (``animalens.domain``, ``animalens.io``, ``animalens.formats``)
rather than reaching into modules directly.
"""

from .version import __version__

__all__ = ["__version__"]
