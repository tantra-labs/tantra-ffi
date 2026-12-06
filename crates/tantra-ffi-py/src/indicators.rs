//! Streaming indicators (`Sma`, `Rsi`, `BollingerBands`) delegated to
//! `tantra_market_indicators`. Decimals cross the boundary as `decimal.Decimal`
//! objects converted through the helpers in `decimal.rs` (never floats).

use crate::decimal::{decimal_to_pydecimal, pydecimal_to_decimal};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use tantra_market_indicators::{BollingerBands, Indicator, Rsi, Sma};

fn check_period(period: usize) -> PyResult<usize> {
    if period == 0 {
        return Err(PyValueError::new_err("period must be >= 1, got 0"));
    }
    Ok(period)
}

#[pyclass(name = "RustSma", module = "tantra._tantra")]
pub struct RustSma(Sma);

#[pymethods]
impl RustSma {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Sma::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let v = pydecimal_to_decimal(x)?;
        self.0
            .update(v)
            .map(|d| decimal_to_pydecimal(py, d))
            .transpose()
    }
}

#[pyclass(name = "RustRsi", module = "tantra._tantra")]
pub struct RustRsi(Rsi);

#[pymethods]
impl RustRsi {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Rsi::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let v = pydecimal_to_decimal(x)?;
        self.0
            .update(v)
            .map(|d| decimal_to_pydecimal(py, d))
            .transpose()
    }
}

#[pyclass(name = "RustBollinger", module = "tantra._tantra")]
pub struct RustBollinger(BollingerBands);

type Band<'py> = (Bound<'py, PyAny>, Bound<'py, PyAny>, Bound<'py, PyAny>);

#[pymethods]
impl RustBollinger {
    #[new]
    fn new(period: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        let k = pydecimal_to_decimal(mult)?;
        Ok(Self(BollingerBands::new(check_period(period)?, k)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Band<'py>>> {
        let v = pydecimal_to_decimal(x)?;
        match self.0.update(v) {
            None => Ok(None),
            Some(b) => Ok(Some((
                decimal_to_pydecimal(py, b.upper)?,
                decimal_to_pydecimal(py, b.middle)?,
                decimal_to_pydecimal(py, b.lower)?,
            ))),
        }
    }
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustSma>()?;
    m.add_class::<RustRsi>()?;
    m.add_class::<RustBollinger>()?;
    Ok(())
}
