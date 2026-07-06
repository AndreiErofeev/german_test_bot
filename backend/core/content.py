"""Filesystem location of versioned content (images, catalog JSON).

Kept as a single constant so bot/API code and tests resolve ``image_path``
(relative, e.g. "images/general_021.png") the same way.
"""

from pathlib import Path

CONTENT_DIR = Path(__file__).resolve().parent.parent.parent / "content"
