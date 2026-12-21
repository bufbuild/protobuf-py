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

"""Native methods must accept the same arguments as their pure counterparts."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any

import pytest

from protobuf import Message
from protobuf._native_message import NativeMessageClass

if TYPE_CHECKING:
    from collections.abc import Callable

    from tests._implementation import Implementation

# Slots whose native signature inspect can't see: PyO3 checks the arguments
# at call time instead.
_SKIP = frozenset({"__new__", "__init__"})


def _normalize(sig: inspect.Signature) -> list[tuple[str, Any, object]]:
    params = list(sig.parameters.values())
    if params and params[0].name in ("self", "cls"):
        params = params[1:]
    return [
        (
            # Only keyword-addressable names are part of the contract.
            p.name
            if p.kind
            in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
            else "",
            p.kind,
            p.default,
        )
        for p in params
    ]


def _python_signature(func: Callable[..., Any]) -> inspect.Signature:
    if isinstance(func, classmethod):
        func = func.__func__
    return inspect.signature(func, eval_str=False)


def test_native_message_signatures(marshaler_implementation: Implementation) -> None:
    if marshaler_implementation != "native" or NativeMessageClass is None:
        pytest.skip("compares native methods against pure ones")
    names = sorted(
        name
        for name, value in vars(NativeMessageClass).items()
        if name in vars(Message) and name not in _SKIP and callable(value)
    )
    assert "from_binary" in names
    for name in names:
        # Bound native classmethods have already dropped cls.
        native = inspect.signature(getattr(NativeMessageClass, name))
        python = _python_signature(vars(Message)[name])
        assert _normalize(native) == _normalize(python), name
