"""The app's texts write a plain apostrophe (Couldn't, isn't): the typographic one (U+2019) was in two messages
only, so the same word looked different from one message to the next."""
import os

from helpers import paths as project

# (for app\tools\relevant_tests.py: every file this test reads)
COVERS_FILES = ("app/**/*.py",)


def test_no_typographic_apostrophe(check):
    found = []
    for root, dirs, files in os.walk(os.path.join(project.PROJECT, "app")):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "vendor")]
        for f in files:
            if f.endswith(".py"):
                path = os.path.join(root, f)
                with open(path, encoding="utf-8") as fh:
                    found += [f"{os.path.relpath(path, project.PROJECT)}:{n}" for n, line in enumerate(fh, 1)
                              if "\u2019" in line]
    check("texts: no typographic apostrophe in the app's files (a plain one, as in every other message)",
          not found, found)
