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

"""A protoc plugin framework for Python."""

from __future__ import annotations

__all__ = [
    "File",
    "Ident",
    "Module",
    "Schema",
    "escape_identifier",
    "escape_public_identifier",
    "get_comments",
    "get_package_comments",
    "get_syntax_comments",
    "python_keywords",
    "run",
]


from protobuf._sanitization import (
    escape_identifier,
    escape_public_identifier,
    python_keywords,
)

from ._file import File
from ._ident import Ident, Module
from ._run import run
from ._schema import Schema
from ._source_code_info import get_comments, get_package_comments, get_syntax_comments
