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

"""Griffe extensions for the API docs."""

# Loaded by mkdocstrings from its path, not imported as a package.
# ruff: noqa: INP001

from __future__ import annotations

from typing import Any

import griffe


class HideConstructors(griffe.Extension):
    """Hides the constructors of classes that users don't create themselves.

    Removes the `__init__` that griffe generates for dataclasses and the
    `dataclass` label, so the docs show only the class name and its attributes.
    """

    def __init__(self, classes: list[str]) -> None:
        """Creates the extension.

        Args:
            classes: Full paths of the classes, such as
                `protobuf._descriptors.DescMessage`.
        """
        super().__init__()
        self._classes = frozenset(classes)

    def on_class(self, *, cls: griffe.Class, **kwargs: Any) -> None:  # noqa: ARG002
        """Removes the constructor if `cls` is one of the configured classes."""
        if cls.path not in self._classes:
            return
        if "__init__" in cls.members:
            cls.del_member("__init__")
        cls.labels.discard("dataclass")
