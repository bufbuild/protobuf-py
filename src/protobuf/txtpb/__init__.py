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

"""Protobuf text format (`.txtpb`) serialization.

The [text format](https://protobuf.dev/reference/protobuf/textformat-spec/)
is a plain-text syntax used for debugging, tests, and config files.

Examples:
    ```python
    from protobuf.txtpb import message_from_text, message_to_text

    text = message_to_text(user)
    user = message_from_text(User, text)
    ```
"""

from __future__ import annotations

__all__ = ["merge_from_text", "message_from_text", "message_to_text"]


from ._from_text import merge_from_text, message_from_text
from ._to_text import message_to_text
