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

# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Test built protobuf-py-ext wheels.

Each wheel is installed in its own environment, on the Python version it was
built for, together with protobuf-py-pure from this repository. Then the tests
are run against it.

Usage: `uv run scripts/check_wheels.py dist/*.whl`
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Modules that cannot be imported without protoc. They are ignored on platforms
# protoc-runner has no wheels for, where the protoc fixture skips other tests.
PROTOC_MODULES = [
    "tests/_protoc.py",
    "tests/conformance",
    "tests/plugin/test_protoc_gen_py.py",
    "tests/plugin/test_run.py",
    "tests/plugin/test_schema.py",
]
PROTOC_MISSING_PLATFORMS = ("win_arm64",)


def python_request(wheel: Path) -> str:
    """Return the uv request for the Python the wheel was built for."""
    _, _, python_tag, abi_tag, _ = wheel.stem.split("-")
    # Always name the variant, a bare version can resolve to either.
    variant = "freethreaded" if abi_tag.endswith("t") else "gil"
    return f"3.{python_tag.removeprefix('cp3')}+{variant}"


def check(wheel: Path, envs: Path) -> None:
    """Install the wheel and run the tests against it."""
    request = python_request(wheel)
    has_protoc = not wheel.stem.endswith(PROTOC_MISSING_PLATFORMS)
    print(f"== {wheel.name} on Python {request}", flush=True)  # noqa: T201
    venv = envs / wheel.stem
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    # uv doesn't support automatically downloading Python with a +gil prefix for some reason.
    # We install explicitly with +gil removed. We don't want to remove +gil from the venv
    # command since it can pick gil or not. The inconsistency seems like a uv bug.
    subprocess.run(  # noqa: S603
        ["uv", "python", "install", "--no-bin", request.removesuffix("+gil")],  # noqa: S607
        check=True,
    )
    # The commands are built from this repository's own wheels and pyproject.
    subprocess.run(  # noqa: S603
        ["uv", "venv", "-q", "--python", request, str(venv)],  # noqa: S607
        check=True,
    )
    # --no-sources drops the workspace's index pin for generated packages, so the
    # index is passed here. protobuf-py is installed from the checkout because the
    # generated packages depend on it and this version may not be published yet.
    subprocess.run(  # noqa: S603
        [  # noqa: S607
            "uv",
            "pip",
            "install",
            "-q",
            "--no-sources",
            "--index",
            "https://buf.build/gen/python",
            "--group",
            f"{ROOT / 'pyproject.toml'}:test",
            str(wheel),
            str(ROOT),
            str(ROOT / "packages" / "protobuf-py"),
            str(ROOT / "packages" / "protoc-gen-py"),
            *([str(ROOT / "packages" / "upstream-protobuf")] if has_protoc else []),
        ],
        check=True,
        env={**os.environ, "VIRTUAL_ENV": str(venv)},
    )
    ignored = [] if has_protoc else [f"--ignore={path}" for path in PROTOC_MODULES]
    # protoc-runner's conformance runner is linked against glibc, so it cannot run on
    # musl even though protoc-runner publishes the same wheel for both.
    if "musllinux" in wheel.stem:
        ignored.append("--ignore=tests/conformance")
    subprocess.run(  # noqa: S603
        [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", *ignored, "tests"],
        check=True,
        cwd=ROOT,
    )


def main() -> None:
    """Check the wheels given on the command line."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as envs:
        for wheel in sys.argv[1:]:
            check(Path(wheel).resolve(), Path(envs))


if __name__ == "__main__":
    main()
