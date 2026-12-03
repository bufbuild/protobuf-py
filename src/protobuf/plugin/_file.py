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

import pkgutil
import sys
from collections import defaultdict
from contextlib import AbstractContextManager, contextmanager
from typing import TYPE_CHECKING, Any, Final, Protocol

from typing_extensions import assert_never

import protobuf.wkt.google.protobuf
import protobuf.wkt.google.protobuf.compiler
from protobuf import DescEnum, DescExtension, DescFile, DescMessage, ScalarType
from protobuf.plugin._ident import Ident, Module
from protobuf.plugin._map_imports import map_import_target

if TYPE_CHECKING:
    from collections.abc import Generator, Iterable, Iterator
    from types import ModuleType

    from protobuf.plugin._map_imports import MapImports

_INDENT = " " * 4

_TYPING = Module("typing")
_TYPE_CHECKING = _TYPING.ident("TYPE_CHECKING")


def _proto_paths(
    proto_dir: str, parent_module: ModuleType
) -> dict[str, tuple[Module, Module]]:
    paths: dict[str, tuple[Module, Module]] = {}
    for mod in pkgutil.iter_modules(parent_module.__path__):
        if not mod.name.endswith("_pb"):
            continue
        paths[f"{proto_dir}/{mod.name[: -len('_pb')]}.proto"] = (
            Module(parent_module.__name__),
            Module(f"{parent_module.__name__}.{mod.name}"),
        )
    return paths


def _wkt_proto_paths() -> dict[str, tuple[Module, Module]]:
    return {
        **_proto_paths("google/protobuf", protobuf.wkt.google.protobuf),
        **_proto_paths(
            "google/protobuf/compiler", protobuf.wkt.google.protobuf.compiler
        ),
    }


_WKT_PROTO_PATHS: dict[str, tuple[Module, Module]] = _wkt_proto_paths()
"""Mapping from .proto path to python modules for WKTs.

The first element of the tuple is the containing module for file imports,
the second is the module itself for member imports.
"""


class File(Protocol):
    """A Python file that will have content generated based on the operations on this object."""

    @property
    def path(self) -> str:
        """The path of the file to generate, relative to the output directory."""
        ...

    def print(self, *args: object) -> None:
        """Add a line to the file.

        Args:
            *args: Elements to print on the line. Each argument is converted
                to a string element:

                - `str` values are printed verbatim.
                - `int`/`float`/`bool` as literals.
                - `bytes` as a bytes literal.
                - `Ident` as an imported name.
                - `ScalarType` as its Python type name (e.g. `int`, `str`).
                - `DescMessage`, `DescEnum`, or `DescExtension` as an
                  imported symbol.
                - `DescFile` as an imported module reference.
                - `list` values are recursively flattened.
                - Other values are formatted with `f"{arg}"`.
        """

    def ident(self, name: str, *, type_only: bool = False) -> Ident:
        """Return an identifier scoped to this file's module.

        Args:
            name: The symbol name.
            type_only: If true, the import is emitted only inside an
                `if TYPE_CHECKING:` block.

        Returns:
            An `Ident` linked to this file's module.
        """
        ...

    def scope(self, *args: object) -> AbstractContextManager[None]:
        """Open an indented scope.

        Prints `args` as the scope header and indents all subsequent
        `print()` calls inside the context manager by one level.

        Args:
            *args: Elements to print as the scope header line.

        Examples:
            ```python
            with f.scope("class Foo:"):
                f.print("field: str")

            # Output:
            # class Foo:
            #     field: str
            ```
        """
        ...

    def type_checking(self) -> AbstractContextManager[None]:
        """Open an `if TYPE_CHECKING:` scope.

        Emits `if TYPE_CHECKING:` as a scope header and marks all
        identifiers printed inside the context manager as type-only
        imports.

        Raises:
            RuntimeError: If already inside a type-checking
                context.

        Examples:
            ```python
            with f.type_checking():
                f.print("x: ", f.ident("Foo"))

            # Output:
            # if TYPE_CHECKING:
            #     x: Foo
            #
            # The import for Foo is emitted under TYPE_CHECKING.
            ```
        """
        ...

    def before_imports(self) -> AbstractContextManager[None]:
        """Open a block emitted before all imports except `from __future__`.

        Identifiers printed inside the block are imported immediately
        before it, so the block runs before anything else in the module.
        This can be used, for example, to check version compatibility between
        the generated code and runtime before importing additional methods from
        the runtime.

        Type-only identifiers cannot be used inside the block, and it
        cannot be nested or used inside `type_checking()` or `doc()`.

        Raises:
            RuntimeError: If already inside a before-imports,
                type-checking, or doc context.

        Examples:
            ```python
            with f.before_imports():
                f.print(Module("protobuf._codegen").ident("check_version"), '("1.0.0")')

            # Output:
            # from __future__ import annotations
            #
            # from protobuf._codegen import check_version
            #
            # check_version("1.0.0")
            #
            # <remaining imports>
            ```
        """
        ...

    def preamble(self, desc: DescFile) -> None:
        """Add a `DO NOT EDIT` preamble derived from `desc`.

        Args:
            desc: The file descriptor whose proto name is used in the preamble.
        """
        ...

    def doc(self, *args: object) -> AbstractContextManager[None]:
        r'''Open a Python docstring.

        Prints opening `"""` (with `args` on the same line if
        provided) and closing `"""` on exit. If `args` are
        provided and nothing is printed inside the context manager, the
        docstring collapses to a single line. While the context is
        open, `print()` escapes `\` and `"""` in string
        elements so they cannot break the docstring. `scope()` works
        normally inside for indented sections.

        Args:
            *args: Optional elements to print on the opening line
                after the triple-quote.

        Examples:
            ```python
            with f.doc("A single-line docstring."):
                pass

            # Output:
            # """A single-line docstring."""
            ```

            ```python
            with f.doc("A short description."):
                f.print()
                f.print("Longer description.")

            # Output:
            # """A short description.
            #
            # Longer description.
            # """
            ```

            ```python
            with f.doc("Get a user by ID."):
                f.print()
                with f.scope("Args:"):
                    f.print("user_id: The unique identifier.")
                f.print()
                with f.scope("Returns:"):
                    f.print("The matching user.")

            # Output:
            # """Get a user by ID.
            #
            # Args:
            #     user_id: The unique identifier.
            #
            # Returns:
            #     The matching user.
            # """
            ```
        '''
        ...


class _File:
    if TYPE_CHECKING:
        path: Final[str]
        module: Final[Module]

    def __init__(
        self,
        path: str,
        module: Module,
        file_to_generate: frozenset[str],
        plugin_name: str,
        plugin_version: str,
        parameter: str,
        *,
        escape_module_with_hash: bool = False,
        map_imports: MapImports = (),
    ) -> None:
        self.path = path
        self.module = module
        self._file_to_generate = file_to_generate
        self._plugin_name = plugin_name
        self._plugin_version = plugin_version
        self._parameter = parameter
        self._escape_module_with_hash = escape_module_with_hash
        self._map_imports = map_imports
        self._indent = 0
        self._type_checking = False
        self._in_doc = False
        self._has_preamble = False
        self._preamble_proto_name: str | None = None
        self._before_imports = False
        self._elements: list[str | Ident] = []
        self._pre_elements: list[str | Ident] = []
        self._runtime_imports: dict[Module, set[Ident]] = defaultdict(set)
        self._type_imports: dict[Module, set[Ident]] = defaultdict(set)
        self._pre_imports: dict[Module, set[Ident]] = defaultdict(set)

    def print(self, *args: object) -> None:
        elements: list[str | Ident] = [self._to_el(arg) for arg in _flatten(args)]
        if all(element == "" for element in elements):
            self._elements.append("\n")
            return
        self._elements.extend([_INDENT * self._indent, *elements, "\n"])

    def ident(self, name: str, *, type_only: bool = False) -> Ident:
        return self.module.ident(name, type_only=type_only)

    @contextmanager
    def scope(self, *args: object) -> Generator[None, Any, None]:
        self.print(*args)
        self._indent += 1
        try:
            yield
        finally:
            self._indent -= 1

    @contextmanager
    def type_checking(self) -> Generator[None, Any, None]:
        if self._type_checking:
            msg = "already in a typechecking context"
            raise RuntimeError(msg)

        try:
            with self.scope("if ", _TYPE_CHECKING, ":"):
                self._type_checking = True
                yield
        finally:
            self._type_checking = False

    @contextmanager
    def before_imports(self) -> Generator[None, Any, None]:
        if self._before_imports or self._type_checking or self._in_doc:
            msg = "before_imports cannot be nested or used in a typechecking or doc context"
            raise RuntimeError(msg)
        self._before_imports = True
        self._elements, self._pre_elements = self._pre_elements, self._elements
        try:
            yield
        finally:
            self._elements, self._pre_elements = self._pre_elements, self._elements
            self._before_imports = False

    def preamble(self, desc: DescFile) -> None:
        self._has_preamble = True
        self._preamble_proto_name = desc.name

    @contextmanager
    def doc(self, *args: object) -> Generator[None, Any, None]:
        self._in_doc = True
        # Build the opening line manually: the '"""' prefix must not
        # be escaped, but user-provided args must be.
        summary = [self._to_el(arg) for arg in _flatten(args)]
        self._elements.extend([_INDENT * self._indent, '"""', *summary, "\n"])
        count = len(self._elements)
        try:
            yield
        finally:
            self._in_doc = False
            if len(self._elements) == count:
                # Nothing was printed inside the block — collapse to
                # a single line: """Summary."""
                last = self._elements[-2]
                if summary and isinstance(last, str) and _ends_with_quote(last):
                    # A trailing quote would run into the closing quotes.
                    self._elements[-2] = f'{last[:-1]}\\"'
                self._elements[-1] = '"""\n'
            else:
                self._elements.extend([_INDENT * self._indent, '"""', "\n"])

    def _to_el(self, v: object) -> str | Ident:
        ident: Ident
        match v:
            case ScalarType():  # This should be before int because this is an IntEnum
                return _scalar_type(v)
            case str():
                if self._in_doc:
                    # Escape backslashes and triple-quotes so they
                    # cannot break the enclosing docstring.
                    return v.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
                return v
            case DescMessage() | DescEnum() | DescExtension() | DescFile():
                ident = _desc_ident(
                    v,
                    self._file_to_generate,
                    type_only=False,
                    escape_module_with_hash=self._escape_module_with_hash,
                )
            case Ident():
                ident = (
                    _desc_ident(
                        v._desc,
                        self._file_to_generate,
                        type_only=v.type_only,
                        escape_module_with_hash=self._escape_module_with_hash,
                    )
                    if v._desc
                    else v
                )
            case _:
                return repr(v)
        ident = self._relativize(self._map_import(ident))
        if self._before_imports:
            if ident.type_only:
                msg = "type-only identifiers cannot be used before imports"
                raise RuntimeError(msg)
            self._pre_imports[ident.module].add(ident)
        elif ident.type_only:
            self._type_imports[ident.module].add(ident)
        else:
            self._runtime_imports[ident.module].add(ident)
        return ident

    def _map_import(self, ident: Ident) -> Ident:
        # Only imports derived from a descriptor know their Protobuf file.
        if not self._map_imports or ident._desc is None:
            return ident
        if not _is_relative(ident.module):
            return ident
        is_module_import = isinstance(ident._desc, DescFile)
        if not is_module_import and _module_segments(ident.module) == _module_segments(
            self.module
        ):
            # References to symbols in this file are not imports.
            return ident
        file = ident._desc if isinstance(ident._desc, DescFile) else ident._desc.file
        target = map_import_target(file.name, self._map_imports)
        if target is None:
            return ident
        module_path = ident.module.path
        if is_module_import:
            # A DescFile ident imports the module itself, so the module
            # path includes the ident name.
            sep = "" if module_path.endswith(".") else "."
            module_path = f"{module_path}{sep}{ident.name}"
        dotted = module_path.removeprefix(".")
        mapped = f"{target}.{dotted}" if target else dotted
        if is_module_import:
            parent, _, name = mapped.rpartition(".")
            # A module import that lands at the top level is written as
            # a plain `import X` statement, keyed by the module itself.
            module = Module(parent) if parent else Module(name)
            return Ident(name, module, type_only=ident.type_only, _desc=ident._desc)
        return Ident(
            ident.name, Module(mapped), type_only=ident.type_only, _desc=ident._desc
        )

    def _relativize(self, ident: Ident) -> Ident:
        if not _is_relative(ident.module):
            return Ident(
                ident.name,
                ident.module,
                type_only=ident.type_only or self._type_checking,
                _desc=ident._desc,
            )

        self_segments = _module_segments(self.module)
        import_segments = _module_segments(ident.module)
        # A DescFile ident is a module within its package, not a symbol of it,
        # so a package's __init__.py still has to import it.
        if self_segments == import_segments and not isinstance(ident._desc, DescFile):
            path = ""
        else:
            package_segments = (
                self_segments if _is_init_py(self.path) else self_segments[:-1]
            )
            shared = _shared_prefix_len(package_segments, import_segments)
            leading_dots = len(package_segments) - shared + 1
            path = "." * leading_dots + ".".join(import_segments[shared:])
        return Module(path).ident(
            ident.name, type_only=ident.type_only or self._type_checking
        )


def write(file: _File, path: str, *, no_fmt_off: bool = False) -> str:
    """Writes the file contents to string and returns that.

    We sort and group imports similar to ruff.
    """
    # Collect all the runtime imports with sorted identifier names
    runtime_imports: dict[Module, list[Ident]] = {
        module: sorted(unique)
        for module, idents in file._runtime_imports.items()
        if module.path != ""
        and (unique := idents - file._pre_imports.get(module, set()))
    }
    pre_imports: dict[Module, list[Ident]] = {
        module: sorted(idents)
        for module, idents in file._pre_imports.items()
        if module.path != "" and idents
    }
    # Type only imports that are not already in the runtime imports
    type_only_imports: dict[Module, list[Ident]] = {}
    for module, idents in file._type_imports.items():
        if module.path == "":
            continue
        unique = [
            ident for ident in idents if ident not in runtime_imports.get(module, [])
        ]
        if unique:
            type_only_imports[module] = sorted(unique)
    # If there are type only imports, add the TYPE_CHECKING identifier if not already added
    if type_only_imports:
        if _TYPING not in runtime_imports:
            runtime_imports[_TYPING] = []
        if _TYPE_CHECKING not in runtime_imports[_TYPING]:
            runtime_imports[_TYPING] = [
                _TYPE_CHECKING,
                *sorted(runtime_imports[_TYPING]),
            ]

    aliases = _AliasResolver(file)

    hdr: list[str] = []

    if file._has_preamble and file._preamble_proto_name is not None:
        hdr.extend(
            [
                _preamble(
                    file._preamble_proto_name,
                    file._plugin_name,
                    file._plugin_version,
                    file._parameter,
                    no_fmt_off=no_fmt_off,
                ),
                "",
            ]
        )

    if path.endswith(".py"):
        # Ruff doesn't complain even if this is in an empty file and always puts this at the top with a new line after
        hdr.extend(["from __future__ import annotations", ""])

    if file._pre_elements:
        _write_imports(hdr, aliases, pre_imports)
        block = "".join(
            el if isinstance(el, str) else aliases.resolve(el)
            for el in file._pre_elements
        )
        hdr.extend([block.rstrip(), ""])

    _write_imports(hdr, aliases, runtime_imports)

    if type_only_imports:
        hdr.extend([f"if {aliases.resolve(_TYPE_CHECKING)}:"])
        _write_imports(hdr, aliases, type_only_imports, indent=_INDENT)

    result = "".join(
        [
            "\n".join(hdr) + "\n\n" if hdr else "",
            *[
                el if isinstance(el, str) else aliases.resolve(el)
                for el in file._elements
            ],
        ]
    )
    return f"{result.rstrip()}\n" if result else ""


def _preamble(
    proto_name: str,
    plugin_name: str,
    plugin_version: str,
    parameter: str,
    *,
    no_fmt_off: bool,
) -> str:
    """Return the DO NOT EDIT file header for a generated proto file."""
    lines = [
        f"# Generated from {proto_name}. DO NOT EDIT.",
        f'# Generated by {plugin_name} v{plugin_version} with parameter "{parameter}".',
        "# ruff: noqa: PGH004",
        "# ruff: noqa",
        # Generated code often needs to reference deprecated symbols, and can't
        # be changed to avoid it. ty reports a file-level suppression as unused
        # when nothing is deprecated, and reports a single directive that also
        # ignores that as unused when something is. Each of the two ty
        # directives counts as used by the other.
        "# pyright: reportDeprecated=false",
        "# ty: ignore[unused-ignore-comment]",
        "# ty: ignore[deprecated, unused-ignore-comment]",
    ]

    if not no_fmt_off:
        lines.append("# fmt: off")
    return "\n".join(lines)


def _desc_ident(
    desc: DescEnum | DescMessage | DescExtension | DescFile,
    file_to_generate: frozenset[str],
    *,
    type_only: bool = False,
    escape_module_with_hash: bool = False,
) -> Ident:
    """Return an importable identifier for a descriptor type."""
    ident = Ident.for_desc(
        desc, type_only=type_only, escape_module_with_hash=escape_module_with_hash
    )
    if mod := _wkt_module(desc, file_to_generate):
        return Ident(ident.name, mod, type_only=type_only)
    return ident


def _wkt_module(
    desc: DescEnum | DescMessage | DescExtension | DescFile,
    file_to_generate: frozenset[str],
) -> Module | None:
    # Well-known types are imported from protobuf.wkt unless the
    # WKT proto is itself being generated, in which case we use
    # a relative import to the generated file.
    desc_file = desc if isinstance(desc, DescFile) else desc.file
    if desc_file.name in file_to_generate:
        return None
    mods = _WKT_PROTO_PATHS.get(desc_file.name)
    if not mods:
        return None
    file_mod, member_mod = mods
    return file_mod if isinstance(desc, DescFile) else member_mod


def _write_imports(
    lines: list[str],
    aliases: _AliasResolver,
    imports: dict[Module, list[Ident]],
    indent: str = "",
) -> None:
    """Append grouped import lines to `lines`."""
    # Ruff splits the imports into groups of std, global, and relative. We also do the same:
    for group in _group_and_sort_imports(imports):
        for module, idents in group.items():
            module_imports = [
                ident for ident in idents if _is_module_import(module, ident)
            ]
            lines.extend(
                f"{indent}import {import_}"
                for import_ in sorted(
                    {aliases.resolve_import(ident) for ident in module_imports}
                )
            )

            from_imports = [
                ident for ident in idents if not _is_module_import(module, ident)
            ]
            if from_imports:
                deduped = sorted(
                    {aliases.resolve_import(ident) for ident in from_imports}
                )
                lines.append(f"{indent}from {module.path} import {', '.join(deduped)}")

        lines.append("")


def _group_and_sort_imports(
    imports: dict[Module, list[Ident]],
) -> list[dict[Module, list[Ident]]]:
    """Split imports into stdlib, third-party, and relative groups."""
    std, gbl, rel = {}, {}, {}
    for module, idents in imports.items():
        if _is_relative(module):
            rel[module] = idents
        elif module.path.split(".", 1)[0] in sys.stdlib_module_names:
            std[module] = idents
        else:
            gbl[module] = idents
    return [dict(sorted(group.items())) for group in [std, gbl, rel] if group]


class _AliasResolver:
    """Keeps track of all the symbols (imported and self) and their aliases for a file.

    Aliases are created by adding `_` to the end. For every n conflicting symbols, each
    nth conflict's alias is (n-1) underscores appended.

    Symbols that belong to the file take precedence.
    """

    def __init__(self, file: _File) -> None:
        # Mark all identifiers of the current file as seen to avoid aliases.
        self._seen: dict[str, list[Ident]] = {
            ident.name: [ident] for ident in file._runtime_imports[Module("")]
        }
        # We must also mark type only ones of the current module
        for ident in file._type_imports[Module("")]:
            self._resolve(ident)

    def resolve(self, ident: Ident) -> str:
        """Returns the alias or name."""
        root, _, suffix = ident.name.partition(".")
        if suffix:
            resolved = self._resolve_name(Ident(root, ident.module))
            return f"{resolved}.{suffix}"
        return self._resolve_name(ident)

    def resolve_import(self, ident: Ident) -> str:
        """Returns the import statement for an alias or the name."""
        root, _, suffix = ident.name.partition(".")
        if suffix:
            ident = Ident(root, ident.module)
        al = self._resolve(ident)
        return f"{ident.name} as {al}" if al else ident.name

    def _resolve_name(self, ident: Ident) -> str:
        """Returns the alias or name for the ident."""
        return al if (al := self._resolve(ident)) else ident.name

    def _resolve(self, ident: Ident) -> str:
        if ident.name not in self._seen:
            self._seen[ident.name] = [ident]
        if ident not in self._seen[ident.name]:
            self._seen[ident.name].append(ident)

        i = self._seen[ident.name].index(ident)
        if i == 0:
            return ""
        candidate = f"{ident.name}{'_' * i}"
        return self._resolve(Ident(candidate, ident.module)) or candidate


def _scalar_type(scalar: ScalarType) -> str:
    """Map a protobuf scalar type to its Python type name."""
    match scalar:
        case ScalarType.DOUBLE | ScalarType.FLOAT:
            return "float"
        case (
            ScalarType.INT64
            | ScalarType.UINT64
            | ScalarType.INT32
            | ScalarType.FIXED64
            | ScalarType.FIXED32
            | ScalarType.UINT32
            | ScalarType.SFIXED32
            | ScalarType.SFIXED64
            | ScalarType.SINT32
            | ScalarType.SINT64
        ):
            return "int"
        case ScalarType.BOOL:
            return "bool"
        case ScalarType.STRING:
            return "str"
        case ScalarType.BYTES:
            return "bytes"
        case _:
            assert_never(scalar)


def _flatten(args: Iterable[object]) -> Iterator[object]:
    """Recursively flatten nested lists into a single sequence."""
    for arg in args:
        if isinstance(arg, list):
            yield from _flatten(arg)
        else:
            yield arg


def _ends_with_quote(text: str) -> bool:
    """Return True if escaped docstring text ends with an unescaped quote."""
    if not text.endswith('"'):
        return False
    body = text[:-1]
    backslashes = len(body) - len(body.rstrip("\\"))
    return backslashes % 2 == 0


def _is_relative(module: Module) -> bool:
    """Return True if the module path is a relative import."""
    return module.path.startswith(".")


def _is_module_import(module: Module, ident: Ident) -> bool:
    """Return True if the identifier imports a top-level module itself."""
    return isinstance(ident._desc, DescFile) and module.path == ident.name


def _module_segments(module: Module) -> list[str]:
    path = module.path.removeprefix(".")
    return path.split(".") if path else []


def _is_init_py(path: str) -> bool:
    file_name = path.rsplit("/", maxsplit=1)[-1]
    return file_name == "__init__.py"


def _shared_prefix_len(left: list[str], right: list[str]) -> int:
    for i, (left_part, right_part) in enumerate(zip(left, right, strict=False)):
        if left_part != right_part:
            return i
    return min(len(left), len(right))
