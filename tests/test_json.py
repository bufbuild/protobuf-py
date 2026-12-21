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
import json
import math
import re
from typing import TYPE_CHECKING, Any, Self, cast

import pytest

from protobuf import (
    Message,
    Oneof,
    Registry,
    message_from_json_value,
    message_to_json_value,
)
from protobuf.wkt import (
    Any as AnyMsg,
    Duration,
    Empty,
    ListValue,
    Struct,
    Timestamp,
    Value,
)

from .gen.enums_pb import ClosedColor, Color, EnumMessage
from .gen.json_enum_names_pb import JsonEnumNames, Season
from .gen.json_names_pb import JsonNames
from .gen.lists_pb import Lists
from .gen.maps_pb import Maps
from .gen.messages_pb import ExplicitFields, ImplicitFields, MixedFields, Recursive
from .gen.oneofs_pb import Oneofs
from .gen.scalars_pb import Scalars

if TYPE_CHECKING:
    from collections.abc import Callable


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        pytest.param(
            Scalars(
                double_field=1.5,
                float_field=2.5,
                int32_field=42,
                int64_field=123456789,
                uint32_field=100,
                uint64_field=9876543210,
                sint32_field=-7,
                sint64_field=-999,
                fixed32_field=300,
                fixed64_field=400,
                sfixed32_field=-50,
                sfixed64_field=-60,
                bool_field=True,
                string_field="hello",
                bytes_field=b"test",
            ),
            {
                "doubleField": 1.5,
                "floatField": 2.5,
                "int32Field": 42,
                "int64Field": "123456789",
                "uint32Field": 100,
                "uint64Field": "9876543210",
                "sint32Field": -7,
                "sint64Field": "-999",
                "fixed32Field": 300,
                "fixed64Field": "400",
                "sfixed32Field": -50,
                "sfixed64Field": "-60",
                "boolField": True,
                "stringField": "hello",
                "bytesField": "dGVzdA==",
            },
            id="Scalars",
        ),
        pytest.param(
            EnumMessage(
                color_field=Color.GREEN,
                closed_color_field=ClosedColor.RED,
                color_list=[Color.RED, Color.BLUE, Color(99)],
                closed_color_list=[ClosedColor.GREEN, ClosedColor.BLUE],
                string_to_color={"x": Color.GREEN},
                string_to_closed_color={"y": ClosedColor.RED},
            ),
            {
                "colorField": "COLOR_GREEN",
                "closedColorField": "CLOSED_COLOR_RED",
                "colorList": ["COLOR_RED", "COLOR_BLUE", 99],
                "closedColorList": ["CLOSED_COLOR_GREEN", "CLOSED_COLOR_BLUE"],
                "stringToColor": {"x": "COLOR_GREEN"},
                "stringToClosedColor": {"y": "CLOSED_COLOR_RED"},
            },
            id="EnumMessage",
        ),
        pytest.param(
            Lists(
                double_list=[1.5, 2.5],
                float_list=[3.5, 4.5],
                int32_list=[1, -2],
                int64_list=[3, -4],
                uint32_list=[5, 6],
                uint64_list=[7, 8],
                sint32_list=[-9, 10],
                sint64_list=[-11, 12],
                fixed32_list=[13, 14],
                fixed64_list=[15, 16],
                sfixed32_list=[-17, 18],
                sfixed64_list=[-19, 20],
                bool_list=[True, False],
                string_list=["a", "b"],
                bytes_list=[b"x", b"y"],
                enum_list=[Color.RED, Color.GREEN],
                msg_list=[Lists.Msg(value="one")],
                recursive_list=[Lists(int32_list=[99])],
            ),
            {
                "doubleList": [1.5, 2.5],
                "floatList": [3.5, 4.5],
                "int32List": [1, -2],
                "int64List": ["3", "-4"],
                "uint32List": [5, 6],
                "uint64List": ["7", "8"],
                "sint32List": [-9, 10],
                "sint64List": ["-11", "12"],
                "fixed32List": [13, 14],
                "fixed64List": ["15", "16"],
                "sfixed32List": [-17, 18],
                "sfixed64List": ["-19", "20"],
                "boolList": [True, False],
                "stringList": ["a", "b"],
                "bytesList": ["eA==", "eQ=="],
                "enumList": ["COLOR_RED", "COLOR_GREEN"],
                "msgList": [{"value": "one"}],
                "recursiveList": [{"int32List": [99]}],
            },
            id="Lists",
        ),
        pytest.param(
            Maps(
                int32_to_int32={1: 2},
                int64_to_int64={3: 4},
                uint32_to_uint32={5: 6},
                uint64_to_uint64={7: 8},
                sint32_to_sint32={-1: -2},
                sint64_to_sint64={-3: -4},
                fixed32_to_fixed32={9: 10},
                fixed64_to_fixed64={11: 12},
                sfixed32_to_sfixed32={-5: -6},
                sfixed64_to_sfixed64={-7: -8},
                bool_to_bool={True: False},
                string_to_string={"k": "v"},
                string_to_float={"f": 1.5},
                string_to_double={"d": 2.5},
                string_to_bytes={"b": b"hi"},
                string_to_enum={"e": Color.RED},
                string_to_msg={"m": Maps.Msg(value="nested")},
                int32_to_enum={1: Color.GREEN},
                int32_to_msg={2: Maps.Msg(value="by_int")},
                bool_to_msg={True: Maps.Msg(value="by_bool")},
                string_to_recursive={"r": Maps(string_to_string={"inner": "value"})},
            ),
            {
                "int32ToInt32": {"1": 2},
                "int64ToInt64": {"3": "4"},
                "uint32ToUint32": {"5": 6},
                "uint64ToUint64": {"7": "8"},
                "sint32ToSint32": {"-1": -2},
                "sint64ToSint64": {"-3": "-4"},
                "fixed32ToFixed32": {"9": 10},
                "fixed64ToFixed64": {"11": "12"},
                "sfixed32ToSfixed32": {"-5": -6},
                "sfixed64ToSfixed64": {"-7": "-8"},
                "boolToBool": {"true": False},
                "stringToString": {"k": "v"},
                "stringToFloat": {"f": 1.5},
                "stringToDouble": {"d": 2.5},
                "stringToBytes": {"b": "aGk="},
                "stringToEnum": {"e": "COLOR_RED"},
                "stringToMsg": {"m": {"value": "nested"}},
                "int32ToEnum": {"1": "COLOR_GREEN"},
                "int32ToMsg": {"2": {"value": "by_int"}},
                "boolToMsg": {"true": {"value": "by_bool"}},
                "stringToRecursive": {"r": {"stringToString": {"inner": "value"}}},
            },
            id="Maps",
        ),
        pytest.param(
            ExplicitFields(
                double_field=1.5,
                float_field=2.5,
                int32_field=42,
                int64_field=100,
                uint32_field=200,
                uint64_field=300,
                sint32_field=-10,
                sint64_field=-20,
                fixed32_field=400,
                fixed64_field=500,
                sfixed32_field=-30,
                sfixed64_field=-40,
                bool_field=True,
                string_field="hello",
                bytes_field=b"world",
                enum_field=Color.BLUE,
                message_field=ExplicitFields.Msg(value="nested"),
                oneof_group=Oneof(field="oneof_string", value="picked"),
            ),
            {
                "doubleField": 1.5,
                "floatField": 2.5,
                "int32Field": 42,
                "int64Field": "100",
                "uint32Field": 200,
                "uint64Field": "300",
                "sint32Field": -10,
                "sint64Field": "-20",
                "fixed32Field": 400,
                "fixed64Field": "500",
                "sfixed32Field": -30,
                "sfixed64Field": "-40",
                "boolField": True,
                "stringField": "hello",
                "bytesField": "d29ybGQ=",
                "enumField": "COLOR_BLUE",
                "messageField": {"value": "nested"},
                "oneofString": "picked",
            },
            id="ExplicitFields",
        ),
        pytest.param(
            ImplicitFields(
                double_field=1.5,
                float_field=2.5,
                int32_field=42,
                int64_field=100,
                uint32_field=200,
                uint64_field=300,
                sint32_field=-10,
                sint64_field=-20,
                fixed32_field=400,
                fixed64_field=500,
                sfixed32_field=-30,
                sfixed64_field=-40,
                bool_field=True,
                string_field="hello",
                bytes_field=b"world",
                enum_field=Color.RED,
                repeated_field=["a", "b"],
                map_field={"k": 1},
            ),
            {
                "doubleField": 1.5,
                "floatField": 2.5,
                "int32Field": 42,
                "int64Field": "100",
                "uint32Field": 200,
                "uint64Field": "300",
                "sint32Field": -10,
                "sint64Field": "-20",
                "fixed32Field": 400,
                "fixed64Field": "500",
                "sfixed32Field": -30,
                "sfixed64Field": "-40",
                "boolField": True,
                "stringField": "hello",
                "bytesField": "d29ybGQ=",
                "enumField": "COLOR_RED",
                "repeatedField": ["a", "b"],
                "mapField": {"k": 1},
            },
            id="ImplicitFields",
        ),
        pytest.param(
            MixedFields(
                explicit_field=1,
                implicit_field=2,
                repeated_field=["a"],
                message_field=MixedFields.Bar(value="bar"),
                field_with_default=99,
                map_field={"k": 42},
                oneof_group=Oneof(field="oneof_field", value="choice"),
                implicit_enum_field=MixedFields.E.ONE,
                explicit_enum_field=MixedFields.E.TWO,
            ),
            {
                "explicitField": 1,
                "implicitField": 2,
                "repeatedField": ["a"],
                "messageField": {"value": "bar"},
                "fieldWithDefault": 99,
                "mapField": {"k": 42},
                "oneofField": "choice",
                "implicitEnumField": "ONE",
                "explicitEnumField": "TWO",
            },
            id="MixedFields",
        ),
        pytest.param(
            Oneofs(
                scalars=Oneof(field="string_field", value="hello"),
                single=Oneof(field="only_field", value="only"),
                mixed=Oneof(field="msg_field", value=Oneofs.Msg(value="nested")),
            ),
            {
                "stringField": "hello",
                "onlyField": "only",
                "msgField": {"value": "nested"},
            },
            id="Oneofs",
        ),
        pytest.param(
            JsonNames(
                scalar_field=42,
                repeated_field=["a", "b"],
                map_field={"x": 1},
                enum_field=Color.RED,
                msg_field=JsonNames.Msg(value="hi"),
                value=Oneof(field="oneof_string", value="hello"),
            ),
            {
                "scalarFieldJsonName": 42,
                "repeatedFieldJsonName": ["a", "b"],
                "mapFieldJsonName": {"x": 1},
                "enumFieldJsonName": "COLOR_RED",
                "msgFieldJsonName": {"value": "hi"},
                "oneofStringJsonName": "hello",
            },
            id="JsonNames",
        ),
        pytest.param(
            JsonEnumNames(
                season_field=Season.SPRING,
                repeated_field=[Season.SUMMER, Season.FALL],
                map_field={"a": Season.SPRING, "b": Season.UNSPECIFIED},
            ),
            {
                "seasonField": "primavera",
                "repeatedField": ["estate", "SEASON_FALL"],
                "mapField": {"a": "primavera", "b": "SEASON_UNSPECIFIED"},
            },
            id="JsonEnumNames",
        ),
    ],
)
def test_json(message: Message, expected: Any) -> None:
    _test_roundtrip(message, expected)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        pytest.param(
            ImplicitFields(),
            {
                "doubleField": 0.0,
                "floatField": 0.0,
                "int32Field": 0,
                "int64Field": "0",
                "uint32Field": 0,
                "uint64Field": "0",
                "sint32Field": 0,
                "sint64Field": "0",
                "fixed32Field": 0,
                "fixed64Field": "0",
                "sfixed32Field": 0,
                "sfixed64Field": "0",
                "boolField": False,
                "stringField": "",
                "bytesField": "",
                "enumField": "COLOR_UNSPECIFIED",
                "repeatedField": [],
                "mapField": {},
            },
            id="ImplicitFields",
        ),
        pytest.param(ExplicitFields(), {}, id="ExplicitFields"),
    ],
)
def test_always_emit_implicit(message: Message, expected: Any) -> None:
    _test_roundtrip(message, expected, always_emit_implicit=True)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        pytest.param(
            EnumMessage(
                color_field=Color.GREEN,
                color_list=[Color.RED, Color.GREEN],
                string_to_color={"a": Color.RED, "b": Color.GREEN},
            ),
            {"colorField": 2, "colorList": [1, 2], "stringToColor": {"a": 1, "b": 2}},
            id="known_values",
        ),
        pytest.param(
            EnumMessage(color_field=Color(99)), {"colorField": 99}, id="unknown_value"
        ),
        pytest.param(
            JsonEnumNames(season_field=Season.SPRING),
            {"seasonField": 1},
            id="custom_json_name",
        ),
    ],
)
def test_print_enums_as_ints(message: Message, expected: Any) -> None:
    _test_roundtrip(message, expected, print_enums_as_ints=True)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        pytest.param(
            JsonNames(
                scalar_field=42,
                repeated_field=["a", "b"],
                map_field={"x": 1},
                enum_field=Color.RED,
                msg_field=JsonNames.Msg(value="hi"),
                value=Oneof(field="oneof_string", value="hello"),
            ),
            {
                "scalar_field": 42,
                "repeated_field": ["a", "b"],
                "map_field": {"x": 1},
                "enum_field": "COLOR_RED",
                "msg_field": {"value": "hi"},
                "oneof_string": "hello",
            },
            id="JsonNames",
        ),
        pytest.param(
            MixedFields(
                explicit_field=1,
                repeated_field=["a"],
                message_field=MixedFields.Bar(value="bar"),
                map_field={"k": 42},
                oneof_group=Oneof(field="oneof_field", value="choice"),
            ),
            {
                "explicit_field": 1,
                "repeated_field": ["a"],
                "message_field": {"value": "bar"},
                "map_field": {"k": 42},
                "oneof_field": "choice",
            },
            id="MixedFields",
        ),
    ],
)
def test_use_proto_field_name(message: Message, expected: Any) -> None:
    _test_roundtrip(message, expected, use_proto_field_name=True)


@pytest.mark.parametrize(
    "json_str",
    [
        pytest.param("+/8=", id="std/padded"),
        pytest.param("+/8", id="std/unpadded"),
        pytest.param("-_8=", id="url/padded"),
        pytest.param("-_8", id="url/unpadded"),
        pytest.param("+_8=", id="mixed/padded"),
        pytest.param("-/8", id="mixed/unpadded"),
    ],
)
def test_bytes_from_json(json_str: str) -> None:
    msg = Scalars.from_json(json.dumps({"bytesField": json_str}))
    assert msg.bytes_field == b"\xfb\xff"


def test_from_json_unknown_field() -> None:
    with pytest.raises(ValueError, match="is unknown"):
        Scalars.from_json(json.dumps({"notAKnownField": "abc"}))


def test_from_json_ignore_unknown_fields() -> None:
    msg = Scalars.from_json(
        json.dumps({"notAKnownField": "abc"}), ignore_unknown_fields=True
    )
    assert msg == Scalars()


@pytest.mark.parametrize(
    ("data", "ignore_unknown_fields"),
    [
        pytest.param(b'{"int32Field":\xff}', False, id="invalid"),
        pytest.param(bytearray(b'{"int32Field":\xff}'), False, id="bytearray"),
        pytest.param(b'{"notAKnownField":"\xff"}', True, id="skipped"),
        pytest.param(b'{"stringField":"\xed\xa0\x80"}', False, id="surrogate"),
        pytest.param("{}".encode("utf-16"), False, id="utf-16 with BOM"),
    ],
)
def test_from_json_bytes_not_utf8(
    data: bytes | bytearray, ignore_unknown_fields: bool
) -> None:
    with pytest.raises(UnicodeDecodeError):
        Scalars.from_json(data, ignore_unknown_fields=ignore_unknown_fields)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"\xef\xbb\xbf{}", id="utf-8 BOM"),
        pytest.param("{}".encode("utf-16-le"), id="utf-16"),
        pytest.param("{}".encode("utf-32-be"), id="utf-32"),
    ],
)
def test_from_json_bytes_only_utf8(data: bytes) -> None:
    with pytest.raises(json.JSONDecodeError):
        Scalars.from_json(data)


@pytest.mark.parametrize(
    ("data", "ignore_unknown_fields"),
    [
        pytest.param('{"doubleField": NaN}', False, id="NaN"),
        pytest.param('{"doubleField": -Infinity}', False, id="-Infinity"),
        pytest.param('{"notAKnownField": Infinity}', True, id="unknown field"),
    ],
)
def test_from_json_bare_constant(data: str, ignore_unknown_fields: bool) -> None:
    with pytest.raises(json.JSONDecodeError):
        Scalars.from_json(data, ignore_unknown_fields=ignore_unknown_fields)


@pytest.mark.parametrize(
    ("data", "ignore_unknown_fields"),
    [
        pytest.param('{"stringField": "\\ud800"}', False, id="high"),
        pytest.param('{"stringField": "a\\udc00"}', False, id="low"),
        pytest.param('{"notAKnownField": "\\ud800"}', True, id="unknown field"),
    ],
)
def test_from_json_unpaired_surrogate(data: str, ignore_unknown_fields: bool) -> None:
    with pytest.raises(json.JSONDecodeError):
        Scalars.from_json(data.encode(), ignore_unknown_fields=ignore_unknown_fields)


@pytest.mark.parametrize(
    "message",
    [
        pytest.param(Scalars(string_field="\ud800"), id="high"),
        pytest.param(Scalars(string_field="a\udc00"), id="low"),
        pytest.param(Lists(string_list=["ok", "\ud800"]), id="list"),
        pytest.param(Maps(string_to_string={"\ud800": "v"}), id="map key"),
    ],
)
def test_to_json_unpaired_surrogate(message: Message) -> None:
    with pytest.raises(UnicodeEncodeError, match="surrogates not allowed"):
        message.to_json()


def test_to_json_paired_surrogates() -> None:
    msg = Scalars(string_field="\U0001f600")
    assert Scalars.from_json(msg.to_json()) == msg


def test_from_json_paired_surrogates() -> None:
    msg = Scalars.from_json(b'{"stringField": "\\ud83d\\ude00"}')
    assert msg.string_field == "\U0001f600"


def test_from_json_negative_zero() -> None:
    msg = Scalars.from_json('{"doubleField": -0, "floatField": -0, "int32Field": -0}')
    assert math.copysign(1, msg.double_field) == -1
    assert math.copysign(1, msg.float_field) == -1
    assert type(msg.int32_field) is int


def test_from_json_negative_zero_enum() -> None:
    msg = EnumMessage.from_json('{"colorField": -0}')
    assert msg.color_field == Color(0)


@pytest.mark.parametrize(
    ("depth", "valid"),
    [pytest.param(200, True, id="at limit"), pytest.param(201, False, id="past limit")],
)
def test_from_json_skipped_value_depth(depth: int, valid: bool) -> None:
    # An ignored field whose innermost value is nested depth levels down.
    data = '{"notAKnownField": ' + "[" * depth + "1" + "]" * depth + "}"
    if valid:
        assert Scalars.from_json(data, ignore_unknown_fields=True) == Scalars()
    else:
        with pytest.raises(json.JSONDecodeError):
            Scalars.from_json(data, ignore_unknown_fields=True)


def test_from_json_enum_declared_name_with_custom_json_name() -> None:
    """A value with a custom JSON name must still parse from its declared name."""
    json_obj: dict[str, Any] = {"seasonField": "SEASON_SPRING"}
    msg = JsonEnumNames.from_json(json.dumps(json_obj))
    assert msg.season_field == Season.SPRING
    msg = message_from_json_value(JsonEnumNames, json_obj)
    assert msg.season_field == Season.SPRING


def test_from_json_enum_unknown_custom_json_name() -> None:
    msg_type = JsonEnumNames
    with pytest.raises(ValueError, match="cannot decode"):
        msg_type.from_json(json.dumps({"seasonField": "inverno"}))
    msg = msg_type.from_json(
        json.dumps({"seasonField": "inverno"}), ignore_unknown_fields=True
    )
    assert msg == msg_type()


# Range and overflow errors (e.g. int32 too large, float32 overflow) are
# covered by the conformance suite. These cases focus on type mismatches
# and parse failures.
@pytest.mark.parametrize(
    ("json_obj", "exc_type", "match"),
    [
        ({"doubleField": ""}, ValueError, "invalid float/double value"),
        ({"doubleField": "\u0661.\u0665"}, ValueError, "invalid float/double value"),
        ({"floatField": "\uff11\uff12"}, ValueError, "invalid float/double value"),
        ({"doubleField": "1_000"}, ValueError, "invalid float/double value"),
        ({"doubleField": "1_0.5"}, ValueError, "invalid float/double value"),
        (
            {"doubleField": "-1.89769e+308"},
            ValueError,
            "unexpected infinite/NaN number",
        ),
        ({"bytesField": "not base 64"}, ValueError, "invalid base64 data"),
        ({"int32Field": "abc"}, ValueError, "invalid integer value"),
        ({"int32Field": "\u0661\u0662\u0663"}, ValueError, "invalid integer value"),
        ({"int64Field": "\uff11\uff12\uff13"}, ValueError, "invalid integer value"),
        ({"int32Field": "1_000"}, ValueError, "invalid integer value"),
        ({"int64Field": "1_000"}, ValueError, "invalid integer value"),
        ({"int64Field": "1_0.0"}, ValueError, "invalid integer value"),
        ({"int32Field": True}, ValueError, "unexpected json type"),
        ({"int32Field": {}}, ValueError, "unexpected json type"),
        ({"int32Field": []}, ValueError, "unexpected json type"),
    ],
)
def test_from_json_singular_scalar_error(
    json_obj: dict[str, Any], exc_type: type[Exception], match: str | None
) -> None:
    with pytest.raises(exc_type, match=match):
        Scalars.from_json(json.dumps(json_obj))


@pytest.mark.parametrize(
    ("json_obj", "exc_type", "match"),
    [
        ({"int32List": "abc"}, ValueError, "expected list got"),
        ({"int32List": 123}, ValueError, "expected list got"),
        ({"int32List": True}, ValueError, "expected list got"),
        ({"int32List": {"x": 1}}, ValueError, "expected list got"),
        ({"int32List": [1, None]}, ValueError, "unexpected null value for list item"),
        ({"int32List": ["abc"]}, ValueError, "invalid integer value"),
        ({"int32List": [True]}, ValueError, "unexpected json type"),
        ({"int32List": [{}]}, ValueError, "unexpected json type"),
        ({"int32List": [[]]}, ValueError, "unexpected json type"),
    ],
)
def test_from_json_repeated_scalar_error(
    json_obj: dict[str, Any], exc_type: type[Exception], match: str
) -> None:
    with pytest.raises(exc_type, match=match):
        Lists.from_json(json.dumps(json_obj))


@pytest.mark.parametrize("value", [True, "NONEXISTENT", {}, []])
def test_from_json_singular_enum_error(value: Any) -> None:
    with pytest.raises(ValueError, match="cannot decode"):
        EnumMessage.from_json(json.dumps({"colorField": value}))


@pytest.mark.parametrize(
    ("json_obj", "exc_type", "match"),
    [
        ({"colorList": "abc"}, ValueError, "expected list got"),
        ({"colorList": 123}, ValueError, "expected list got"),
        ({"colorList": True}, ValueError, "expected list got"),
        ({"colorList": {}}, ValueError, "expected list got"),
        ({"colorList": [1, None]}, ValueError, "unexpected null value"),
        ({"colorList": [True]}, ValueError, "cannot decode"),
        ({"colorList": ["NONEXISTENT"]}, ValueError, "cannot decode"),
        ({"colorList": [{}]}, ValueError, "cannot decode"),
        ({"colorList": [[]]}, ValueError, "cannot decode"),
    ],
)
def test_from_json_repeated_enum_error(
    json_obj: dict[str, Any], exc_type: type[Exception], match: str
) -> None:
    with pytest.raises(exc_type, match=match):
        EnumMessage.from_json(json.dumps(json_obj))


_LONG = "s" * 31


@pytest.mark.parametrize(
    ("message_type", "json_str", "expected"),
    [
        (ExplicitFields, '{"messageField": [1, {"a": 2}]}', "from JSON: Array(2)"),
        (ExplicitFields, f'{{"messageField": "{_LONG}"}}', "from JSON: string"),
        (ExplicitFields, '{"messageField": null, "a": 1}', "key: 'a' is unknown"),
        (EnumMessage, '{"colorList": ["NONEXISTENT"]}', 'from JSON: "NONEXISTENT"'),
        (EnumMessage, '{"colorList": [{"a": 1}]}', "from JSON: object"),
        (EnumMessage, '{"colorList": [true]}', "from JSON: true"),
        (Scalars, '{"int32Field": "abc"}', 'invalid integer value: "abc"'),
        (Scalars, '{"int32Field": " 1"}', 'invalid integer value: " 1"'),
        (Scalars, '{"int32Field": 1.5}', "non-integer float: 1.5"),
        (Scalars, '{"doubleField": "a\\"b"}', 'invalid float/double value: "a\\"b"'),
        (
            Scalars,
            f'{{"doubleField": "{_LONG}"}}',
            "invalid float/double value: string",
        ),
        (Scalars, '{"floatField": 1e300}', "float value out of range: 1e+300"),
        (Maps, '{"boolToBool": {"maybe": true}}', 'bool map key value "maybe"'),
        (Struct, "[1]", "from JSON: Array(1)"),
        (ListValue, '{"a": 1}', "from JSON: object"),
        (Timestamp, '{"a": 1}', "from JSON: object"),
        (Duration, '"1x"', 'from JSON: "1x"'),
        (Duration, f'"{_LONG}"', "from JSON: string"),
        (AnyMsg, '{"@type": 1}', "@type is invalid: 1"),
        (AnyMsg, '{"value": 1}', "@type is invalid: null"),
    ],
)
def test_from_json_error_formats_value(
    message_type: type[Message], json_str: str, expected: str
) -> None:
    with pytest.raises(ValueError, match=re.escape(expected)):
        message_type.from_json(json_str)
    with pytest.raises(ValueError, match=re.escape(expected)):
        message_from_json_value(message_type, json.loads(json_str))


@pytest.mark.parametrize("value", ["abc", [], True, 123])
def test_from_json_singular_message_error(value: Any) -> None:
    with pytest.raises(ValueError, match="cannot decode"):
        ExplicitFields.from_json(json.dumps({"messageField": value}))


def test_from_json_singular_message_nested_error() -> None:
    with pytest.raises(ValueError, match="expected string got"):
        ExplicitFields.from_json(json.dumps({"messageField": {"value": 123}}))


@pytest.mark.parametrize(
    ("json_obj", "exc_type", "match"),
    [
        ({"msgList": "abc"}, ValueError, "expected list got"),
        ({"msgList": 123}, ValueError, "expected list got"),
        ({"msgList": {}}, ValueError, "expected list got"),
        ({"msgList": [None]}, ValueError, "unexpected null value"),
        ({"msgList": [{"value": 123}]}, ValueError, "expected string got"),
    ],
)
def test_from_json_repeated_message_error(
    json_obj: dict[str, Any], exc_type: type[Exception], match: str
) -> None:
    with pytest.raises(exc_type, match=match):
        Lists.from_json(json.dumps(json_obj))


@pytest.mark.parametrize(
    ("json_obj", "exc_type", "match"),
    [
        ({"int32ToInt32": "abc"}, ValueError, "expected dict got"),
        ({"int32ToInt32": []}, ValueError, "expected dict got"),
        ({"int32ToInt32": 123}, ValueError, "expected dict got"),
        ({"int32ToInt32": True}, ValueError, "expected dict got"),
        (
            {"int32ToInt32": {"123": None}},
            ValueError,
            "unexpected null value for map value",
        ),
        ({"int32ToInt32": {"not-an-int32": 123}}, ValueError, "invalid integer value"),
        (
            {"int32ToInt32": {"123": "not-an-int32"}},
            ValueError,
            "invalid integer value",
        ),
    ],
)
def test_from_json_map_error(
    json_obj: dict[str, Any], exc_type: type[Exception], match: str
) -> None:
    with pytest.raises(exc_type, match=match):
        Maps.from_json(json.dumps(json_obj))


# Inclusive bounds of each integer range, keyed by the name used in
# "out of range for <name>" errors.
_INT_RANGES = {
    "int32": (-(2**31), 2**31 - 1),
    "uint32": (0, 2**32 - 1),
    "int64": (-(2**63), 2**63 - 1),
    "uint64": (0, 2**64 - 1),
}
# Each integer type and the range it is checked against.
_INT_TYPES = {
    "int32": "int32",
    "sint32": "int32",
    "sfixed32": "int32",
    "uint32": "uint32",
    "fixed32": "uint32",
    "int64": "int64",
    "sint64": "int64",
    "sfixed64": "int64",
    "uint64": "uint64",
    "fixed64": "uint64",
}


def _range_edges(range_name: str) -> list[tuple[int, bool]]:
    lo, hi = _INT_RANGES[range_name]
    return [(lo, True), (hi, True), (lo - 1, False), (hi + 1, False)]


_INT_TYPE_EDGES = [
    (int_type, value, in_range)
    for int_type, range_name in _INT_TYPES.items()
    for value, in_range in _range_edges(range_name)
]


@pytest.mark.parametrize("quoted", [False, True])
@pytest.mark.parametrize(("int_type", "value", "in_range"), _INT_TYPE_EDGES)
def test_from_json_scalar_int_range(
    int_type: str, value: int, in_range: bool, quoted: bool
) -> None:
    text = json.dumps({f"{int_type}Field": str(value) if quoted else value})
    if not in_range:
        with pytest.raises(
            ValueError, match=f"out of range for {_INT_TYPES[int_type]}"
        ):
            Scalars.from_json(text)
        return
    msg = Scalars.from_json(text)
    assert getattr(msg, f"{int_type}_field") == value
    assert Scalars.from_binary(msg.to_binary()) == msg


@pytest.mark.parametrize("value", [3.5e38, -3.5e38, "3.5e38", 10**39])
def test_from_json_float_out_of_range(value: float | str) -> None:
    with pytest.raises(ValueError, match="float value out of range"):
        Scalars.from_json(json.dumps({"floatField": value}))


@pytest.mark.parametrize("field", ["floatField", "doubleField"])
def test_from_json_float_integer_too_large(field: str) -> None:
    value = 10**400
    with pytest.raises(ValueError, match="int too large to convert to float"):
        Scalars.from_json(json.dumps({field: value}))
    with pytest.raises(ValueError, match="int too large to convert to float"):
        message_from_json_value(Scalars, {field: value})


@pytest.mark.parametrize(("int_type", "key", "in_range"), _INT_TYPE_EDGES)
def test_from_json_map_key_int_range(int_type: str, key: int, in_range: bool) -> None:
    field = f"{int_type}To{int_type.capitalize()}"
    text = json.dumps({field: {str(key): 0}})
    if not in_range:
        with pytest.raises(
            ValueError, match=f"out of range for {_INT_TYPES[int_type]}"
        ):
            Maps.from_json(text)
        return
    msg = Maps.from_json(text)
    assert getattr(msg, f"{int_type}_to_{int_type}") == {key: 0}
    assert Maps.from_binary(msg.to_binary()) == msg


_ENUM_SLOTS = pytest.mark.parametrize(
    ("msg_type", "make_json"),
    [
        pytest.param(MixedFields, lambda n: {"implicitEnumField": n}, id="implicit"),
        pytest.param(MixedFields, lambda n: {"explicitEnumField": n}, id="explicit"),
        pytest.param(Lists, lambda n: {"enumList": [n]}, id="list"),
        pytest.param(Maps, lambda n: {"stringToEnum": {"a": n}}, id="string_map"),
        pytest.param(Maps, lambda n: {"int32ToEnum": {"1": n}}, id="int32_map"),
    ],
)
_INT32_MIN, _INT32_MAX = _INT_RANGES["int32"]


@_ENUM_SLOTS
@pytest.mark.parametrize("value", [_INT32_MIN, _INT32_MAX])
def test_from_json_enum_int_in_range(
    msg_type: type[Message[Any]], make_json: Callable[[int], dict[str, Any]], value: int
) -> None:
    msg = msg_type.from_json(json.dumps(make_json(value)))
    assert json.loads(msg.to_json()) == make_json(value)
    assert msg_type.from_binary(msg.to_binary()) == msg


@_ENUM_SLOTS
@pytest.mark.parametrize("value", [_INT32_MIN - 1, _INT32_MAX + 1])
@pytest.mark.parametrize("ignore_unknown_fields", [False, True])
def test_from_json_enum_int_out_of_range(
    msg_type: type[Message[Any]],
    make_json: Callable[[int], dict[str, Any]],
    value: int,
    ignore_unknown_fields: bool,
) -> None:
    """Out-of-range enum numbers are errors even when ignoring unknown fields."""
    with pytest.raises(ValueError, match="cannot decode"):
        msg_type.from_json(
            json.dumps(make_json(value)), ignore_unknown_fields=ignore_unknown_fields
        )


@pytest.mark.parametrize(
    ("json_obj", "expected"),
    [
        pytest.param(
            {"colorField": 99}, EnumMessage(color_field=Color(99)), id="singular"
        ),
        pytest.param(
            {"colorList": [1, 99]},
            EnumMessage(color_list=[Color.RED, Color(99)]),
            id="list",
        ),
        pytest.param(
            {"stringToColor": {"a": 99}},
            EnumMessage(string_to_color={"a": Color(99)}),
            id="map",
        ),
    ],
)
@pytest.mark.parametrize("ignore_unknown_fields", [False, True])
def test_from_json_open_enum_unknown_number(
    json_obj: dict[str, Any], expected: EnumMessage, ignore_unknown_fields: bool
) -> None:
    """Unknown numbers in open enums are kept regardless of ignore_unknown_fields."""
    msg = EnumMessage.from_json(
        json.dumps(json_obj), ignore_unknown_fields=ignore_unknown_fields
    )
    assert msg == expected


@pytest.mark.parametrize(
    "json_obj",
    [
        pytest.param({"closedColorField": 99}, id="singular"),
        pytest.param({"closedColorList": [99]}, id="list"),
        pytest.param({"stringToClosedColor": {"a": 99}}, id="map"),
    ],
)
def test_from_json_closed_enum_unknown_number(json_obj: dict[str, Any]) -> None:
    """Unknown numbers in closed enums are an error, or dropped when ignoring."""
    with pytest.raises(ValueError, match="is not a valid ClosedColor"):
        EnumMessage.from_json(json.dumps(json_obj))
    msg = EnumMessage.from_json(json.dumps(json_obj), ignore_unknown_fields=True)
    assert msg == EnumMessage()


def test_from_json_oneof_set_multiple_times() -> None:
    msg = MixedFields.from_json(json.dumps({"oneofField": "a", "oneofBaz": 1}))
    assert msg.oneof_group == Oneof(field="oneof_baz", value=1)


def test_from_json_duplicate_key() -> None:
    msg = JsonNames.from_json('{"scalarFieldJsonName": 1, "scalarFieldJsonName": 2}')
    assert msg.scalar_field == 2


@pytest.mark.parametrize(
    ("msg_class", "data", "error_type"),
    [
        pytest.param(
            MixedFields,
            '{"messageField": {"unknown": 1}, "messageField": {}}',
            ValueError,
            id="message",
        ),
        pytest.param(
            Maps, '{"stringToString": {"a": 1, "a": "2"}}', ValueError, id="map"
        ),
    ],
)
def test_from_json_duplicate_key_reads_earlier_value(
    msg_class: type[Message], data: str, error_type: type[Exception]
) -> None:
    with pytest.raises(error_type):
        msg_class.from_json(data)


def test_from_json_field_set_multiple_times() -> None:
    msg = JsonNames.from_json('{"scalar_field": 1, "scalarFieldJsonName": 2}')
    assert msg.scalar_field == 2


def test_from_json_map_duplicate_key() -> None:
    msg = Maps.from_json('{"stringToString": {"a": "1", "a": "2"}}')
    assert msg.string_to_string == {"a": "2"}


def test_from_json_map_distinct_raw_keys_not_duplicate() -> None:
    # Duplicates are detected on the raw JSON key: "3" and "3.0" parse to the
    # same int32 map key but are distinct raw keys, so the last entry wins.
    msg = Maps.from_json('{"int32ToInt32": {"3": 1, "3.0": 2}}')
    assert msg.int32_to_int32 == {3: 2}


# A duplicated field replaces the earlier value rather than merging into it,
# whether by a repeated key or by the proto name and JSON name of one field.
@pytest.mark.parametrize(
    ("first", "second"),
    [("messageField", "messageField"), ("message_field", "messageField")],
)
def test_from_json_duplicate_message_field_replaces(first: str, second: str) -> None:
    msg = MixedFields.from_json(f'{{"{first}": {{"value": "a"}}, "{second}": {{}}}}')
    assert msg.message_field == MixedFields.Bar()


@pytest.mark.parametrize(
    ("first", "second"),
    [("repeatedField", "repeatedField"), ("repeated_field", "repeatedField")],
)
def test_from_json_duplicate_list_field_replaces(first: str, second: str) -> None:
    msg = MixedFields.from_json(f'{{"{first}": ["a"], "{second}": ["b"]}}')
    assert msg.repeated_field == ["b"]


@pytest.mark.parametrize(
    ("first", "second"), [("mapField", "mapField"), ("map_field", "mapField")]
)
def test_from_json_duplicate_map_field_replaces(first: str, second: str) -> None:
    msg = MixedFields.from_json(f'{{"{first}": {{"x": 1}}, "{second}": {{"y": 2}}}}')
    assert msg.map_field == {"y": 2}


def _test_roundtrip(
    message: Message,
    expected: Any,
    /,
    *,
    registry: Registry | None = None,
    always_emit_implicit: bool = False,
    print_enums_as_ints: bool = False,
    use_proto_field_name: bool = False,
    ignore_unknown_fields: bool = False,
) -> None:
    json_str = message.to_json(
        registry=registry,
        always_emit_implicit=always_emit_implicit,
        print_enums_as_ints=print_enums_as_ints,
        use_proto_field_name=use_proto_field_name,
    )
    assert json.loads(json_str) == expected

    roundtripped = type(message).from_json(
        json_str, registry=registry, ignore_unknown_fields=ignore_unknown_fields
    )
    assert roundtripped == message

    json_value = message_to_json_value(
        message,
        registry=registry,
        always_emit_implicit=always_emit_implicit,
        print_enums_as_ints=print_enums_as_ints,
        use_proto_field_name=use_proto_field_name,
    )
    assert json_value == expected

    # Ensure to_json() must be byte-identical to json.dumps of the tree form.
    assert json_str == json.dumps(json_value, separators=(",", ":"), ensure_ascii=False)

    decoded = message_from_json_value(type(message), json_value, registry=registry)
    assert decoded == message


# Tests output fidelity of JSON, notably in the native marshaler we have
# a special optimization for fixed values vs scientific notation.
@pytest.mark.parametrize(
    "value",
    [
        # Floats in Python's fixed-notation range
        0.0,
        -0.0,
        0.3,
        1.5,
        -2.5,
        100000.0,
        1e15,
        0.0001,
        1234567890.12345,
        # Floats in scientific-notation range
        1e16,
        1e-5,
        1e30,
        1e-30,
        1.23e300,
        -4.5e-10,
        3.14159e-7,
        # Either side of where notation changes
        9999999999999998.0,
        1.0000000000000002e16,
        0.00010000000000000002,
        9.999999999999999e-05,
        -1.234e-05,
        1.5e-05,
        9.999999999999999e-06,
        # Either side of where an exponent needs a leading zero
        9.999999999999999e-10,
        1e-09,
        1.0000000000000003e-09,
        # Either side of the largest integer every smaller one is a double of
        9007199254740991.0,
        9007199254740992.0,
        9007199254740994.0,
        # Exponents of one, two and three digits
        1.5e-7,
        -1e22,
        1e100,
        2.5e-100,
        # Smallest and largest
        5e-324,
        2.2250738585072014e-308,
        1.7976931348623157e308,
        -1.7976931348623157e308,
    ],
)
def test_double_json_matches_json_dumps(value: float) -> None:
    msg = Scalars(double_field=value)
    assert msg.to_json() == json.dumps(
        message_to_json_value(msg), separators=(",", ":"), ensure_ascii=False
    )


@pytest.mark.parametrize("value", [1.5, 1e300, 1e-300])
def test_double_json_ignores_subclass_repr(value: float) -> None:
    class Float(float):
        def __repr__(self) -> str:
            return f"Float({float(self)!r})"

    msg = Scalars(double_field=Float(value))
    assert msg.to_json() == Scalars(double_field=value).to_json()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (5, "5.0"),
        (-3, "-3.0"),
        (10**18, "1e+18"),
        (10**30, "1e+30"),
        # Not representable, rounds as it does in binary
        (2**53 + 1, "9007199254740992.0"),
    ],
)
def test_int_in_double_field_to_json(value: int, expected: str) -> None:
    msg = Scalars(double_field=value)
    assert msg.to_json() == f'{{"doubleField":{expected}}}'
    json_value = message_to_json_value(msg)
    assert isinstance(json_value, dict)
    assert type(json_value["doubleField"]) is float
    assert Value(kind=Oneof("number_value", value)).to_json() == expected


class _Int(int):
    def __repr__(self) -> str:
        return f"_Int({int(self)})"

    __str__ = __repr__


@pytest.mark.parametrize(
    "create",
    [
        lambda i: Scalars(int32_field=i(5)),
        lambda i: Scalars(int64_field=i(-5)),
        lambda i: Scalars(uint64_field=i(2**64 - 1)),
        lambda i: Scalars(double_field=i(5)),
        lambda i: Scalars(double_field=i(10**30)),
        lambda i: Scalars(float_field=i(10**30)),
        lambda i: Lists(int64_list=[i(5)]),
        lambda i: Maps(int32_to_int32={i(5): i(6)}),
        lambda i: Maps(int64_to_int64={i(-5): i(6)}),
        lambda i: Maps(uint64_to_uint64={i(2**64 - 1): i(6)}),
        lambda i: Duration(seconds=i(5)),
        lambda i: Duration(seconds=i(5), nanos=i(7)),
        lambda i: Timestamp(seconds=i(5), nanos=i(7)),
    ],
)
def test_int_json_ignores_subclass_repr(create: Callable[[type[int]], Message]) -> None:
    assert create(_Int).to_json() == create(int).to_json()


@pytest.mark.parametrize("value", [2**31, -(2**31) - 1, 2**70])
def test_open_enum_out_of_range_to_json(value: int) -> None:
    with pytest.raises(
        ValueError, match=rf"value {value} out of range for enum .*Color"
    ):
        EnumMessage(color_field=cast("Any", value)).to_json()
    with pytest.raises(ValueError, match="out of range for enum"):
        EnumMessage(color_list=[cast("Any", value)]).to_json()
    with pytest.raises(ValueError, match="out of range for enum"):
        EnumMessage(string_to_color={"a": cast("Any", value)}).to_json()
    with pytest.raises(ValueError, match=f"invalid enum value {value} for enum"):
        EnumMessage(closed_color_field=cast("Any", value)).to_json()


@pytest.mark.parametrize("value", [2**31 - 1, -(2**31)])
def test_open_enum_unknown_to_json(value: int) -> None:
    msg = EnumMessage(color_field=cast("Any", value))
    assert msg.to_json() == f'{{"colorField":{value}}}'


@pytest.mark.parametrize(
    ("create", "error", "match"),
    [
        (lambda: Maps(int32_to_int32={2**31: 1}), ValueError, "out of range for int32"),
        (
            lambda: Maps(sint32_to_sint32={-(2**31) - 1: 1}),
            ValueError,
            "out of range for int32",
        ),
        (lambda: Maps(uint32_to_uint32={-1: 1}), ValueError, "out of range for uint32"),
        (
            lambda: Maps(fixed32_to_fixed32={2**32: 1}),
            ValueError,
            "out of range for uint32",
        ),
        (lambda: Maps(int64_to_int64={2**63: 1}), ValueError, "out of range for int64"),
        (lambda: Maps(uint64_to_uint64={-1: 1}), ValueError, "out of range for uint64"),
        (
            lambda: Maps(uint64_to_uint64={2**64: 1}),
            ValueError,
            "out of range for uint64",
        ),
        (
            lambda: Maps(int32_to_int32={cast("Any", True): 1}),
            TypeError,
            "expected int, got <class 'bool'>",
        ),
        (
            lambda: Maps(int32_to_int32={cast("Any", "a"): 1}),
            TypeError,
            "expected int, got <class 'str'>",
        ),
        (
            lambda: Maps(int64_to_int64={cast("Any", 1.5): 1}),
            TypeError,
            "expected int, got <class 'float'>",
        ),
        (
            lambda: Maps(string_to_string={cast("Any", 1): "a"}),
            TypeError,
            "expected str, got <class 'int'>",
        ),
        (
            lambda: Maps(bool_to_bool={cast("Any", 1): True}),
            TypeError,
            "expected bool, got <class 'int'>",
        ),
    ],
)
def test_invalid_map_key_to_json(
    create: Callable[[], Maps], error: type[Exception], match: str
) -> None:
    msg = create()
    with pytest.raises(error, match=match):
        msg.to_json()


def test_closed_enum_to_json() -> None:
    msg = EnumMessage(closed_color_field=cast("Any", 99))
    with pytest.raises(ValueError, match="invalid enum value 99 for enum ClosedColor"):
        msg.to_json()


def test_to_json_del_before_multibyte_char() -> None:
    # Regression test for a PyPy bug found by test_property.py: json.dumps
    # with ensure_ascii=False returns a str with a corrupted internal UTF-8
    # buffer when a string contains "\x7f" followed by a multi-byte
    # character.
    msg = Scalars(string_field="\x7f\U000625eb")
    text = msg.to_json()
    assert text.encode("utf-8").decode("utf-8") == text
    assert Scalars.from_json(text) == msg


def generate_recursive(depth: int) -> Recursive:
    if depth == 0:
        return Recursive()
    return Recursive(recursive=generate_recursive(depth - 1))


def test_to_json_equals_recursion_limit() -> None:
    msg = generate_recursive(100)
    assert msg.to_json()


def test_to_json_exceeds_recursion_limit() -> None:
    msg = Recursive(recursive=generate_recursive(100))
    with pytest.raises(
        RecursionError,
        match="exceeded maximum recursion depth 100 while serializing message",
    ):
        msg.to_json()


def test_from_json_equals_recursion_limit() -> None:
    msg = generate_recursive(100)
    assert Recursive.from_json(msg.to_json()) == msg


def test_from_json_exceeds_recursion_limit() -> None:
    text = '{"recursive": ' + generate_recursive(100).to_json() + "}"
    with pytest.raises(
        ValueError, match="exceeded maximum recursion depth 100 while parsing message"
    ):
        Recursive.from_json(text)


def test_to_json_cyclic_message() -> None:
    msg = Recursive()
    msg.recursive = msg
    with pytest.raises(
        RecursionError,
        match="exceeded maximum recursion depth 100 while serializing message",
    ):
        msg.to_json()
    with pytest.raises(
        RecursionError,
        match="exceeded maximum recursion depth 100 while serializing message",
    ):
        message_to_json_value(msg)


def test_from_json_subclass_new_returns_other_type() -> None:
    class SubMessage(Scalars):
        def __new__(cls, *_args: object, **_kwargs: object) -> Self:
            return Empty.__new__(Empty)  # type: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    # Unsupported, the result is unspecified.
    with contextlib.suppress(Exception):
        SubMessage.from_json("{}")


def test_to_json_field_overriding_class() -> None:
    class ClaimsRecursive(Empty):
        __class__ = property(lambda _self: Recursive)  # type: ignore[assignment]

    msg = Recursive(recursive=ClaimsRecursive())  # type: ignore[arg-type]  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError):
        msg.to_json()
