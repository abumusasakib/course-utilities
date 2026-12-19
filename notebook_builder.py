import json
from pathlib import Path


class NotebookBuilder:
    """General-purpose programmatic Jupyter Notebook (.ipynb) builder."""

    def __init__(self, python_version="3.8.5"):
        self.nb = {
            "cells": [],
            "metadata": {
                "kernelspec": {
                    "display_name": "Python 3",
                    "language": "python",
                    "name": "python3",
                },
                "language_info": {
                    "name": "python",
                    "version": python_version,
                },
            },
            "nbformat": 4,
            "nbformat_minor": 4,
        }

    def add_markdown(self, text: str):
        """Append a markdown cell."""
        self.nb["cells"].append({
            "cell_type": "markdown",
            "metadata": {},
            "source": [line + "\n" for line in text.splitlines()],
        })
        return self

    def add_code(self, code: str):
        """Append a code cell."""
        self.nb["cells"].append({
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [line + "\n" for line in code.splitlines()],
        })
        return self

    def add_pip_install(self, packages: list, title: str = "Install Dependencies"):
        """Append a Colab/Jupyter !pip install cell."""
        pkg_str = " ".join(packages)
        return self.add_code(f"#@title {title}\n!pip install -q {pkg_str}")

    def save(self, output_path: str):
        """Write the notebook to disk."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(self.nb, f, indent=2)
        return str(out)


def build_from_cells(cells: list, output_path: str, python_version: str = "3.8.5") -> str:
    """Build any notebook from a list of (cell_type, content) tuples or dicts."""
    builder = NotebookBuilder(python_version=python_version)
    for item in cells:
        if isinstance(item, dict):
            ctype = item.get("type", "code")
            content = item.get("content", "")
        else:
            ctype, content = item
        if ctype == "markdown":
            builder.add_markdown(content)
        else:
            builder.add_code(content)
    return builder.save(output_path)
