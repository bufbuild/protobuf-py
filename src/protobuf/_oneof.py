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
from __future__ import annotations

from typing import Final, Generic, Literal, TypeVar, final

from ._native_message import NativeOneofClass

__all__ = ["Oneof"]

# Workaround mypy not correctly inferring literal types as str for the bound.
# Union with empty literal does not change the effective type but allows users
# to type-check with mypy and use Oneof.
# https://github.com/python/mypy/issues/20516
C_co = TypeVar("C_co", bound=str | Literal[""], covariant=True)  # noqa: PYI051
V_co = TypeVar("V_co", covariant=True)


@final
class Oneof(Generic[C_co, V_co]):  # noqa: PLW1641
    """A oneof value with a field name and typed value.

    This class represents a oneof field value in protobuf messages. It combines
    a field name (the field name within the oneof) with its typed value, enabling
    type-safe pattern matching.

    Attributes:
        field: The name of the active oneof field
        value: The typed value for this field

    Examples:
        ```python
        a = Oneof(field="a", value="hello")
        match a:
            case Oneof(field="a", value=v):
                print(f"Got string: {v}")
            case Oneof(field="b", value=v):
                print(f"Got int: {v}")
        # Got string: hello
        ```
    """

    __slots__ = ("field", "value")
    __match_args__ = ("field", "value")

    field: Final[C_co]
    value: Final[V_co]

    def __init__(self, field: C_co, value: V_co) -> None:
        """Initializes a new Oneof.

        Args:
            field: The name of the active oneof field
            value: The typed value for this field
        """
        self.field = field
        self.value = value

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Oneof):
            return self.field == other.field and self.value == other.value
        return False

    def __repr__(self) -> str:
        return f"Oneof(field={self.field!r}, value={self.value!r})"

    def __reduce__(self) -> tuple[type[Oneof[C_co, V_co]], tuple[C_co, V_co]]:
        return (type(self), (self.field, self.value))


if NativeOneofClass is not None:
    # Assigning to globals ensures docs / type checking pick up the rich Python type
    # while runtime uses the native implementation.
    globals()["Oneof"] = NativeOneofClass
