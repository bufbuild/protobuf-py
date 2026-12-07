# Copyright (c) 2025-2026 Buf Technologies, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Checks that the metadata of the packages in this repository stays in sync."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent
_ROOT_PYPROJECT = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

# Directories of the packages released together to PyPI.
_RELEASED = [
    ".",
    "packages/protobuf-py",
    "packages/protobuf-py-ext",
    "packages/protoc-gen-py",
]
_WORKSPACE = [".", *_ROOT_PYPROJECT["tool"]["uv"]["workspace"]["members"]]

_PYTHON_VERSION_PREFIX = "Programming Language :: Python :: 3."
_STATUS_PREFIX = "Development Status :: "


def _project(directory: str) -> dict[str, Any]:
    return tomllib.loads(
        (_ROOT / directory / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]


def _minimum_minor(project: dict[str, Any]) -> int:
    return int(project["requires-python"].removeprefix(">=3."))


_MINIMUM_MINOR = _minimum_minor(_project("."))
_PYTHON_VERSIONS = [
    classifier
    for classifier in _project(".")["classifiers"]
    if classifier.startswith(_PYTHON_VERSION_PREFIX)
]


def test_released_packages_are_workspace_members() -> None:
    assert set(_RELEASED) <= set(_WORKSPACE)


@pytest.mark.parametrize("directory", _WORKSPACE)
def test_requires_python(directory: str) -> None:
    assert _minimum_minor(_project(directory)) == _MINIMUM_MINOR


def test_lint_target_version() -> None:
    assert _ROOT_PYPROJECT["tool"]["ruff"]["target-version"] == f"py3{_MINIMUM_MINOR}"


def test_python_version_classifiers_start_at_minimum() -> None:
    assert _PYTHON_VERSIONS[0] == f"{_PYTHON_VERSION_PREFIX}{_MINIMUM_MINOR}"


@pytest.mark.parametrize("directory", _RELEASED)
def test_python_version_classifiers(directory: str) -> None:
    classifiers = _project(directory)["classifiers"]
    versions = [c for c in classifiers if c.startswith(_PYTHON_VERSION_PREFIX)]
    assert versions == _PYTHON_VERSIONS


@pytest.mark.parametrize("directory", _RELEASED)
def test_version(directory: str) -> None:
    assert _project(directory)["version"] == _project(".")["version"]


@pytest.mark.parametrize("directory", _RELEASED)
def test_development_status(directory: str) -> None:
    project = _project(directory)
    major = int(project["version"].split(".")[0])
    expected = "4 - Beta" if major == 0 else "5 - Production/Stable"
    statuses = [c for c in project["classifiers"] if c.startswith(_STATUS_PREFIX)]
    assert statuses == [f"{_STATUS_PREFIX}{expected}"]


@pytest.mark.parametrize("directory", _RELEASED)
def test_description(directory: str) -> None:
    assert _project(directory)["description"].strip()


@pytest.mark.parametrize("directory", _RELEASED)
def test_readme(directory: str) -> None:
    readme = _ROOT / directory / _project(directory)["readme"]
    assert readme.read_text(encoding="utf-8").strip()
