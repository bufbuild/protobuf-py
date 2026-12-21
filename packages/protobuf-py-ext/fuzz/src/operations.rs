//! Checks that the extension compares, copies, and merges messages like
//! protobuf-py's Python code.
//!
//! Unlike the marshaling functions, `Message`'s methods for these recurse
//! through the methods of nested messages, which resolve to the extension's.
//! So the Python code runs while the message types resolve them to
//! `Message`'s.

use pyo3::prelude::*;
use pyo3::types::PyTuple;

use crate::{Implementation, agree, check_same_message, expect_ok, harness};

/// Calls `function` with `args`, with the methods it reaches from the given
/// implementation.
fn call<'py>(
    implementation: Implementation,
    function: &Py<PyAny>,
    args: &Bound<'py, PyTuple>,
) -> PyResult<Bound<'py, PyAny>> {
    let py = args.py();
    match implementation {
        Implementation::Native => function.bind(py).call1(args),
        Implementation::Python => harness().call_python.bind(py).call1((function, args)),
    }
}

/// Calls `function` with `args` with each implementation, returning both
/// results if both succeeded, and `None` if both raised alike.
///
/// # Panics
///
/// If the implementations disagree.
fn call_both<'py>(
    context: &str,
    function: &Py<PyAny>,
    args: &Bound<'py, PyTuple>,
) -> Option<(Bound<'py, PyAny>, Bound<'py, PyAny>)> {
    agree(
        args.py(),
        context,
        call(Implementation::Native, function, args),
        call(Implementation::Python, function, args),
    )
}

/// Returns a tuple of `args`, panicking if it cannot be made.
fn tuple<'py>(
    py: Python<'py>,
    args: impl IntoPyObject<'py, Target = PyTuple, Output = Bound<'py, PyTuple>>,
) -> Bound<'py, PyTuple> {
    expect_ok(
        py,
        args.into_pyobject(py).map_err(Into::into),
        "making arguments",
    )
}

/// Checks that the implementations agree on whether `message == other`,
/// returning whether it is, or `None` if both raised alike.
///
/// # Panics
///
/// If the implementations disagree.
fn check_eq(context: &str, message: &Bound<'_, PyAny>, other: &Bound<'_, PyAny>) -> Option<bool> {
    let py = message.py();
    let (native, python) = call_both(context, &harness().eq, &tuple(py, (message, other)))?;
    let native = expect_ok(py, native.is_truthy(), context);
    let python = expect_ok(py, python.is_truthy(), context);
    assert_eq!(
        native, python,
        "{context}: native returned {native} but Python {python} for {message:?} and {other:?}"
    );
    Some(native)
}

/// Checks that the implementations shallow copy `message` alike, to a message
/// that holds the same objects, so is equal to it even with NaN fields.
fn check_copy(message: &Bound<'_, PyAny>) {
    let py = message.py();
    let Some((native, python)) = call_both("copy", &harness().copy, &tuple(py, (message,))) else {
        return;
    };
    check_same_message("copy", &native, &python);
    for copied in [&native, &python] {
        let shares_values = harness().shares_values.bind(py).call1((message, copied));
        assert!(
            expect_ok(
                py,
                shares_values.and_then(|shares| shares.is_truthy()),
                "copy"
            ),
            "copy: {copied:?} does not hold the values of {message:?}"
        );
        assert_eq!(
            check_eq("== of a copy", message, copied),
            Some(true),
            "== of a copy: {message:?} is not equal to its copy {copied:?}"
        );
    }
}

/// Checks that the implementations deep copy `message` alike, to a message
/// equal to it. Deep copies share immutable values, so are equal even with
/// NaN fields.
fn check_deepcopy(message: &Bound<'_, PyAny>) {
    let py = message.py();
    let Some((native, python)) = call_both("deepcopy", &harness().deepcopy, &tuple(py, (message,)))
    else {
        return;
    };
    check_same_message("deepcopy", &native, &python);
    for copied in [&native, &python] {
        assert_eq!(
            check_eq("== of a deep copy", message, copied),
            Some(true),
            "== of a deep copy: {message:?} is not equal to its deep copy {copied:?}"
        );
    }
}

/// Checks that the implementations merge `source` into a message from
/// `new_target` alike.
fn check_merge<'py>(
    context: &str,
    source: &Bound<'py, PyAny>,
    new_target: impl Fn() -> Bound<'py, PyAny>,
    ignore_unknown_fields: bool,
) {
    let py = source.py();
    let native_target = new_target();
    let python_target = new_target();
    let merge = &harness().merge;
    let native = call(
        Implementation::Native,
        merge,
        &tuple(py, (&native_target, source, ignore_unknown_fields)),
    );
    let python = call(
        Implementation::Python,
        merge,
        &tuple(py, (&python_target, source, ignore_unknown_fields)),
    );
    if agree(py, context, native, python).is_some() {
        check_same_message(context, &native_target, &python_target);
        check_eq(&format!("== after {context}"), &native_target, source);
    }
}

/// Checks that the implementations compare, copy, and merge a message alike,
/// given the messages they parsed alike.
///
/// # Panics
///
/// If the implementations disagree, or a copy differs from the message.
pub fn check_operations(
    native: &Bound<'_, PyAny>,
    python: &Bound<'_, PyAny>,
    ignore_unknown_fields: bool,
) {
    let py = native.py();
    let class = native.get_type();
    let new_empty = || expect_ok(py, class.call0(), "creating an empty message");
    // The parsed messages hold different objects, so they are not equal if a
    // field is NaN.
    check_eq("== of the parsed messages", native, python);
    check_eq("== of an empty message", &new_empty(), native);
    check_copy(native);
    check_deepcopy(native);
    let new_copy = || {
        expect_ok(
            py,
            harness().deepcopy.bind(py).call1((native,)),
            "deep copying to merge into",
        )
    };
    check_merge(
        "merge_from into a copy",
        native,
        new_copy,
        ignore_unknown_fields,
    );
    check_merge(
        "merge_from into an empty message",
        native,
        new_empty,
        ignore_unknown_fields,
    );
}
