# Configuration file for the Sphinx documentation builder.
# Full list of options: https://www.sphinx-doc.org/en/master/usage/configuration.html
#
# Build locally from the repo root with:
#     python -m sphinx -W -b html docs/source docs/build/html
# (-W turns warnings into errors, matching Read the Docs' fail_on_warning.)

import os
import re
import sys

# -- Path setup --------------------------------------------------------------

# Make the package importable for autodoc without installing it.
ROOT = os.path.abspath("../../")
sys.path.insert(0, ROOT)


# -- Project information -----------------------------------------------------

project = "discord_limits"
author = "ninjafella"
copyright = "2022-present, ninjafella"

# Read the version from discord_limits/__init__.py so it's only defined once.
with open(os.path.join(ROOT, "discord_limits", "__init__.py"), encoding="utf-8") as f:
    release = re.search(r'^__version__\s*=\s*"([^"]+)"', f.read(), re.M).group(1)
version = ".".join(release.split(".")[:2])


# -- General configuration ---------------------------------------------------

extensions = [
    "sphinx.ext.autodoc",  # Pull documentation from docstrings.
    "sphinx.ext.napoleon",  # Understand numpy-style docstrings.
    "sphinx.ext.intersphinx",  # Link to Python's and aiohttp's own docs.
]

# The docstrings are numpy style only.
napoleon_google_docstring = False
napoleon_numpy_docstring = True
# Render "Attributes" sections as a field list inside the class entry. The
# alternative (separate attribute entries) clashes with the attributes autodoc
# finds on the dataclasses' slots, and every field gets documented twice.
napoleon_use_ivar = True
# Turn the types written in docstrings ("int or None", "list of User") into
# links. "type" has to be pinned to the builtin: otherwise Sphinx tries to link
# it to the many model fields called "type" and can't choose between them.
napoleon_preprocess_types = True
napoleon_type_aliases = {"type": ":class:`type`"}

# Keep members in the order they appear in the source (which follows
# Discord's own documentation) rather than alphabetical.
autodoc_member_order = "bysource"
# Types are written in the docstrings, so don't repeat them from the
# annotations. This also keeps the very long model constructors readable.
autodoc_typehints = "none"
# Defaults for every autodoc directive. Undocumented and underscore-prefixed
# (internal) members are left out, so only the public API is published.
autodoc_default_options = {
    "members": True,
    "undoc-members": False,
    "private-members": False,
    "show-inheritance": False,
}

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "aiohttp": ("https://docs.aiohttp.org/en/stable", None),
}

templates_path = ["_templates"]
exclude_patterns = []


# -- Options for HTML output -------------------------------------------------

html_theme = "sphinx_rtd_theme"
# No html_static_path: the _static folder is empty, git doesn't keep empty
# folders, and a missing static path is a warning (an error on Read the Docs).
