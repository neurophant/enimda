"""Python examples of the README run as written"""

import re
import shutil
import textwrap
from pathlib import Path

import pytest

from .conftest import FILES

README = Path(__file__).parent.parent / "README.md"
EXAMPLE = re.compile(r"^```python\n(.*?)^```\n", re.M | re.S)
FRAME = (12, 72, 9, 80)  # borders of tests/anima/bordered.gif


def examples():
    text = README.read_text(encoding="utf-8")
    blocks = EXAMPLE.findall(text)
    assert blocks, "no python examples found in the README"
    return blocks


@pytest.mark.parametrize("block", examples(), ids=range(len(examples())))
def test_readme_example(block, tmp_path, monkeypatch):
    shutil.copy(FILES / "anima" / "bordered.gif", tmp_path / "test.gif")
    shutil.copy(FILES / "fixed" / "bordered.jpg", tmp_path / "test.jpg")
    monkeypatch.chdir(tmp_path)
    namespace = {}

    exec(textwrap.dedent(block), namespace)

    if "borders" in namespace:
        assert tuple(namespace["borders"]) == FRAME
