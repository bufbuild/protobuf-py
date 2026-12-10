"""Registers the LLVM installed on the host as the Linux C++ toolchain.

The installation is read from BAZEL_LLVM, the same variable Bazel's Windows
toolchain uses to find clang-cl, so CI resolves it on each runner instead of
hardcoding a path or version. Other platforms, and Linux without BAZEL_LLVM,
get an empty repository and use Bazel's auto-configured toolchain.
"""

load("@toolchains_llvm//toolchain:rules.bzl", "llvm_toolchain")

def _empty_repo_impl(repository_ctx):
    repository_ctx.file("BUILD.bazel", "")

_empty_repo = repository_rule(implementation = _empty_repo_impl)

def _host_llvm_impl(module_ctx):
    llvm_path = module_ctx.getenv("BAZEL_LLVM", "")
    if module_ctx.os.name != "linux" or not llvm_path:
        _empty_repo(name = "llvm_toolchain")
        return

    result = module_ctx.execute([llvm_path + "/bin/clang", "-dumpversion"])
    if result.return_code != 0:
        fail("failed to run clang from BAZEL_LLVM={}: {}".format(llvm_path, result.stderr))

    llvm_toolchain(
        name = "llvm_toolchain",
        llvm_version = result.stdout.strip(),
        # The distribution packages of LLVM do not include libc++.
        stdlib = {"": "stdc++"},
        toolchain_roots = {"": llvm_path},
    )

host_llvm = module_extension(implementation = _host_llvm_impl)
