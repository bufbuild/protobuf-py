//! Output abstraction for JSON serialization, to output either to a string or
//! Python object.

use num_bigint::BigInt;
use pyo3::{
    Bound, PyAny, PyResult, Python,
    exceptions::PyValueError,
    types::{
        PyAnyMethods as _, PyBool, PyDict, PyDictMethods as _, PyFloat, PyInt, PyList,
        PyListMethods as _, PyString, PyStringMethods as _,
    },
};

/// A streaming sink for JSON output.
pub(crate) trait JsonSink {
    /// Begin a JSON object.
    fn begin_object(&mut self) -> PyResult<()>;
    /// End a JSON object.
    fn end_object(&mut self) -> PyResult<()>;
    /// Begin a JSON array.
    fn begin_array(&mut self) -> PyResult<()>;
    /// End a JSON array.
    fn end_array(&mut self) -> PyResult<()>;
    /// Emit a key.
    fn key(&mut self, key: &str) -> PyResult<()>;
    /// Emit a key from a Python string.
    fn py_key(&mut self, key: &Bound<'_, PyString>) -> PyResult<()>;
    /// Emit a null value.
    fn null(&mut self) -> PyResult<()>;
    /// Emit a boolean value.
    fn bool(&mut self, value: bool) -> PyResult<()>;
    /// Emit a JSON integer value (value must be within 32-bit).
    fn i64(&mut self, value: i64) -> PyResult<()>;
    /// Emit a JSON number from a Python object (int or float).
    fn py_number(&mut self, value: &Bound<'_, PyAny>) -> PyResult<()>;
    /// Emit a JSON string value.
    fn str(&mut self, value: &str) -> PyResult<()>;
    /// Emit a JSON string value from a Python string.
    fn py_str(&mut self, value: &Bound<'_, PyString>) -> PyResult<()>;
}

/// A container frame tracking whether the next element needs a leading comma.
struct Frame {
    /// Whether this container is an array (values self-separate) vs an object
    /// (keys handle separation).
    array: bool,
    /// Whether the container is still empty.
    empty: bool,
}

/// A `JsonSink` that builds a compact JSON string.
pub(crate) struct StringSink {
    out: String,
    stack: Vec<Frame>,
}

impl StringSink {
    pub(crate) fn new() -> Self {
        Self {
            out: String::new(),
            stack: Vec::new(),
        }
    }

    pub(crate) fn finish(self) -> String {
        self.out
    }

    /// Emits a separator before a value if the enclosing container is an array
    /// and already has an element. Object values follow a key that already
    /// wrote the separator and colon, so no-op there.
    fn before_value(&mut self) {
        if let Some(frame) = self.stack.last_mut()
            && frame.array
        {
            if !frame.empty {
                self.out.push(',');
            }
            frame.empty = false;
        }
    }
}

impl JsonSink for StringSink {
    fn begin_object(&mut self) -> PyResult<()> {
        self.before_value();
        self.out.push('{');
        self.stack.push(Frame {
            array: false,
            empty: true,
        });
        Ok(())
    }

    fn end_object(&mut self) -> PyResult<()> {
        self.stack.pop();
        self.out.push('}');
        Ok(())
    }

    fn begin_array(&mut self) -> PyResult<()> {
        self.before_value();
        self.out.push('[');
        self.stack.push(Frame {
            array: true,
            empty: true,
        });
        Ok(())
    }

    fn end_array(&mut self) -> PyResult<()> {
        self.stack.pop();
        self.out.push(']');
        Ok(())
    }

    fn key(&mut self, key: &str) -> PyResult<()> {
        if let Some(frame) = self.stack.last_mut() {
            if !frame.empty {
                self.out.push(',');
            }
            frame.empty = false;
        }
        write_escaped(&mut self.out, key);
        self.out.push(':');
        Ok(())
    }

    fn py_key(&mut self, key: &Bound<'_, PyString>) -> PyResult<()> {
        self.key(key.to_str()?)
    }

    fn null(&mut self) -> PyResult<()> {
        self.before_value();
        self.out.push_str("null");
        Ok(())
    }

    fn bool(&mut self, value: bool) -> PyResult<()> {
        self.before_value();
        self.out.push_str(if value { "true" } else { "false" });
        Ok(())
    }

    fn i64(&mut self, value: i64) -> PyResult<()> {
        self.before_value();
        let mut buf = itoa::Buffer::new();
        self.out.push_str(buf.format(value));
        Ok(())
    }

    fn py_number(&mut self, value: &Bound<'_, PyAny>) -> PyResult<()> {
        if value.is_instance_of::<PyFloat>() {
            let float_value = value.extract::<f64>()?;
            self.before_value();
            write_float(&mut self.out, float_value);
            return Ok(());
        } else if let Ok(int_value) = value.extract::<i64>() {
            return self.i64(int_value);
        }
        // An integer too large for an i64.
        let digits = int_digits(value)?;
        self.before_value();
        self.out.push_str(&digits);
        Ok(())
    }

    fn str(&mut self, value: &str) -> PyResult<()> {
        self.before_value();
        write_escaped(&mut self.out, value);
        Ok(())
    }

    fn py_str(&mut self, value: &Bound<'_, PyString>) -> PyResult<()> {
        self.str(value.to_str()?)
    }
}

/// Returns the digits of an integer of any size.
pub(crate) fn int_digits(value: &Bound<'_, PyAny>) -> PyResult<String> {
    Ok(value.extract::<BigInt>()?.to_string())
}

/// Writes a finite `f` exactly as `CPython`'s `float.__repr__(f)` formats it.
///
/// `ryu` writes the same shortest digits that round-trip, with two
/// differences in notation.
///
/// - The exponent is written as `e16` and `e-7` where `CPython` writes a sign
///   and at least two digits, `e+16` and `e-07`.
/// - `1e-5 <= |f| < 1e-4` is written in fixed notation, `0.00001234`, where
///   `CPython` writes `1.234e-05`.
fn write_float(out: &mut String, f: f64) {
    let mut buffer = ryu::Buffer::new();
    let formatted = buffer.format_finite(f);
    if let Some((mantissa, exponent)) = formatted.split_once('e') {
        let (sign, exponent) = match exponent.strip_prefix('-') {
            Some(exponent) => ('-', exponent),
            None => ('+', exponent),
        };
        out.push_str(mantissa);
        out.push('e');
        out.push(sign);
        if exponent.len() < 2 {
            out.push('0');
        }
        out.push_str(exponent);
        return;
    }
    if f != 0.0 && f.abs() < 1e-4 {
        let (sign, unsigned) = match formatted.strip_prefix('-') {
            Some(unsigned) => ("-", unsigned),
            None => ("", formatted),
        };
        // Always matches, ryu uses scientific notation below 1e-5.
        if let Some(digits) = unsigned.strip_prefix("0.0000") {
            let (first, rest) = digits.split_at(1);
            out.push_str(sign);
            out.push_str(first);
            if !rest.is_empty() {
                out.push('.');
                out.push_str(rest);
            }
            out.push_str("e-05");
            return;
        }
    }
    out.push_str(formatted);
}

/// A container being built by `PyValueSink`.
enum ValueFrame<'py> {
    Object {
        dict: Bound<'py, PyDict>,
        pending_key: Option<Bound<'py, PyString>>,
    },
    Array {
        list: Bound<'py, PyList>,
    },
}

/// A `JsonSink` that builds a Python object tree.
pub(crate) struct PyValueSink<'py> {
    py: Python<'py>,
    root: Option<Bound<'py, PyAny>>,
    stack: Vec<ValueFrame<'py>>,
}

impl<'py> PyValueSink<'py> {
    pub(crate) fn new(py: Python<'py>) -> Self {
        Self {
            py,
            root: None,
            stack: Vec::new(),
        }
    }

    pub(crate) fn finish(self) -> PyResult<Bound<'py, PyAny>> {
        self.root
            .ok_or_else(|| PyValueError::new_err("no JSON value produced"))
    }

    /// Attaches a produced value to the enclosing container (or the root).
    fn attach(&mut self, value: &Bound<'py, PyAny>) -> PyResult<()> {
        match self.stack.last_mut() {
            Some(ValueFrame::Object { dict, pending_key }) => {
                let key = pending_key
                    .take()
                    .ok_or_else(|| PyValueError::new_err("object value without key"))?;
                dict.set_item(key, value)?;
            }
            Some(ValueFrame::Array { list }) => list.append(value)?,
            None => self.root = Some(value.clone()),
        }
        Ok(())
    }
}

impl JsonSink for PyValueSink<'_> {
    fn begin_object(&mut self) -> PyResult<()> {
        let dict = PyDict::new(self.py);
        self.attach(dict.as_any())?;
        self.stack.push(ValueFrame::Object {
            dict,
            pending_key: None,
        });
        Ok(())
    }

    fn end_object(&mut self) -> PyResult<()> {
        self.stack.pop();
        Ok(())
    }

    fn begin_array(&mut self) -> PyResult<()> {
        let list = PyList::empty(self.py);
        self.attach(list.as_any())?;
        self.stack.push(ValueFrame::Array { list });
        Ok(())
    }

    fn end_array(&mut self) -> PyResult<()> {
        self.stack.pop();
        Ok(())
    }

    fn key(&mut self, key: &str) -> PyResult<()> {
        self.set_pending_key(PyString::new(self.py, key))
    }

    fn py_key(&mut self, key: &Bound<'_, PyString>) -> PyResult<()> {
        // Reuse the existing Python string as the dict key (rebind to the sink's
        // GIL lifetime).
        let key = key.clone().unbind().into_bound(self.py);
        self.set_pending_key(key)
    }

    fn null(&mut self) -> PyResult<()> {
        self.attach(self.py.None().bind(self.py))
    }

    fn bool(&mut self, value: bool) -> PyResult<()> {
        let value = PyBool::new(self.py, value);
        self.attach(&value)
    }

    fn i64(&mut self, value: i64) -> PyResult<()> {
        let value = PyInt::new(self.py, value);
        self.attach(&value)
    }

    fn py_number(&mut self, value: &Bound<'_, PyAny>) -> PyResult<()> {
        // Rebind to the sink's GIL lifetime.
        let value = value.clone().unbind().into_bound(self.py);
        self.attach(&value)
    }

    fn str(&mut self, value: &str) -> PyResult<()> {
        let value = PyString::new(self.py, value);
        self.attach(&value)
    }

    fn py_str(&mut self, value: &Bound<'_, PyString>) -> PyResult<()> {
        // Rebind to the sink's GIL lifetime.
        let value = value.clone().unbind().into_bound(self.py);
        self.attach(&value)
    }
}

impl<'py> PyValueSink<'py> {
    fn set_pending_key(&mut self, key: Bound<'py, PyString>) -> PyResult<()> {
        match self.stack.last_mut() {
            Some(ValueFrame::Object { pending_key, .. }) => {
                *pending_key = Some(key);
                Ok(())
            }
            _ => Err(PyValueError::new_err("object key outside of object")),
        }
    }
}

/// Writes `s` as a quoted, escaped JSON string, matching `CPython`'s
/// `json.dumps(s, ensure_ascii=False)`: escape `"`, `\`, and control
/// characters; pass everything else (including non-ASCII) through unchanged.
fn write_escaped(out: &mut String, s: &str) {
    use std::fmt::Write as _;

    out.reserve(s.len() + 2);
    out.push('"');
    let bytes = s.as_bytes();
    let mut start = 0;
    // Scan for the next byte needing an escape and bulk-copy the clean run
    // before it. Escape-triggering bytes are all ASCII, so they never occur
    // inside a multi-byte UTF-8 sequence and slicing at them is boundary-safe.
    while let Some(pos) = bytes[start..]
        .iter()
        .position(|&b| b < 0x20 || b == b'"' || b == b'\\')
    {
        let i = start + pos;
        out.push_str(&s[start..i]);
        match bytes[i] {
            b'"' => out.push_str("\\\""),
            b'\\' => out.push_str("\\\\"),
            b'\n' => out.push_str("\\n"),
            b'\r' => out.push_str("\\r"),
            b'\t' => out.push_str("\\t"),
            0x08 => out.push_str("\\b"),
            0x0C => out.push_str("\\f"),
            b => {
                let _ = write!(out, "\\u{b:04x}");
            }
        }
        start = i + 1;
    }
    out.push_str(&s[start..]);
    out.push('"');
}
