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

import sys
from math import copysign

import pytest

from protobuf import message_to_json_value
from protobuf.wkt import FloatValue

from .gen.messages_pb import ImplicitFields


def test_negative_zero() -> None:
    positive = ImplicitFields(float_field=0.0)
    negative = ImplicitFields(float_field=-0.0)

    assert positive.to_binary() != negative.to_binary()

    assert (
        copysign(1, ImplicitFields.from_binary(positive.to_binary()).float_field) == 1
    )
    assert (
        copysign(1, ImplicitFields.from_binary(negative.to_binary()).float_field) == -1
    )


def test_negative_zero_double() -> None:
    positive = ImplicitFields(double_field=0.0)
    negative = ImplicitFields(double_field=-0.0)

    assert positive.to_binary() != negative.to_binary()

    assert (
        copysign(1, ImplicitFields.from_binary(positive.to_binary()).double_field) == 1
    )
    assert (
        copysign(1, ImplicitFields.from_binary(negative.to_binary()).double_field) == -1
    )


def test_float32_max() -> None:
    flt_max = 3.4028234663852886e38
    msg = ImplicitFields(float_field=flt_max, double_field=-0.0)
    assert ImplicitFields.from_binary(msg.to_binary()).float_field == flt_max
    assert ImplicitFields.from_json(msg.to_json()).float_field == flt_max


def test_int_coerced() -> None:
    msg = ImplicitFields(float_field=1)
    assert ImplicitFields.from_binary(msg.to_binary()).float_field == 1.0


def test_int_out_of_range() -> None:
    msg = ImplicitFields(float_field=int(sys.float_info.max) * 10)
    with pytest.raises(ValueError, match="int too large to convert to float"):
        msg.to_binary()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (1.1, 1.1),
        (0.1, 0.1),
        (-3.3, -3.3),
        (16777217.0, 16777216.0),
        (3.4028234663852886e38, 3.4028235e38),
        (1e-45, 1e-45),
        (-0.0, -0.0),
    ],
)
def test_json_float32_shortest(value: float, expected: float) -> None:
    # A float32 read from the wire is the float64 nearest its 32-bit value, so
    # 1.1 becomes 1.100000023841858; JSON prints the shortest float32 decimal.
    msg = ImplicitFields.from_binary(ImplicitFields(float_field=value).to_binary())
    assert msg.to_json() == f'{{"floatField":{expected!r}}}'
    assert message_to_json_value(msg) == {"floatField": expected}

    wrapper = FloatValue.from_binary(FloatValue(value=value).to_binary())
    assert wrapper.to_json() == repr(expected)
    assert message_to_json_value(wrapper) == expected


def test_json_float32_int_unchanged() -> None:
    msg = ImplicitFields(float_field=1)
    assert msg.to_json() == '{"floatField":1}'


def test_json_float32_parse_rounds_to_max() -> None:
    # The shortest decimal for the float32 max is past it as a float64, but
    # rounds to it as a float32, so it parses; a value that overflows does not.
    msg = ImplicitFields.from_json('{"floatField":3.4028235e38}')
    assert msg.float_field == 3.4028234663852886e38
    msg = ImplicitFields.from_json('{"floatField":-3.4028235e38}')
    assert msg.float_field == -3.4028234663852886e38
    with pytest.raises(ValueError, match="float value out of range"):
        ImplicitFields.from_json('{"floatField":3.4028236e38}')
