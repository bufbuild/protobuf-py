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

import pytest

from protobuf._codegen._version import convert_version
from scripts import check_gencode_compat
from scripts.check_gencode_compat import resolve_versions

# Upload order, oldest first.
RELEASED = [
    "0.6.0",
    "0.6.1",
    "0.7.0",
    "0.8.0",
    "0.8.1",
    "1.0.0rc1",
    "1.0.0rc2",
    "0.8.2",
    "1.0.0",
    "1.1.0.dev1",
    "1.1.0",
]


def set_versions(monkeypatch: pytest.MonkeyPatch, runtime: str, minimum: str) -> None:
    monkeypatch.setattr(check_gencode_compat, "version_tuple", convert_version(runtime))
    monkeypatch.setattr(
        check_gencode_compat, "min_codegen_version", convert_version(minimum)
    )


@pytest.mark.parametrize(
    ("runtime", "minimum", "expected"),
    [
        pytest.param("0.8.1", "0.6.0", ["0.6.0", "0.7.0", "0.8.0"], id="same_major"),
        pytest.param(
            "1.0.0rc1",
            "0.6.0",
            ["0.6.0", "0.7.0", "0.8.0", "1.0.0rc1"],
            id="rc_supports_previous_major",
        ),
        pytest.param("1.0.0", "1.0.0", ["1.0.0rc1"], id="minimum_released_as_rc"),
        pytest.param("1.1.0", "1.0.0", ["1.0.0rc1", "1.1.0.dev1"], id="dev_release"),
        pytest.param("0.7.0", "0.6.1", ["0.6.1", "0.7.0"], id="minimum_patch"),
        pytest.param("0.9.0", "0.6.0", ["0.6.0", "0.7.0", "0.8.0"], id="unreleased"),
    ],
)
def test_all(
    monkeypatch: pytest.MonkeyPatch, runtime: str, minimum: str, expected: list[str]
) -> None:
    set_versions(monkeypatch, runtime, minimum)
    assert resolve_versions("all", RELEASED) == expected


@pytest.mark.parametrize(
    ("runtime", "minimum", "expected"),
    [
        pytest.param("1.0.0rc1", "0.6.0", ["0.6.0"], id="rc_supports_previous_major"),
        pytest.param("1.0.0", "1.0.0", ["1.0.0rc1"], id="minimum_released_as_rc"),
        pytest.param("0.6.1", "0.6.1", ["0.6.1"], id="minimum_patch"),
        pytest.param("2.0.0", "2.0.0", [], id="minimum_unreleased"),
    ],
)
def test_min(
    monkeypatch: pytest.MonkeyPatch, runtime: str, minimum: str, expected: list[str]
) -> None:
    set_versions(monkeypatch, runtime, minimum)
    assert resolve_versions("min", RELEASED) == expected


def test_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    set_versions(monkeypatch, "1.0.0", "1.0.0")
    assert resolve_versions("1.0.0rc2", RELEASED) == ["1.0.0rc2"]


def test_explicit_older_than_minimum(monkeypatch: pytest.MonkeyPatch) -> None:
    set_versions(monkeypatch, "1.0.0", "1.0.0")
    with pytest.raises(SystemExit, match="older than the minimum codegen version"):
        resolve_versions("0.8.2", RELEASED)
