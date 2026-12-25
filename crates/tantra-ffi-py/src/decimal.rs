//! `decimal.Decimal` <-> `rust_decimal::Decimal` conversion helpers.
//!
//! The Zero Floats Policy applies across the FFI boundary: money is always
//! exchanged as exact decimal strings. All conversion goes through the `str`
//! representation (Python `decimal.Decimal` and `rust_decimal` are both
//! round-trip stable on their exact string forms).

use pyo3::prelude::*;
use pyo3::types::PyAny;
use rust_decimal::Decimal;
use std::str::FromStr;

use crate::ConversionError;

/// The dotted name of Python's `decimal` module.
const DECIMAL_MODULE: &str = "decimal";

/// Largest scale `rust_decimal` can represent.
const MAX_SCALE: u32 = 28;

fn rejected_type(obj: &Bound<'_, PyAny>) -> pyo3::PyErr {
    let name = obj
        .get_type()
        .name()
        .map(|n| n.to_string())
        .unwrap_or_else(|_| "object".to_owned());
    if name == "float" || name == "bool" {
        ConversionError::new_err(format!(
            "{name} is not accepted as a decimal (zero-floats policy); pass a decimal.Decimal or a string"
        ))
    } else {
        ConversionError::new_err(format!(
            "unsupported decimal input type {name}; pass a decimal.Decimal, str or int"
        ))
    }
}

/// Parse a decimal text (plain or exponent notation) strictly.
fn parse_text(s: &str) -> PyResult<Decimal> {
    let t = s.trim();
    let lower = t.to_ascii_lowercase();
    let body = lower.trim_start_matches(['+', '-']);
    if body.is_empty()
        || body.starts_with("nan")
        || body.starts_with("inf")
        || body.starts_with("snan")
    {
        return Err(ConversionError::new_err(format!(
            "invalid decimal {s:?}: NaN and Infinity are not accepted"
        )));
    }
    // `rust_decimal` silently rounds past its maximum scale, so check first.
    let (mantissa, exp) = match lower.split_once('e') {
        Some((m, e)) => {
            let exp = e.parse::<i64>().map_err(|_| {
                ConversionError::new_err(format!("invalid decimal {s:?}: bad exponent"))
            })?;
            (m, exp)
        }
        None => (lower.as_str(), 0),
    };
    let frac = mantissa.split_once('.').map_or(0, |(_, f)| f.len()) as i64;
    let scale_too_big = || {
        ConversionError::new_err(format!(
            "decimal {s:?} exceeds the maximum scale of {MAX_SCALE}"
        ))
    };
    match frac.checked_sub(exp) {
        Some(sc) if sc <= i64::from(MAX_SCALE) => {}
        _ => return Err(scale_too_big()),
    }
    let parsed = if lower.contains('e') {
        Decimal::from_scientific(&lower)
    } else {
        Decimal::from_str(t)
    };
    let d = parsed.map_err(|e| {
        if matches!(
            e,
            rust_decimal::Error::ExceedsMaximumPossibleValue
                | rust_decimal::Error::LessThanMinimumPossibleValue
        ) {
            ConversionError::new_err(format!(
                "decimal {s:?} exceeds the maximum magnitude (2^96)"
            ))
        } else {
            ConversionError::new_err(format!("invalid decimal {s:?}: {e}"))
        }
    })?;
    if d.scale() > MAX_SCALE {
        return Err(scale_too_big());
    }
    Ok(d)
}

/// Extract the exact decimal string of an accepted Python object.
///
/// Accepts `decimal.Decimal` (finite only), `str`, `int` (not `bool`) and the
/// native `Price`/`Quantity` value objects (via `to_str()`). `float`, `bool`
/// and everything else raise [`ConversionError`].
fn object_decimal_string(obj: &Bound<'_, PyAny>) -> PyResult<String> {
    let py = obj.py();
    if obj.is_instance_of::<pyo3::types::PyBool>() || obj.is_instance_of::<pyo3::types::PyFloat>() {
        return Err(rejected_type(obj));
    }
    if obj.is_instance_of::<pyo3::types::PyString>() {
        return obj.extract::<String>();
    }
    if obj.is_instance_of::<pyo3::types::PyInt>() {
        return obj.str()?.extract();
    }
    let decimal_cls = py.import(DECIMAL_MODULE)?.getattr("Decimal")?;
    if obj.is_instance(&decimal_cls)? {
        if !obj.call_method0("is_finite")?.is_truthy()? {
            return Err(ConversionError::new_err(
                "invalid decimal: NaN and Infinity are not accepted",
            ));
        }
        return builtins_format_f(obj);
    }
    if obj.hasattr("to_str")? {
        return obj
            .call_method0("to_str")?
            .extract::<String>()
            .map_err(|e| ConversionError::new_err(format!("could not read decimal value: {e}")));
    }
    Err(rejected_type(obj))
}

/// `format(d, "f")`: positional notation, so exponents (`1E+2`) expand.
fn builtins_format_f(obj: &Bound<'_, PyAny>) -> PyResult<String> {
    obj.call_method1("__format__", ("f",))?.extract()
}

/// Convert an accepted Python decimal-like object to a `rust_decimal::Decimal`
/// (strict; see [`object_decimal_string`]). Raises [`ConversionError`] otherwise.
pub fn pydecimal_to_decimal(obj: &Bound<'_, PyAny>) -> PyResult<Decimal> {
    parse_text(&object_decimal_string(obj)?)
}

/// Convert a Python `decimal.Decimal` (or any `__str__` object) to an exact
/// decimal string.
pub fn pydecimal_to_string(obj: &Bound<'_, PyAny>) -> PyResult<String> {
    object_decimal_string(obj)
}

/// Build a Python `decimal.Decimal` from an exact decimal string.
pub fn decimal_from_string<'py>(py: Python<'py>, s: &str) -> PyResult<Bound<'py, PyAny>> {
    let decimal_mod = py.import(DECIMAL_MODULE)?;
    decimal_mod.call_method1("Decimal", (s,))
}

/// Build a Python `decimal.Decimal` from a `rust_decimal::Decimal`.
pub fn decimal_to_pydecimal<'py>(py: Python<'py>, d: Decimal) -> PyResult<Bound<'py, PyAny>> {
    // Normalise negative zero (`-0`) to positive zero: it compares equal but
    // stringifies/hashes differently (gap 0015).
    let d = if d.is_zero() { Decimal::ZERO } else { d };
    decimal_from_string(py, &d.to_string())
}

/// The empty decimal string is not a valid `Decimal` — this is the canonical
/// `Decimal("0")` as a Python object.
pub fn zero_pydecimal<'py>(py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
    decimal_from_string(py, "0")
}
