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

from importlib.metadata import PackageNotFoundError, version

from ._version import __version__


def _check_extension_version() -> None:
    try:
        extension_version = version("protobuf-py-ext")
    except PackageNotFoundError:
        return
    if extension_version != __version__:
        msg = (
            f"protobuf-py-ext {extension_version} does not match protobuf-py-pure "
            f"{__version__}. Install matching versions, for example by installing "
            "protobuf-py."
        )
        raise RuntimeError(msg)


try:
    from protobuf_ext._protobuf_ext import (
        NativeMessage,
        Oneof as NativeOneof,
        generic_setattr,
        initialize_message_type as _initialize_message_type,
    )
except ImportError:
    NativeMessageClass = None
    NativeOneofClass = None
    initialize_message_type = None
    object_setattr = object.__setattr__
else:
    _check_extension_version()

    NativeMessageClass = NativeMessage
    NativeOneofClass = NativeOneof
    initialize_message_type = _initialize_message_type
    # Workaround Python <3.13 prevents calling object.__setattr__ on objects with
    # a native base class that implements __setattr__.
    object_setattr = generic_setattr
