import os
from importlib.metadata import version

__version__ = os.environ.get("HOOPSHELF_VERSION") or version("hoopshelf")
