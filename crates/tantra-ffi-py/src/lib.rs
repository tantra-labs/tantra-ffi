//! # व्यापार・魂 `tantra-ffi-py`
//!
//! PyO3 ABI3 extension module compiled into `tantra._tantra` by maturin.
//!
//! ## Responsibilities (Tier 4, ported from `honba-tamashii-py`)
//!
//! * Expose canonical [`tantra_core`] types to Python as exact-decimal value
//!   objects: [`Price`], [`Quantity`], [`Money`], [`InstrumentId`], [`Bar`],
//!   [`Tick`], [`OrderRequest`], [`OrderAck`], [`FillReport`], [`Decision`].
//! * Gate every Python-submitted order through the synchronous
//!   [`tantra_risk::RiskEngine`] (non-bypassable pre-trade gate).
//! * Drive Python strategy callbacks (`on_bar`, `on_tick`, `on_order_event`)
//!   with the GIL held strictly at the callback boundary, releasing it
//!   (`py.detach`) around Rust-side batch work.
//! * Zero-copy export of bars/ticks into Apache Arrow `RecordBatch` streams via
//!   the PyCapsule protocol (`arrow_array_stream`).
//!
//! ## Testing
//!
//! Tests live in `crates/tantra-ffi-py/tests/` and drive the module entirely
//! through Python objects (`Python::attach`, `PyModule::new` + `init_module`),
//! because pyo3 generates Rust-private items for `#[pyclass]`/`#[pyfunction]`.

pub mod arrow_bridge;
pub mod decimal;
pub mod decision;
pub mod error;
pub mod indicators;
pub mod inproc;
pub mod market;
pub mod metrics;
pub mod options;
pub mod orders;
pub mod paper;
pub mod position;
pub mod research;
pub mod risk;
pub mod runner;
pub mod trade_plan;
pub mod types;

use pyo3::create_exception;
use pyo3::exceptions::PyException;
use pyo3::prelude::*;
use pyo3::types::PyModule;

// Custom exceptions (raised across the FFI boundary). Registered on the module
// inside `init_module` below.
//
// Hierarchy (gap 0007): `TantraError(Exception)` is the single base;
// `RiskRefused(TantraError)`; `ConversionError(TantraError, ValueError)`.
create_exception!(_tantra, TantraError, PyException);
create_exception!(_tantra, RiskRefused, TantraError);

static CONVERSION_ERROR: pyo3::sync::PyOnceLock<Py<pyo3::types::PyType>> =
    pyo3::sync::PyOnceLock::new();

/// `ConversionError(TantraError, ValueError)`. `create_exception!` accepts a
/// single base, so the class is built once with `type(name, bases, dict)`.
pub struct ConversionError;

impl ConversionError {
    /// The Python class object (created on first use).
    pub fn type_object(py: Python<'_>) -> PyResult<Bound<'_, pyo3::types::PyType>> {
        CONVERSION_ERROR
            .get_or_try_init(py, || -> PyResult<Py<pyo3::types::PyType>> {
                let bases = (
                    py.get_type::<TantraError>(),
                    py.get_type::<pyo3::exceptions::PyValueError>(),
                );
                let ns = pyo3::types::PyDict::new(py);
                ns.set_item("__module__", "tantra._tantra")?;
                let cls =
                    py.get_type::<pyo3::types::PyType>()
                        .call1(("ConversionError", bases, ns))?;
                Ok(cls.cast_into::<pyo3::types::PyType>()?.unbind())
            })
            .map(|t| t.bind(py).clone())
    }

    /// Build a `ConversionError` carrying `args` (mirrors `create_exception!`).
    pub fn new_err<A>(args: A) -> PyErr
    where
        A: pyo3::PyErrArguments + Send + Sync + 'static,
    {
        Python::attach(|py| match Self::type_object(py) {
            Ok(t) => PyErr::from_type(t, args),
            Err(e) => e,
        })
    }
}

/// Register every class and function onto a Python module.
///
/// This is the single registration point used both by the `#[pymodule]` entry
/// point and by the integration tests in `tests/`.
pub fn init_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add("SCHEMA_VERSION", tantra_core::SCHEMA_VERSION)?;
    m.add("API_VERSION", tantra_core::REST_API_VERSION)?;
    m.add("TantraError", m.py().get_type::<TantraError>())?;
    m.add("RiskRefused", m.py().get_type::<RiskRefused>())?;
    m.add("ConversionError", ConversionError::type_object(m.py())?)?;

    types::init(m)?;
    market::init(m)?;
    orders::init(m)?;
    paper::init(m)?;
    decision::init(m)?;
    risk::init(m)?;
    research::init(m)?;
    runner::init(m)?;
    arrow_bridge::init(m)?;
    inproc::init(m)?;
    metrics::init(m)?;
    options::init(m)?;
    indicators::init(m)?;
    position::init(m)?;
    trade_plan::init(m)?;
    Ok(())
}

/// PyO3 entry point for `tantra._tantra` (maturin renames the cdylib).
#[pymodule(gil_used = false)]
fn _tantra(m: &Bound<'_, PyModule>) -> PyResult<()> {
    init_module(m)
}
