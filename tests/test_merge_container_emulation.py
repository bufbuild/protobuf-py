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

import contextlib
from copy import copy, deepcopy
from math import copysign
from typing import Protocol, TypeVar

import pytest

from protobuf import (
    DescField,
    DescFieldValueEnum,
    DescFieldValueScalar,
    Message,
    Oneof,
    merge_from,
    merge_from_binary as do_merge_from_binary,
)
from protobuf._wire import BinaryWriter, WireType
from protobuf.wkt import Empty, Struct, Value
from tests.gen.enums_pb import Color
from tests.gen.example_pb import User
from tests.gen.messages_pb import ImplicitFields, MixedFields, Recursive
from tests.gen.scalars_pb import Scalars

T = TypeVar("T", bound=Message)


def merge_from_binary(
    target: T, source: T, *, ignore_unknown_fields: bool = False
) -> None:
    do_merge_from_binary(
        target, source.to_binary(), ignore_unknown_fields=ignore_unknown_fields
    )


MERGE = [merge_from, merge_from_binary]


class MergeFunc(Protocol):
    def __call__(
        self, target: T, source: T, *, ignore_unknown_fields: bool = False
    ) -> None: ...


@pytest.mark.parametrize("merge", MERGE)
def test_scalar_overwrite(merge: MergeFunc) -> None:
    msg = MixedFields(explicit_field=10)
    other = MixedFields(explicit_field=42)

    merge(msg, other)
    assert msg.explicit_field == 42


_IMPLICIT_SET = ImplicitFields(
    double_field=1.5,
    float_field=2.5,
    int32_field=3,
    int64_field=4,
    uint32_field=5,
    uint64_field=6,
    sint32_field=7,
    sint64_field=8,
    fixed32_field=9,
    fixed64_field=10,
    sfixed32_field=11,
    sfixed64_field=12,
    bool_field=True,
    string_field="a",
    bytes_field=b"b",
    enum_field=Color.RED,
)


@pytest.mark.parametrize("merge", MERGE)
@pytest.mark.parametrize(
    "field",
    [
        pytest.param(field, id=field.name)
        for field in ImplicitFields.desc().fields
        if isinstance(field.value, (DescFieldValueScalar, DescFieldValueEnum))
    ],
)
def test_implicit_zero_in_source_keeps_target(
    merge: MergeFunc, field: DescField
) -> None:
    msg = deepcopy(_IMPLICIT_SET)
    assert field in msg

    merge(msg, ImplicitFields())
    assert msg[field] == _IMPLICIT_SET[field]


@pytest.mark.parametrize("merge", MERGE)
def test_implicit_set_in_source_overwrites_target(merge: MergeFunc) -> None:
    msg = ImplicitFields(int32_field=1, string_field="keep", enum_field=Color.RED)
    other = ImplicitFields(int32_field=2, enum_field=Color.GREEN)

    merge(msg, other)
    assert msg == ImplicitFields(
        int32_field=2, string_field="keep", enum_field=Color.GREEN
    )


@pytest.mark.parametrize("merge", MERGE)
@pytest.mark.parametrize(
    "field",
    [
        pytest.param(field, id=field.name)
        for field in ImplicitFields.desc().fields
        if field.name in ("float_field", "double_field")
    ],
)
def test_implicit_negative_zero_in_source_overwrites_target(
    merge: MergeFunc, field: DescField
) -> None:
    # Negative zero is not the zero value, so it is set in the source.
    msg = deepcopy(_IMPLICIT_SET)
    other = ImplicitFields()
    other[field] = -0.0

    merge(msg, other)
    assert msg[field] == 0.0
    assert copysign(1, msg[field]) == -1


@pytest.mark.parametrize("merge", MERGE)
def test_mixed_implicit_zero_in_source_keeps_target(merge: MergeFunc) -> None:
    msg = MixedFields(implicit_field=1, implicit_enum_field=MixedFields.E.ONE)
    other = MixedFields(explicit_field=2, repeated_field=["a"])

    merge(msg, other)
    assert msg == MixedFields(
        explicit_field=2,
        implicit_field=1,
        repeated_field=["a"],
        implicit_enum_field=MixedFields.E.ONE,
    )


@pytest.mark.parametrize("merge", MERGE)
def test_nested_implicit_zero_in_source_keeps_target(merge: MergeFunc) -> None:
    msg = User(first_name="a", manager=User(first_name="b", last_name="c"))
    other = User(manager=User(first_name="d"))

    merge(msg, other)
    assert msg == User(first_name="a", manager=User(first_name="d", last_name="c"))


@pytest.mark.parametrize("merge", MERGE)
def test_nested_message_merge(merge: MergeFunc) -> None:
    msg = MixedFields(message_field=MixedFields.Bar(value="hello"))
    nested = MixedFields.Bar(value="world")
    other = MixedFields(message_field=nested)

    merge(msg, other)
    assert msg.message_field is not None
    assert msg.message_field.value == "world"
    nested.value = "changed"
    assert msg.message_field.value == "world"


@pytest.mark.parametrize("merge", MERGE)
def test_nested_message_merge_not_present(merge: MergeFunc) -> None:
    msg = MixedFields()
    nested = MixedFields.Bar(value="world")
    other = MixedFields(message_field=nested)

    merge(msg, other)
    assert msg.message_field is not None
    assert msg.message_field.value == "world"
    nested.value = "changed"
    assert msg.message_field.value == "world"


@pytest.mark.parametrize("merge", MERGE)
def test_oneof_message_merge(merge: MergeFunc) -> None:
    msg = Value(kind=Oneof("struct_value", Struct(fields={"a": Value()})))
    nested = Struct(fields={"b": Value()})
    other = Value(kind=Oneof("struct_value", nested))

    merge(msg, other)
    nested.fields["c"] = Value()
    assert msg == Value(
        kind=Oneof("struct_value", Struct(fields={"a": Value(), "b": Value()}))
    )


@pytest.mark.parametrize("merge", MERGE)
def test_oneof_other_field_overwrite(merge: MergeFunc) -> None:
    msg = Value(kind=Oneof("struct_value", Struct(fields={"a": Value()})))
    other = Value(kind=Oneof("number_value", 1.0))

    merge(msg, other)
    assert msg == Value(kind=Oneof("number_value", 1.0))


@pytest.mark.parametrize("merge", MERGE)
def test_repeated_append(merge: MergeFunc) -> None:
    msg = MixedFields(repeated_field=["a", "b"])
    other = MixedFields(repeated_field=["c", "d"])

    merge(msg, other)
    assert msg.repeated_field == ["a", "b", "c", "d"]


@pytest.mark.parametrize("merge", MERGE)
def test_map_merge(merge: MergeFunc) -> None:
    msg = MixedFields(map_field={"a": 1, "b": 2})
    other = MixedFields(map_field={"b": 99, "c": 3})

    merge(msg, other)
    assert dict(msg.map_field) == {"a": 1, "b": 99, "c": 3}


@pytest.mark.parametrize("merge", MERGE)
def test_merge_empty_data(merge: MergeFunc) -> None:
    msg = MixedFields(explicit_field=42)

    merge(msg, MixedFields())
    assert msg.explicit_field == 42


@pytest.mark.parametrize("merge", MERGE)
def test_unknown_fields_retained(merge: MergeFunc) -> None:
    w = BinaryWriter()
    w.tag(99, WireType.VARINT)
    w.int32(777)
    unknown_data = w.finish()

    msg = MixedFields()
    merge(msg, MixedFields.from_binary(unknown_data))
    assert msg._unknown_fields is not None
    assert 99 in msg._unknown_fields
    msg._unknown_fields[99] = [unknown_data]


@pytest.mark.parametrize("merge", MERGE)
def test_unknown_fields_merged(merge: MergeFunc) -> None:
    w = BinaryWriter()
    w.tag(99, WireType.VARINT)
    w.int32(777)
    unknown_data = w.finish()

    msg = MixedFields()
    # For this test, not important to be a valid field
    msg._get_or_init_unknown_fields()[99] = [b"\x01"]
    merge(msg, MixedFields.from_binary(unknown_data))
    assert msg._unknown_fields is not None
    assert 99 in msg._unknown_fields
    assert msg._unknown_fields[99] == [b"\x01", unknown_data]


@pytest.mark.parametrize("merge", MERGE)
def test_unknown_fields_ignored(merge: MergeFunc) -> None:
    w = BinaryWriter()
    w.tag(99, WireType.VARINT)
    w.int32(777)
    unknown_data = w.finish()

    msg = MixedFields()
    merge(msg, MixedFields.from_binary(unknown_data), ignore_unknown_fields=True)
    assert msg._unknown_fields is None or 99 not in msg._unknown_fields


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(Scalars(), id="empty"),
        pytest.param(Scalars(int32_field=1), id="fields"),
    ],
)
def test_merge_from_other_message_type(source: Message) -> None:
    msg = MixedFields(explicit_field=1)
    with pytest.raises(
        TypeError,
        match="invalid source message type, expected MixedFields, got Scalars",
    ):
        merge_from(msg, source)
    assert msg == MixedFields(explicit_field=1)


@pytest.mark.parametrize("source", [None, 5, b""])
def test_merge_from_not_a_message(source: object) -> None:
    msg = MixedFields(explicit_field=1)
    with pytest.raises(TypeError):
        merge_from(msg, source)  # type: ignore[type-var]  # ty: ignore[invalid-argument-type]
    assert msg == MixedFields(explicit_field=1)


def test_merge_from_self() -> None:
    msg = MixedFields(explicit_field=1, repeated_field=["a"])
    merge_from(msg, msg)
    assert msg == MixedFields(explicit_field=1, repeated_field=["a", "a"])


def test_merge_from_shallow_copy() -> None:
    msg = MixedFields(message_field=MixedFields.Bar(value="x"))
    merge_from(msg, copy(msg))
    assert msg == MixedFields(message_field=MixedFields.Bar(value="x"))


def test_merge_from_shared_nested_message() -> None:
    shared = Recursive()
    msg = Recursive(recursive=shared)
    merge_from(msg, Recursive(recursive=shared))
    assert msg.recursive is shared


@pytest.mark.parametrize("cyclic_target", [False, True])
def test_merge_from_cyclic_message(cyclic_target: bool) -> None:
    source = Recursive()
    source.recursive = source
    msg = Recursive()
    if cyclic_target:
        msg.recursive = msg
    with pytest.raises(RecursionError):
        merge_from(msg, source)


def test_merge_from_source_overriding_class() -> None:
    class ClaimsRecursive(Empty):
        __class__ = property(lambda _self: Recursive)  # type: ignore[assignment]

    # Unsupported, the result is unspecified.
    with contextlib.suppress(Exception):
        merge_from(Recursive(), ClaimsRecursive())  # type: ignore[arg-type]
