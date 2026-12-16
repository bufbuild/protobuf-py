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

import gc
import pickle
from weakref import WeakValueDictionary

import pytest

from tests.gen.messages_pb import MixedFields


@pytest.mark.parametrize(
    "name",
    [
        "explicit_field",
        "implicit_field",
        "message_field",
        "oneof_group",
        "_present",
        "_unknown_fields",
        "not_a_field",
    ],
)
def test_delete_attribute(name: str) -> None:
    msg = MixedFields(explicit_field=1)
    with pytest.raises(AttributeError, match=f"cannot delete attribute '{name}'"):
        delattr(msg, name)
    assert msg.explicit_field == 1
    assert msg == MixedFields(explicit_field=1)


def test_message_weakref() -> None:
    msg = MixedFields()
    refs = WeakValueDictionary[str, MixedFields]()
    refs["msg"] = msg
    assert len(refs) == 1
    del msg
    gc.collect()
    assert len(refs) == 0


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
@pytest.mark.parametrize(
    "msg",
    [
        pytest.param(MixedFields(), id="empty"),
        pytest.param(
            MixedFields(
                explicit_field=123, implicit_field=456, repeated_field=["a", "b", "c"]
            ),
            id="fields",
        ),
        pytest.param(
            MixedFields(message_field=MixedFields.Bar(value="a")), id="nested"
        ),
    ],
)
def test_message_pickle(msg: MixedFields, protocol: int) -> None:
    pickled = pickle.dumps(msg, protocol)
    unpickled = pickle.loads(pickled)  # noqa: S301
    assert type(unpickled) is MixedFields
    assert unpickled == msg
