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
