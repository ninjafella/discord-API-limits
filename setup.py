import pathlib
import re

from setuptools import find_packages, setup

ROOT = pathlib.Path(__file__).parent

with open(ROOT / "README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

# Single source of truth for the version: discord_limits/__init__.py
version_match = re.search(
    r'^__version__\s*=\s*[\'"]([^\'"]+)[\'"]',
    (ROOT / "discord_limits" / "__init__.py").read_text(encoding="utf-8"),
    re.MULTILINE,
)
if version_match is None:
    raise RuntimeError("Unable to find __version__ in discord_limits/__init__.py")
version = version_match.group(1)

setup(
    name="discord_limits",
    packages=find_packages(
        include=["discord_limits", "discord_limits.paths", "discord_limits.objects"]
    ),
    # py.typed tells type checkers and IDEs to use the library's type hints.
    package_data={"discord_limits": ["py.typed"]},
    version=version,
    description="Make Discord API calls without having to worry about ratelimits.",
    author="ninjafella",
    license="MIT",
    install_requires=["aiolimiter>=1.1.0,<2", "aiohttp>=3.9,<4"],
    extras_require={
        "test": ["pytest>=7.0", "pytest-asyncio>=0.24"],
    },
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/ninjafella/discord-API-limits",
    python_requires=">=3.11",
)
