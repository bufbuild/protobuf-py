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

from protobuf._codegen import _version
from protobuf._codegen._version import convert_version
from tests._gencode import GENCODE_VERSION_ENV, check_gencode_since


@pytest.fixture(autouse=True)
def min_codegen_version(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_version, "min_codegen_version", convert_version("1.0.0"))


def test_current_gencode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(GENCODE_VERSION_ENV, raising=False)
    check_gencode_since("1.2.0")


@pytest.mark.parametrize("gencode_version", ["1.2.0", "1.2.0rc1", "1.3.0"])
def test_new_enough_gencode(
    monkeypatch: pytest.MonkeyPatch, gencode_version: str
) -> None:
    monkeypatch.setenv(GENCODE_VERSION_ENV, gencode_version)
    check_gencode_since("1.2.0")


@pytest.mark.parametrize("gencode_version", ["1.0.0", "1.1.9", "1.1.9rc1"])
def test_old_gencode_skips(
    monkeypatch: pytest.MonkeyPatch, gencode_version: str
) -> None:
    monkeypatch.setenv(GENCODE_VERSION_ENV, gencode_version)
    with pytest.raises(pytest.skip.Exception, match=r"protoc-gen-py 1\.2\.0 or newer"):
        check_gencode_since("1.2.0")


@pytest.mark.parametrize("version", ["0.9.0", "1.0.0"])
def test_stale_marker_fails(monkeypatch: pytest.MonkeyPatch, version: str) -> None:
    monkeypatch.delenv(GENCODE_VERSION_ENV, raising=False)
    with pytest.raises(pytest.fail.Exception, match="remove the marker"):
        check_gencode_since(version)
