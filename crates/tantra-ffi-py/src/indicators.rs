//! Streaming indicators (`Sma`, `Ema`, `Macd`, `Rsi`, `BollingerBands`, `Atr`, `Supertrend`) delegated to
//! `tantra_market_indicators`. Decimals cross the boundary as `decimal.Decimal`
//! objects converted through the helpers in `decimal.rs` (never floats).

use crate::decimal::{decimal_to_pydecimal, pydecimal_to_decimal};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rust_decimal::Decimal;
use tantra_market_indicators::{
    Atr, BollingerBands, Ema, EmaSeed, Indicator, Macd, Rsi, Sma, Supertrend,
};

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

fn parse_seed(seed: &str) -> PyResult<EmaSeed> {
    match seed {
        "sma" => Ok(EmaSeed::Sma),
        "first" => Ok(EmaSeed::First),
        other => Err(PyValueError::new_err(format!(
            "seed must be 'sma' or 'first', got '{other}'"
        ))),
    }
}

#[pyclass(name = "RustEma", module = "tantra._tantra")]
pub struct RustEma(Ema);

#[pymethods]
impl RustEma {
    #[new]
    fn new(period: usize, seed: &str) -> PyResult<Self> {
        Ok(Self(Ema::with_seed(
            check_period(period)?,
            parse_seed(seed)?,
        )))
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

#[pyclass(name = "RustMacd", module = "tantra._tantra")]
pub struct RustMacd(Macd);

#[pymethods]
impl RustMacd {
    #[new]
    fn new(fast: usize, slow: usize, signal: usize, seed: &str) -> PyResult<Self> {
        check_period(fast)?;
        check_period(slow)?;
        check_period(signal)?;
        if fast >= slow {
            return Err(PyValueError::new_err(format!(
                "fast must be less than slow, got {fast} and {slow}"
            )));
        }
        Ok(Self(Macd::with_seed(fast, slow, signal, parse_seed(seed)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Band<'py>>> {
        let v = pydecimal_to_decimal(x)?;
        match self.0.update(v) {
            None => Ok(None),
            Some(m) => Ok(Some((
                decimal_to_pydecimal(py, m.macd)?,
                decimal_to_pydecimal(py, m.signal)?,
                decimal_to_pydecimal(py, m.histogram)?,
            ))),
        }
    }
}

/// ATR wrapper. With `include_first_bar = false` the first bar only seeds the previous
/// close: the second bar is fed with its range widened to the previous close, which
/// makes its true range equal `max(h - l, |h - pc|, |l - pc|)`.
#[pyclass(name = "RustAtr", module = "tantra._tantra")]
pub struct RustAtr {
    inner: Atr,
    /// Previous close to widen the next bar's range with (set once, after a skipped first bar).
    widen_with: Option<Decimal>,
    skip_next: bool,
}

#[pymethods]
impl RustAtr {
    #[new]
    #[pyo3(signature = (period, include_first_bar=true))]
    fn new(period: usize, include_first_bar: bool) -> PyResult<Self> {
        Ok(Self {
            inner: Atr::new(check_period(period)?),
            widen_with: None,
            skip_next: !include_first_bar,
        })
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let (mut h, mut l, c) = (
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        if self.skip_next {
            self.skip_next = false;
            self.widen_with = Some(c);
            return Ok(None);
        }
        if let Some(pc) = self.widen_with.take() {
            h = h.max(pc);
            l = l.min(pc);
        }
        self.inner
            .update_hlc(h, l, c)
            .map(|d| decimal_to_pydecimal(py, d))
            .transpose()
    }
}

#[pyclass(name = "RustSupertrend", module = "tantra._tantra")]
pub struct RustSupertrend(Supertrend);

#[pymethods]
impl RustSupertrend {
    #[new]
    fn new(period: usize, multiplier: &Bound<'_, PyAny>) -> PyResult<Self> {
        let m = pydecimal_to_decimal(multiplier)?;
        if m < Decimal::ZERO {
            return Err(PyValueError::new_err("multiplier must be >= 0"));
        }
        Ok(Self(Supertrend::new(check_period(period)?, m)))
    }

    /// Returns `(value, is_uptrend)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, bool)>> {
        let (h, l, c) = (
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match self.0.update_hlc(h, l, c) {
            None => Ok(None),
            Some(v) => Ok(Some((decimal_to_pydecimal(py, v)?, self.0.is_uptrend()))),
        }
    }
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustSma>()?;
    m.add_class::<RustRsi>()?;
    m.add_class::<RustBollinger>()?;
    m.add_class::<RustEma>()?;
    m.add_class::<RustMacd>()?;
    m.add_class::<RustAtr>()?;
    m.add_class::<RustSupertrend>()?;
    Ok(())
}
