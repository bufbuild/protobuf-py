//! Output abstraction for JSON serialization, to output either to a string or
//! Python object.

use std::collections::TryReserveError;

use jiter::JsonWriter;
use pyo3::{
    Bound, PyAny, PyErr, PyResult, Python,
    exceptions::{PyMemoryError, PyValueError},
    types::{
        PyBool, PyDict, PyDictMethods as _, PyFloat, PyInt, PyList, PyListMethods as _, PyString,
        PyStringMethods as _,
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
    /// Emit a JSON number from a finite float.
    fn f64(&mut self, value: f64) -> PyResult<()>;
    /// Emit a JSON string value.
    fn str(&mut self, value: &str) -> PyResult<()>;
    /// Emit a JSON string value from a Python string.
    fn py_str(&mut self, value: &Bound<'_, PyString>) -> PyResult<()>;
}

/// A `JsonSink` that writes compact JSON to a byte buffer. Strings are written
/// as `json.dumps(s, ensure_ascii=False)` does.
pub(crate) struct StringSink<'a> {
    writer: JsonWriter<'a>,
    /// Holds a float that `JsonWriter` would write differently from `CPython`.
    float_buf: String,
}

impl<'a> StringSink<'a> {
    pub(crate) fn new(out: &'a mut Vec<u8>) -> Self {
        Self {
            writer: JsonWriter::new(out),
            float_buf: String::new(),
        }
    }

    pub(crate) fn finish(self) {
        self.writer.finish();
    }
}

fn buffer_error(_: TryReserveError) -> PyErr {
    PyMemoryError::new_err(())
}

impl JsonSink for StringSink<'_> {
    fn begin_object(&mut self) -> PyResult<()> {
        self.writer.start_object().map_err(buffer_error)
    }

    fn end_object(&mut self) -> PyResult<()> {
        self.writer.end_object().map_err(buffer_error)
    }

    fn begin_array(&mut self) -> PyResult<()> {
        self.writer.start_array().map_err(buffer_error)
    }

    fn end_array(&mut self) -> PyResult<()> {
        self.writer.end_array().map_err(buffer_error)
    }

    fn key(&mut self, key: &str) -> PyResult<()> {
        self.writer.write_key(key).map_err(buffer_error)
    }

    fn py_key(&mut self, key: &Bound<'_, PyString>) -> PyResult<()> {
        self.key(key.to_str()?)
    }

    fn null(&mut self) -> PyResult<()> {
        self.writer.write_null().map_err(buffer_error)
    }

    fn bool(&mut self, value: bool) -> PyResult<()> {
        self.writer.write_bool(value).map_err(buffer_error)
    }

    fn i64(&mut self, value: i64) -> PyResult<()> {
        self.writer.write_i64(value).map_err(buffer_error)
    }

    fn f64(&mut self, value: f64) -> PyResult<()> {
        // `JsonWriter` writes fixed notation for `1e-5 <= |f| < 1e-4` and a
        // single digit negative exponent for `1e-9 <= |f| < 1e-5`, where
        // `CPython` writes `1.234e-05`. Otherwise its notation is the same.
        if (1e-9..1e-4).contains(&value.abs()) {
            self.float_buf.clear();
            write_float(&mut self.float_buf, value);
            self.writer.write_raw(&self.float_buf)
        } else {
            self.writer.write_f64(value)
        }
        .map_err(buffer_error)
    }

    fn str(&mut self, value: &str) -> PyResult<()> {
        self.writer.write_str(value).map_err(buffer_error)
    }

    fn py_str(&mut self, value: &Bound<'_, PyString>) -> PyResult<()> {
        self.str(value.to_str()?)
    }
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

    fn f64(&mut self, value: f64) -> PyResult<()> {
        let value = PyFloat::new(self.py, value);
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
