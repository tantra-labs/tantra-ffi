//! Streaming indicators (`Sma`, `Ema`, `Macd`, `Rsi`, `BollingerBands`, `Atr`, `Supertrend`, `WilliamsR`, `Aroon`, `Vortex`, `Donchian`, `AdrPct`, `Obv`, `Cci`, `ChaikinMoneyFlow`, `Cmo`) delegated to
//! `tantra_market_compute::indicators`. Decimals cross the boundary as `decimal.Decimal`
//! objects converted through the helpers in `decimal.rs` (never floats).

use crate::decimal::{decimal_to_pydecimal, pydecimal_to_decimal};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use rust_decimal::Decimal;
use tantra_market_compute::indicators::{
    AccumulationDistribution, AdrPct, AdvanceDeclineLine, Adx, Alma, Aroon, Atr, AwesomeOscillator,
    Beta, BollingerBands, BollingerBandwidth, BollingerPercentB, Cci, ChaikinMoneyFlow,
    ChaikinOscillator, ChaikinVolatility, ChandeKrollStop, ChandelierExit, ChoppinessIndex, Cmo,
    ConnorsRsi, CoppockCurve, Correlation, Covariance, Dema, Donchian, EaseOfMovement, Ema,
    EmaSeed, Envelope, FibonacciRetracement, ForceIndex, HistoricalVolatility, HullMa,
    HurstExponent, Indicator, Kama, Kdj, KdjMa, KeltnerChannels, KlingerOscillator,
    LinearRegression, Lsma, Macd, McClellanOscillator, McGinleyDynamic, Mfi, Momentum, Obv,
    ParabolicSar, PriceVolumeTrend, PutCallRatio, RelativeVigorIndex, Rma, Roc, Rsi, Sma,
    StandardDeviation, StochRsi, Stochastic, Supertrend, Tema, Trin, Tsi, UltimateOscillator,
    UpDownVolumeRatio, VolatilityStop, VolumeOscillator, Vortex, Vwma, WilliamsFractals, WilliamsR,
    Wma, ZScore,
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

fn opt_dec<'py>(py: Python<'py>, d: Option<Decimal>) -> PyResult<Option<Bound<'py, PyAny>>> {
    d.map(|d| decimal_to_pydecimal(py, d)).transpose()
}

#[pyclass(name = "RustWilliamsR", module = "tantra._tantra")]
pub struct RustWilliamsR(WilliamsR);

#[pymethods]
impl RustWilliamsR {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(WilliamsR::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustAroon", module = "tantra._tantra")]
pub struct RustAroon(Aroon);

#[pymethods]
impl RustAroon {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Aroon::new(check_period(period)?)))
    }

    /// Returns `(up, down, oscillator)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Band<'py>>> {
        match self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?)
        {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.up)?,
                decimal_to_pydecimal(py, v.down)?,
                decimal_to_pydecimal(py, v.up - v.down)?,
            ))),
        }
    }
}

#[pyclass(name = "RustVortex", module = "tantra._tantra")]
pub struct RustVortex(Vortex);

#[pymethods]
impl RustVortex {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Vortex::new(check_period(period)?)))
    }

    /// Returns `(plus, minus)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, Bound<'py, PyAny>)>> {
        match self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        ) {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.vi_plus)?,
                decimal_to_pydecimal(py, v.vi_minus)?,
            ))),
        }
    }
}

#[pyclass(name = "RustDonchian", module = "tantra._tantra")]
pub struct RustDonchian(Donchian);

#[pymethods]
impl RustDonchian {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Donchian::new(check_period(period)?)))
    }

    /// Returns `(upper, lower)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, Bound<'py, PyAny>)>> {
        match self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?)
        {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.upper)?,
                decimal_to_pydecimal(py, v.lower)?,
            ))),
        }
    }
}

#[pyclass(name = "RustAdrPct", module = "tantra._tantra")]
pub struct RustAdrPct(AdrPct);

#[pymethods]
impl RustAdrPct {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(AdrPct::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        opt_dec(py, r)
    }
}

/// OBV wrapper: the Rust indicator consumes a core `Bar`, so close/volume are lifted into one
/// (open/high/low = close, epoch timestamp; OBV reads only close and volume).
#[pyclass(name = "RustObv", module = "tantra._tantra")]
pub struct RustObv(Obv);

#[pymethods]
impl RustObv {
    #[new]
    fn new() -> Self {
        Self(Obv::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let c = crate::types::price_from_any(close)?;
        let instrument = tantra_core::InstrumentId::try_new(tantra_core::Exchange::Nse, "OBV")
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        let bar = tantra_core::Bar {
            instrument,
            open: c,
            high: c,
            low: c,
            close: c,
            volume: crate::types::quantity_from_any(volume)?,
            timestamp: chrono::DateTime::<chrono::Utc>::UNIX_EPOCH,
            interval: tantra_core::Timeframe::M1,
        };
        let v = self.0.update(&bar).unwrap_or(Decimal::ZERO);
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustCci", module = "tantra._tantra")]
pub struct RustCci(Cci);

#[pymethods]
impl RustCci {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Cci::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustChaikinMoneyFlow", module = "tantra._tantra")]
pub struct RustChaikinMoneyFlow(ChaikinMoneyFlow);

#[pymethods]
impl RustChaikinMoneyFlow {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(ChaikinMoneyFlow::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlcv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustCmo", module = "tantra._tantra")]
pub struct RustCmo(Cmo);

#[pymethods]
impl RustCmo {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Cmo::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update(pydecimal_to_decimal(x)?);
        opt_dec(py, r)
    }
}

/// Single-`Decimal`-input indicators share one wrapper shape.
macro_rules! scalar_wrapper {
    ($name:ident, $py:literal, $ty:ty) => {
        #[pyclass(name = $py, module = "tantra._tantra")]
        pub struct $name($ty);

        #[pymethods]
        impl $name {
            #[new]
            fn new(period: usize) -> PyResult<Self> {
                Ok(Self(<$ty>::new(check_period(period)?)))
            }

            fn update<'py>(
                &mut self,
                py: Python<'py>,
                x: &Bound<'py, PyAny>,
            ) -> PyResult<Option<Bound<'py, PyAny>>> {
                let r = self.0.update(pydecimal_to_decimal(x)?);
                opt_dec(py, r)
            }
        }
    };
}

scalar_wrapper!(RustRoc, "RustRoc", Roc);
scalar_wrapper!(RustHullMa, "RustHullMa", HullMa);
scalar_wrapper!(RustRma, "RustRma", Rma);

scalar_wrapper!(RustWma, "RustWma", Wma);
scalar_wrapper!(RustDema, "RustDema", Dema);
scalar_wrapper!(RustTema, "RustTema", Tema);
scalar_wrapper!(RustMomentum, "RustMomentum", Momentum);

#[pyclass(name = "RustKama", module = "tantra._tantra")]
pub struct RustKama(Kama);

#[pymethods]
impl RustKama {
    #[new]
    fn new(period: usize, fast: usize, slow: usize) -> PyResult<Self> {
        check_period(period)?;
        if fast == 0 || fast >= slow {
            return Err(PyValueError::new_err(format!(
                "fast must be less than slow, got {fast} and {slow}"
            )));
        }
        Ok(Self(Kama::new(period, fast, slow)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update(pydecimal_to_decimal(x)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustLsma", module = "tantra._tantra")]
pub struct RustLsma(Lsma);

#[pymethods]
impl RustLsma {
    #[new]
    fn new(period: usize, offset: usize) -> PyResult<Self> {
        if period < 2 {
            return Err(PyValueError::new_err(format!(
                "period must be >= 2, got {period}"
            )));
        }
        Ok(Self(Lsma::new(period, offset)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update(pydecimal_to_decimal(x)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustMcGinleyDynamic", module = "tantra._tantra")]
pub struct RustMcGinleyDynamic(McGinleyDynamic);

#[pymethods]
impl RustMcGinleyDynamic {
    #[new]
    fn new(period: usize, k: &Bound<'_, PyAny>) -> PyResult<Self> {
        check_period(period)?;
        let k = pydecimal_to_decimal(k)?;
        if k <= Decimal::ZERO {
            return Err(PyValueError::new_err(format!("k must be > 0, got {k}")));
        }
        Ok(Self(McGinleyDynamic::new(period, k)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self
            .0
            .update(pydecimal_to_decimal(x)?)
            .unwrap_or(Decimal::ZERO);
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustVwma", module = "tantra._tantra")]
pub struct RustVwma(Vwma);

#[pymethods]
impl RustVwma {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Vwma::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_cv(pydecimal_to_decimal(close)?, pydecimal_to_decimal(volume)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustAwesomeOscillator", module = "tantra._tantra")]
pub struct RustAwesomeOscillator(AwesomeOscillator);

#[pymethods]
impl RustAwesomeOscillator {
    #[new]
    fn new(fast: usize, slow: usize) -> PyResult<Self> {
        Ok(Self(AwesomeOscillator::new(
            check_period(fast)?,
            check_period(slow)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustForceIndex", module = "tantra._tantra")]
pub struct RustForceIndex(ForceIndex);

#[pymethods]
impl RustForceIndex {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(ForceIndex::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_cv(pydecimal_to_decimal(close)?, pydecimal_to_decimal(volume)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustPriceVolumeTrend", module = "tantra._tantra")]
pub struct RustPriceVolumeTrend(PriceVolumeTrend);

#[pymethods]
impl RustPriceVolumeTrend {
    #[new]
    fn new() -> Self {
        Self(PriceVolumeTrend::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self
            .0
            .update_cv(pydecimal_to_decimal(close)?, pydecimal_to_decimal(volume)?);
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustAccumulationDistribution", module = "tantra._tantra")]
pub struct RustAccumulationDistribution(AccumulationDistribution);

#[pymethods]
impl RustAccumulationDistribution {
    #[new]
    fn new() -> Self {
        Self(AccumulationDistribution::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self.0.update_hlcv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
        );
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustMfi", module = "tantra._tantra")]
pub struct RustMfi(Mfi);

#[pymethods]
impl RustMfi {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Mfi::new(check_period(period)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlcv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustKst", module = "tantra._tantra")]
pub struct RustKst(tantra_market_compute::indicators::Kst);

#[pymethods]
impl RustKst {
    #[new]
    fn new(roc: [usize; 4], sma: [usize; 4], signal: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::Kst::with_periods(roc, sma, signal)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(kst, signal)` once both exist.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self.0.update_kst(pydecimal_to_decimal(close)?) {
            None => Ok(None),
            Some(v) => Ok(Some(dec2(py, v.kst, v.signal)?)),
        }
    }
}

#[pyclass(name = "RustFisher", module = "tantra._tantra")]
pub struct RustFisher(tantra_market_compute::indicators::FisherTransform);

#[pymethods]
impl RustFisher {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::FisherTransform::try_new(length)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(fisher, trigger)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?)
        {
            None => Ok(None),
            Some(v) => Ok(Some(dec2(py, v.fisher, v.trigger)?)),
        }
    }
}

#[pyclass(name = "RustVwap", module = "tantra._tantra")]
pub struct RustVwap(tantra_market_compute::indicators::Vwap);

#[pymethods]
impl RustVwap {
    #[new]
    fn new(band_mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        tantra_market_compute::indicators::Vwap::with_band_mult(pydecimal_to_decimal(band_mult)?)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(vwap, upper, lower)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
        ts: i64,
    ) -> PyResult<(Bound<'py, PyAny>, Bound<'py, PyAny>, Bound<'py, PyAny>)> {
        let v = self.0.update_hlcv_ts(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
            ts,
        );
        Ok((
            decimal_to_pydecimal(py, v.vwap)?,
            decimal_to_pydecimal(py, v.upper)?,
            decimal_to_pydecimal(py, v.lower)?,
        ))
    }
}

#[pyclass(name = "RustIchimoku", module = "tantra._tantra")]
pub struct RustIchimoku(tantra_market_compute::indicators::Ichimoku);

#[pymethods]
impl RustIchimoku {
    #[new]
    fn new(tenkan: usize, kijun: usize, senkou_b: usize, displacement: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::Ichimoku::with_displacement(
            tenkan,
            kijun,
            senkou_b,
            displacement,
        )
        .map(Self)
        .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(span_a, span_b)` once warm.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?)
        {
            None => Ok(None),
            Some(v) => Ok(Some(dec2(py, v.span_a, v.span_b)?)),
        }
    }
}

type Septet<'py> = (
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
);

#[pyclass(name = "RustPivotPoints", module = "tantra._tantra")]
pub struct RustPivotPoints(tantra_market_compute::indicators::PivotPoints);

#[pymethods]
impl RustPivotPoints {
    #[new]
    fn new(mode: &str) -> PyResult<Self> {
        use tantra_market_compute::indicators::PivotStyle;
        let style = match mode {
            "standard" => PivotStyle::Classic,
            "fibonacci" => PivotStyle::Fibonacci,
            "camarilla" => PivotStyle::Camarilla,
            "woodie" => PivotStyle::Woodie,
            other => {
                return Err(PyValueError::new_err(format!(
                    "unknown pivot mode {other:?}"
                )));
            }
        };
        Ok(Self(tantra_market_compute::indicators::PivotPoints::new(
            style,
        )))
    }

    /// Returns `(pp, r1, r2, r3, s1, s2, s3)` once the first session has closed.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        ts: i64,
    ) -> PyResult<Option<Septet<'py>>> {
        let Some(v) = self.0.update_hlc_ts(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            ts,
        ) else {
            return Ok(None);
        };
        let (Some(r3), Some(s3)) = (v.r3, v.s3) else {
            return Err(PyValueError::new_err("pivot level r3/s3 unavailable"));
        };
        Ok(Some((
            decimal_to_pydecimal(py, v.pivot)?,
            decimal_to_pydecimal(py, v.r1)?,
            decimal_to_pydecimal(py, v.r2)?,
            decimal_to_pydecimal(py, r3)?,
            decimal_to_pydecimal(py, v.s1)?,
            decimal_to_pydecimal(py, v.s2)?,
            decimal_to_pydecimal(py, s3)?,
        )))
    }
}

#[pyclass(name = "RustTrix", module = "tantra._tantra")]
pub struct RustTrix(tantra_market_compute::indicators::Trix);

#[pymethods]
impl RustTrix {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::Trix::try_new(period)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        use tantra_market_compute::indicators::Indicator;
        match self.0.update(pydecimal_to_decimal(close)?) {
            None => Ok(None),
            Some(v) => Ok(Some(decimal_to_pydecimal(py, v)?)),
        }
    }
}

#[pyclass(name = "RustMassIndex", module = "tantra._tantra")]
pub struct RustMassIndex(tantra_market_compute::indicators::MassIndex);

#[pymethods]
impl RustMassIndex {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::MassIndex::try_new(period)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        match self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?)
        {
            None => Ok(None),
            Some(v) => Ok(Some(decimal_to_pydecimal(py, v)?)),
        }
    }
}

#[pyclass(name = "RustElderRay", module = "tantra._tantra")]
pub struct RustElderRay(tantra_market_compute::indicators::ElderRay);

#[pymethods]
impl RustElderRay {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        tantra_market_compute::indicators::ElderRay::try_new(period)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(bull_power, bear_power)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        ) {
            None => Ok(None),
            Some(v) => Ok(Some(dec2(py, v.bull_power, v.bear_power)?)),
        }
    }
}

#[pyclass(name = "RustCpr", module = "tantra._tantra")]
pub struct RustCpr(tantra_market_compute::indicators::Cpr);

#[pymethods]
impl RustCpr {
    #[new]
    fn new() -> Self {
        Self(tantra_market_compute::indicators::Cpr::new())
    }

    /// Returns `(pivot, bc, tc, width)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Quad<'py>> {
        let v = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        Ok((
            decimal_to_pydecimal(py, v.pivot)?,
            decimal_to_pydecimal(py, v.bc)?,
            decimal_to_pydecimal(py, v.tc)?,
            decimal_to_pydecimal(py, v.width)?,
        ))
    }
}

#[pyclass(name = "RustKeltner", module = "tantra._tantra")]
pub struct RustKeltner(KeltnerChannels);

#[pymethods]
impl RustKeltner {
    #[new]
    fn new(length: usize, atr_length: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        KeltnerChannels::with_periods(length, atr_length, pydecimal_to_decimal(mult)?)
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Returns `(upper, middle, lower)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Triple<'py>>> {
        match self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        ) {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.upper)?,
                decimal_to_pydecimal(py, v.middle)?,
                decimal_to_pydecimal(py, v.lower)?,
            ))),
        }
    }
}

#[pyclass(name = "RustChandelier", module = "tantra._tantra")]
pub struct RustChandelier(ChandelierExit);

#[pymethods]
impl RustChandelier {
    #[new]
    fn new(period: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        let period = check_period(period)?;
        let mult = pydecimal_to_decimal(mult)?;
        if mult < Decimal::ZERO {
            return Err(PyValueError::new_err(format!(
                "mult must be >= 0, got {mult}"
            )));
        }
        Ok(Self(ChandelierExit::new(period, mult)))
    }

    /// Returns `(long_stop, short_stop)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        ) {
            None => Ok(None),
            Some(v) => Ok(Some(dec2(py, v.long_stop, v.short_stop)?)),
        }
    }
}

#[pyclass(name = "RustAdx", module = "tantra._tantra")]
pub struct RustAdx(Adx);

#[pymethods]
impl RustAdx {
    #[new]
    fn new(period: usize) -> PyResult<Self> {
        Ok(Self(Adx::new(check_period(period)?)))
    }

    /// Returns `(adx, plus_di, minus_di)` once warmed up.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Band<'py>>> {
        let adx = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match (adx, self.0.plus_di(), self.0.minus_di()) {
            (Some(a), Some(p), Some(m)) => Ok(Some((
                decimal_to_pydecimal(py, a)?,
                decimal_to_pydecimal(py, p)?,
                decimal_to_pydecimal(py, m)?,
            ))),
            _ => Ok(None),
        }
    }
}

#[pyclass(name = "RustStochastic", module = "tantra._tantra")]
pub struct RustStochastic(Stochastic);

#[pymethods]
impl RustStochastic {
    #[new]
    fn new(period: usize, d_period: usize) -> PyResult<Self> {
        Ok(Self(Stochastic::new(
            check_period(period)?,
            check_period(d_period)?,
        )))
    }

    /// Returns `(k, d)` where `d` is `None` until its SMA is primed.
    #[allow(clippy::type_complexity)]
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, Option<Bound<'py, PyAny>>)>> {
        match self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        ) {
            None => Ok(None),
            Some(v) => Ok(Some((decimal_to_pydecimal(py, v.k)?, opt_dec(py, v.d)?))),
        }
    }
}

#[pyclass(name = "RustParabolicSar", module = "tantra._tantra")]
pub struct RustParabolicSar(ParabolicSar);

#[pymethods]
impl RustParabolicSar {
    #[new]
    fn new(
        af_start: &Bound<'_, PyAny>,
        af_step: &Bound<'_, PyAny>,
        af_max: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let (a, s, m) = (
            pydecimal_to_decimal(af_start)?,
            pydecimal_to_decimal(af_step)?,
            pydecimal_to_decimal(af_max)?,
        );
        if a <= Decimal::ZERO || s <= Decimal::ZERO || m < a {
            return Err(PyValueError::new_err(
                "need af_start > 0, af_step > 0 and af_max >= af_start",
            ));
        }
        Ok(Self(ParabolicSar::with_start(a, s, m)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustUltimateOscillator", module = "tantra._tantra")]
pub struct RustUltimateOscillator(UltimateOscillator);

#[pymethods]
impl RustUltimateOscillator {
    #[new]
    fn new() -> Self {
        Self(UltimateOscillator::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        opt_dec(py, r)
    }
}

fn check_min(name: &str, v: usize, min: usize) -> PyResult<usize> {
    if v < min {
        return Err(PyValueError::new_err(format!(
            "{name} must be >= {min}, got {v}"
        )));
    }
    Ok(v)
}

fn check_mult(name: &str, v: Decimal) -> PyResult<Decimal> {
    if v < Decimal::ZERO {
        return Err(PyValueError::new_err(format!("{name} must be >= 0")));
    }
    Ok(v)
}

#[pyclass(name = "RustBollingerBandwidth", module = "tantra._tantra")]
pub struct RustBollingerBandwidth(BollingerBandwidth);

#[pymethods]
impl RustBollingerBandwidth {
    #[new]
    fn new(period: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        let k = check_mult("mult", pydecimal_to_decimal(mult)?)?;
        Ok(Self(BollingerBandwidth::new(check_period(period)?, k)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(x)?))
    }
}

#[pyclass(name = "RustBollingerPercentB", module = "tantra._tantra")]
pub struct RustBollingerPercentB(BollingerPercentB);

#[pymethods]
impl RustBollingerPercentB {
    #[new]
    fn new(period: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        let k = check_mult("mult", pydecimal_to_decimal(mult)?)?;
        Ok(Self(BollingerPercentB::new(check_period(period)?, k)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(x)?))
    }
}

#[pyclass(name = "RustEnvelope", module = "tantra._tantra")]
pub struct RustEnvelope(Envelope);

#[pymethods]
impl RustEnvelope {
    #[new]
    fn new(length: usize, percent: &Bound<'_, PyAny>, ma_type: &str) -> PyResult<Self> {
        let length = check_period(length)?;
        let percent = check_mult("percent", pydecimal_to_decimal(percent)?)?;
        match ma_type {
            "sma" => Ok(Self(Envelope::new_sma(length, percent))),
            "ema" => Ok(Self(Envelope::new_ema(length, percent))),
            other => Err(PyValueError::new_err(format!(
                "ma_type must be 'sma' or 'ema', got {other:?}"
            ))),
        }
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Band<'py>>> {
        match self.0.update(pydecimal_to_decimal(x)?) {
            None => Ok(None),
            Some(b) => Ok(Some((
                decimal_to_pydecimal(py, b.upper)?,
                decimal_to_pydecimal(py, b.middle)?,
                decimal_to_pydecimal(py, b.lower)?,
            ))),
        }
    }
}

#[pyclass(name = "RustStandardDeviation", module = "tantra._tantra")]
pub struct RustStandardDeviation(StandardDeviation);

#[pymethods]
impl RustStandardDeviation {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(StandardDeviation::new(check_period(length)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(x)?))
    }
}

#[pyclass(name = "RustZScore", module = "tantra._tantra")]
pub struct RustZScore(ZScore);

#[pymethods]
impl RustZScore {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(ZScore::new(check_min("length", length, 2)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(x)?))
    }
}

#[pyclass(name = "RustCovariance", module = "tantra._tantra")]
pub struct RustCovariance(Covariance);

#[pymethods]
impl RustCovariance {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(Covariance::new(check_min("length", length, 2)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        benchmark: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_pair(
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(benchmark)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustBeta", module = "tantra._tantra")]
pub struct RustBeta(Beta);

#[pymethods]
impl RustBeta {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(Beta::new(check_min("length", length, 2)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        benchmark: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_pair(
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(benchmark)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustChaikinOscillator", module = "tantra._tantra")]
pub struct RustChaikinOscillator(ChaikinOscillator);

#[pymethods]
impl RustChaikinOscillator {
    #[new]
    fn new(fast: usize, slow: usize) -> PyResult<Self> {
        Ok(Self(ChaikinOscillator::new(
            check_period(fast)?,
            check_period(slow)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlcv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustVolumeOscillator", module = "tantra._tantra")]
pub struct RustVolumeOscillator(VolumeOscillator);

#[pymethods]
impl RustVolumeOscillator {
    #[new]
    fn new(short: usize, long: usize) -> PyResult<Self> {
        Ok(Self(VolumeOscillator::new(
            check_period(short)?,
            check_period(long)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(volume)?))
    }
}

#[pyclass(name = "RustEaseOfMovement", module = "tantra._tantra")]
pub struct RustEaseOfMovement(EaseOfMovement);

#[pymethods]
impl RustEaseOfMovement {
    #[new]
    fn new(period: usize, divisor: &Bound<'_, PyAny>) -> PyResult<Self> {
        let d = pydecimal_to_decimal(divisor)?;
        if d <= Decimal::ZERO {
            return Err(PyValueError::new_err(format!(
                "divisor must be > 0, got {d}"
            )));
        }
        Ok(Self(EaseOfMovement::new(check_period(period)?, d)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(volume)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustChaikinVolatility", module = "tantra._tantra")]
pub struct RustChaikinVolatility(ChaikinVolatility);

#[pymethods]
impl RustChaikinVolatility {
    #[new]
    fn new(length: usize, roc_length: usize) -> PyResult<Self> {
        Ok(Self(ChaikinVolatility::new(
            check_period(length)?,
            check_period(roc_length)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        opt_dec(py, r)
    }
}

type Pair<'py> = (Bound<'py, PyAny>, Bound<'py, PyAny>);
type Triple<'py> = (Bound<'py, PyAny>, Bound<'py, PyAny>, Bound<'py, PyAny>);

fn dec2<'py>(py: Python<'py>, a: Decimal, b: Decimal) -> PyResult<Pair<'py>> {
    Ok((decimal_to_pydecimal(py, a)?, decimal_to_pydecimal(py, b)?))
}

#[pyclass(name = "RustStochRsi", module = "tantra._tantra")]
pub struct RustStochRsi(StochRsi);

#[pymethods]
impl RustStochRsi {
    #[new]
    fn new(
        rsi_length: usize,
        stoch_length: usize,
        k_smooth: usize,
        d_smooth: usize,
    ) -> PyResult<Self> {
        Ok(Self(StochRsi::new(
            check_period(rsi_length)?,
            check_period(stoch_length)?,
            check_period(k_smooth)?,
            check_period(d_smooth)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self.0.update(pydecimal_to_decimal(close)?) {
            None => Ok(None),
            Some(v) => dec2(py, v.k, v.d).map(Some),
        }
    }
}

#[pyclass(name = "RustConnorsRsi", module = "tantra._tantra")]
pub struct RustConnorsRsi(ConnorsRsi);

#[pymethods]
impl RustConnorsRsi {
    #[new]
    fn new(rsi_length: usize, streak_length: usize, rank_length: usize) -> PyResult<Self> {
        Ok(Self(ConnorsRsi::new(
            check_period(rsi_length)?,
            check_period(streak_length)?,
            check_period(rank_length)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(close)?))
    }
}

#[pyclass(name = "RustTsi", module = "tantra._tantra")]
pub struct RustTsi(Tsi);

#[pymethods]
impl RustTsi {
    #[new]
    fn new(long_length: usize, short_length: usize, signal_length: usize) -> PyResult<Self> {
        Ok(Self(Tsi::new(
            check_period(long_length)?,
            check_period(short_length)?,
            check_period(signal_length)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        match self.0.update(pydecimal_to_decimal(close)?) {
            None => Ok(None),
            Some(v) => dec2(py, v.tsi, v.signal).map(Some),
        }
    }
}

fn kdj_ma(kind: &str) -> PyResult<KdjMa> {
    match kind {
        "sma" => Ok(KdjMa::Sma),
        "ema" => Ok(KdjMa::Ema),
        "rma" => Ok(KdjMa::Rma),
        "wma" => Ok(KdjMa::Wma),
        other => Err(PyValueError::new_err(format!(
            "unknown moving average {other:?}; choose from ['ema', 'rma', 'sma', 'wma']"
        ))),
    }
}

#[pyclass(name = "RustKdj", module = "tantra._tantra")]
pub struct RustKdj(Kdj);

#[pymethods]
impl RustKdj {
    #[new]
    fn new(
        fastk: usize,
        slowk: usize,
        slowd: usize,
        slowk_ma: &str,
        slowd_ma: &str,
    ) -> PyResult<Self> {
        Ok(Self(Kdj::new(
            check_period(fastk)?,
            check_period(slowk)?,
            check_period(slowd)?,
            kdj_ma(slowk_ma)?,
            kdj_ma(slowd_ma)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Triple<'py>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match r {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.k)?,
                decimal_to_pydecimal(py, v.d)?,
                decimal_to_pydecimal(py, v.j)?,
            ))),
        }
    }
}

#[pyclass(name = "RustCoppockCurve", module = "tantra._tantra")]
pub struct RustCoppockCurve(CoppockCurve);

#[pymethods]
impl RustCoppockCurve {
    #[new]
    fn new(wma_length: usize, long_roc: usize, short_roc: usize) -> PyResult<Self> {
        Ok(Self(CoppockCurve::new(
            check_period(wma_length)?,
            check_period(long_roc)?,
            check_period(short_roc)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(close)?))
    }
}

#[pyclass(name = "RustRelativeVigorIndex", module = "tantra._tantra")]
pub struct RustRelativeVigorIndex(RelativeVigorIndex);

#[pymethods]
impl RustRelativeVigorIndex {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(RelativeVigorIndex::new(check_period(length)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        open: &Bound<'py, PyAny>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        let r = self.0.update_ohlc(
            pydecimal_to_decimal(open)?,
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match r {
            None => Ok(None),
            Some(v) => dec2(py, v.rvgi, v.signal).map(Some),
        }
    }
}

#[pyclass(name = "RustChandeKrollStop", module = "tantra._tantra")]
pub struct RustChandeKrollStop(ChandeKrollStop);

#[pymethods]
impl RustChandeKrollStop {
    #[new]
    fn new(p: usize, x: &Bound<'_, PyAny>, q: usize) -> PyResult<Self> {
        Ok(Self(ChandeKrollStop::new(
            check_period(p)?,
            pydecimal_to_decimal(x)?,
            check_period(q)?,
        )))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Pair<'py>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match r {
            None => Ok(None),
            Some(v) => dec2(py, v.long_stop, v.short_stop).map(Some),
        }
    }
}

#[pyclass(name = "RustAdvanceDeclineLine", module = "tantra._tantra")]
pub struct RustAdvanceDeclineLine(AdvanceDeclineLine);

#[pymethods]
impl RustAdvanceDeclineLine {
    #[new]
    fn new() -> Self {
        Self(AdvanceDeclineLine::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        advances: &Bound<'py, PyAny>,
        declines: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self.0.update_pair(
            pydecimal_to_decimal(advances)?,
            pydecimal_to_decimal(declines)?,
        );
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustMcClellanOscillator", module = "tantra._tantra")]
pub struct RustMcClellanOscillator(McClellanOscillator);

#[pymethods]
impl RustMcClellanOscillator {
    #[new]
    fn new(fast: usize, slow: usize) -> PyResult<Self> {
        if fast < 1 || slow < 1 {
            return Err(PyValueError::new_err("fast and slow must be >= 1"));
        }
        if fast >= slow {
            return Err(PyValueError::new_err(format!(
                "fast must be < slow, got {fast} >= {slow}"
            )));
        }
        Ok(Self(McClellanOscillator::new(fast, slow)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        advances: &Bound<'py, PyAny>,
        declines: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self.0.update_pair(
            pydecimal_to_decimal(advances)?,
            pydecimal_to_decimal(declines)?,
        );
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustTrin", module = "tantra._tantra")]
pub struct RustTrin(Trin);

#[pymethods]
impl RustTrin {
    #[new]
    fn new() -> Self {
        Self(Trin::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        advances: &Bound<'py, PyAny>,
        declines: &Bound<'py, PyAny>,
        adv_volume: &Bound<'py, PyAny>,
        dec_volume: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self.0.update_breadth(
            pydecimal_to_decimal(advances)?,
            pydecimal_to_decimal(declines)?,
            pydecimal_to_decimal(adv_volume)?,
            pydecimal_to_decimal(dec_volume)?,
        );
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustUpDownVolumeRatio", module = "tantra._tantra")]
pub struct RustUpDownVolumeRatio(UpDownVolumeRatio);

#[pymethods]
impl RustUpDownVolumeRatio {
    #[new]
    fn new() -> Self {
        Self(UpDownVolumeRatio::new())
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        adv_volume: &Bound<'py, PyAny>,
        dec_volume: &Bound<'py, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let v = self.0.update_pair(
            pydecimal_to_decimal(adv_volume)?,
            pydecimal_to_decimal(dec_volume)?,
        );
        decimal_to_pydecimal(py, v)
    }
}

#[pyclass(name = "RustPutCallRatio", module = "tantra._tantra")]
pub struct RustPutCallRatio(PutCallRatio);

#[pymethods]
impl RustPutCallRatio {
    #[new]
    fn new(smoothing: usize) -> PyResult<Self> {
        Ok(Self(PutCallRatio::new(check_period(smoothing)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        put_volume: &Bound<'py, PyAny>,
        call_volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_pair(
            pydecimal_to_decimal(put_volume)?,
            pydecimal_to_decimal(call_volume)?,
        );
        opt_dec(py, r)
    }
}

// ---- Batch 4 (root gap 0016) ----

type Quad<'py> = (
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
);

#[pyclass(name = "RustAlma", module = "tantra._tantra")]
pub struct RustAlma(Alma);

#[pymethods]
impl RustAlma {
    #[new]
    fn new(period: usize, offset: &Bound<'_, PyAny>, sigma: &Bound<'_, PyAny>) -> PyResult<Self> {
        let (offset, sigma) = (pydecimal_to_decimal(offset)?, pydecimal_to_decimal(sigma)?);
        if offset < Decimal::ZERO || offset > Decimal::ONE {
            return Err(PyValueError::new_err(format!(
                "offset must be in [0, 1], got {offset}"
            )));
        }
        if sigma <= Decimal::ZERO {
            return Err(PyValueError::new_err(format!(
                "sigma must be > 0, got {sigma}"
            )));
        }
        Ok(Self(Alma::new(check_period(period)?, offset, sigma)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(x)?))
    }
}

#[pyclass(name = "RustHurstExponent", module = "tantra._tantra")]
pub struct RustHurstExponent(HurstExponent);

#[pymethods]
impl RustHurstExponent {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(HurstExponent::new(check_min("length", length, 8)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(close)?))
    }
}

#[pyclass(name = "RustHistoricalVolatility", module = "tantra._tantra")]
pub struct RustHistoricalVolatility(HistoricalVolatility);

#[pymethods]
impl RustHistoricalVolatility {
    #[new]
    fn new(length: usize, periods_per_year: &Bound<'_, PyAny>) -> PyResult<Self> {
        let ppy = pydecimal_to_decimal(periods_per_year)?;
        if ppy <= Decimal::ZERO {
            return Err(PyValueError::new_err("periods_per_year must be > 0"));
        }
        Ok(Self(HistoricalVolatility::new(check_period(length)?, ppy)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        opt_dec(py, self.0.update(pydecimal_to_decimal(close)?))
    }
}

#[pyclass(name = "RustChoppinessIndex", module = "tantra._tantra")]
pub struct RustChoppinessIndex(ChoppinessIndex);

#[pymethods]
impl RustChoppinessIndex {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(ChoppinessIndex::new(check_min("length", length, 2)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustCorrelation", module = "tantra._tantra")]
pub struct RustCorrelation(Correlation);

#[pymethods]
impl RustCorrelation {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(Correlation::new(check_min("length", length, 2)?)))
    }

    fn update<'py>(
        &mut self,
        py: Python<'py>,
        close: &Bound<'py, PyAny>,
        benchmark: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Bound<'py, PyAny>>> {
        let r = self.0.update_pair(
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(benchmark)?,
        );
        opt_dec(py, r)
    }
}

#[pyclass(name = "RustWilliamsFractals", module = "tantra._tantra")]
pub struct RustWilliamsFractals(WilliamsFractals);

#[pymethods]
impl RustWilliamsFractals {
    #[new]
    fn new() -> Self {
        Self(WilliamsFractals::new())
    }

    /// Returns `(up, down)` flags for bar `t-2`.
    fn update(
        &mut self,
        high: &Bound<'_, PyAny>,
        low: &Bound<'_, PyAny>,
    ) -> PyResult<Option<(bool, bool)>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        Ok(r.map(|v| (v.up, v.down)))
    }
}

#[pyclass(name = "RustFibonacciRetracement", module = "tantra._tantra")]
pub struct RustFibonacciRetracement(FibonacciRetracement);

#[pymethods]
impl RustFibonacciRetracement {
    #[new]
    fn new(length: usize) -> PyResult<Self> {
        Ok(Self(FibonacciRetracement::new(check_period(length)?)))
    }

    /// Returns the seven levels for ratios `0, .236, .382, .5, .618, .786, 1`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Vec<Bound<'py, PyAny>>>> {
        let r = self
            .0
            .update_hl(pydecimal_to_decimal(high)?, pydecimal_to_decimal(low)?);
        match r {
            None => Ok(None),
            Some(v) => v
                .levels
                .iter()
                .map(|d| decimal_to_pydecimal(py, *d))
                .collect::<PyResult<Vec<_>>>()
                .map(Some),
        }
    }
}

#[pyclass(name = "RustLinearRegression", module = "tantra._tantra")]
pub struct RustLinearRegression(LinearRegression);

#[pymethods]
impl RustLinearRegression {
    #[new]
    fn new(
        length: usize,
        upper_deviation: &Bound<'_, PyAny>,
        lower_deviation: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let up = pydecimal_to_decimal(upper_deviation)?;
        let lo = pydecimal_to_decimal(lower_deviation)?;
        if up < Decimal::ZERO || lo < Decimal::ZERO {
            return Err(PyValueError::new_err("deviations must be >= 0"));
        }
        Ok(Self(LinearRegression::new(
            check_min("length", length, 2)?,
            up,
            lo,
        )))
    }

    /// Returns `(value, slope, upper, lower)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        x: &Bound<'py, PyAny>,
    ) -> PyResult<Option<Quad<'py>>> {
        match self.0.update(pydecimal_to_decimal(x)?) {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.value)?,
                decimal_to_pydecimal(py, v.slope)?,
                decimal_to_pydecimal(py, v.upper)?,
                decimal_to_pydecimal(py, v.lower)?,
            ))),
        }
    }
}

#[pyclass(name = "RustKlingerOscillator", module = "tantra._tantra")]
pub struct RustKlingerOscillator(KlingerOscillator);

#[pymethods]
impl RustKlingerOscillator {
    #[new]
    fn new(fast: usize, slow: usize, signal: usize) -> PyResult<Self> {
        Ok(Self(KlingerOscillator::new(
            check_period(fast)?,
            check_period(slow)?,
            check_period(signal)?,
        )))
    }

    /// Returns `(klinger, signal)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
        volume: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, Bound<'py, PyAny>)>> {
        let r = self.0.update_hlcv(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
            pydecimal_to_decimal(volume)?,
        );
        match r {
            None => Ok(None),
            Some(v) => Ok(Some((
                decimal_to_pydecimal(py, v.klinger)?,
                decimal_to_pydecimal(py, v.signal)?,
            ))),
        }
    }
}

#[pyclass(name = "RustVolatilityStop", module = "tantra._tantra")]
pub struct RustVolatilityStop(VolatilityStop);

#[pymethods]
impl RustVolatilityStop {
    #[new]
    fn new(length: usize, mult: &Bound<'_, PyAny>) -> PyResult<Self> {
        let m = pydecimal_to_decimal(mult)?;
        if m <= Decimal::ZERO {
            return Err(PyValueError::new_err("mult must be > 0"));
        }
        Ok(Self(VolatilityStop::new(check_period(length)?, m)))
    }

    /// Returns `(stop, is_uptrend)`.
    fn update<'py>(
        &mut self,
        py: Python<'py>,
        high: &Bound<'py, PyAny>,
        low: &Bound<'py, PyAny>,
        close: &Bound<'py, PyAny>,
    ) -> PyResult<Option<(Bound<'py, PyAny>, bool)>> {
        let r = self.0.update_hlc(
            pydecimal_to_decimal(high)?,
            pydecimal_to_decimal(low)?,
            pydecimal_to_decimal(close)?,
        );
        match r {
            None => Ok(None),
            Some(v) => Ok(Some((decimal_to_pydecimal(py, v.value)?, v.up))),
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
    m.add_class::<RustWilliamsR>()?;
    m.add_class::<RustAroon>()?;
    m.add_class::<RustVortex>()?;
    m.add_class::<RustDonchian>()?;
    m.add_class::<RustAdrPct>()?;
    m.add_class::<RustObv>()?;
    m.add_class::<RustCci>()?;
    m.add_class::<RustChaikinMoneyFlow>()?;
    m.add_class::<RustCmo>()?;
    m.add_class::<RustRoc>()?;
    m.add_class::<RustHullMa>()?;
    m.add_class::<RustRma>()?;
    m.add_class::<RustAdx>()?;
    m.add_class::<RustStochastic>()?;
    m.add_class::<RustParabolicSar>()?;
    m.add_class::<RustUltimateOscillator>()?;
    m.add_class::<RustWma>()?;
    m.add_class::<RustDema>()?;
    m.add_class::<RustTema>()?;
    m.add_class::<RustMomentum>()?;
    m.add_class::<RustKama>()?;
    m.add_class::<RustLsma>()?;
    m.add_class::<RustMcGinleyDynamic>()?;
    m.add_class::<RustVwma>()?;
    m.add_class::<RustAwesomeOscillator>()?;
    m.add_class::<RustForceIndex>()?;
    m.add_class::<RustPriceVolumeTrend>()?;
    m.add_class::<RustAccumulationDistribution>()?;
    m.add_class::<RustBollingerBandwidth>()?;
    m.add_class::<RustBollingerPercentB>()?;
    m.add_class::<RustEnvelope>()?;
    m.add_class::<RustStandardDeviation>()?;
    m.add_class::<RustZScore>()?;
    m.add_class::<RustCovariance>()?;
    m.add_class::<RustBeta>()?;
    m.add_class::<RustChaikinOscillator>()?;
    m.add_class::<RustVolumeOscillator>()?;
    m.add_class::<RustEaseOfMovement>()?;
    m.add_class::<RustChaikinVolatility>()?;
    m.add_class::<RustStochRsi>()?;
    m.add_class::<RustConnorsRsi>()?;
    m.add_class::<RustTsi>()?;
    m.add_class::<RustKdj>()?;
    m.add_class::<RustCoppockCurve>()?;
    m.add_class::<RustRelativeVigorIndex>()?;
    m.add_class::<RustChandeKrollStop>()?;
    m.add_class::<RustAdvanceDeclineLine>()?;
    m.add_class::<RustMcClellanOscillator>()?;
    m.add_class::<RustTrin>()?;
    m.add_class::<RustUpDownVolumeRatio>()?;
    m.add_class::<RustPutCallRatio>()?;
    m.add_class::<RustAlma>()?;
    m.add_class::<RustHurstExponent>()?;
    m.add_class::<RustHistoricalVolatility>()?;
    m.add_class::<RustChoppinessIndex>()?;
    m.add_class::<RustCorrelation>()?;
    m.add_class::<RustWilliamsFractals>()?;
    m.add_class::<RustFibonacciRetracement>()?;
    m.add_class::<RustLinearRegression>()?;
    m.add_class::<RustKlingerOscillator>()?;
    m.add_class::<RustVolatilityStop>()?;
    m.add_class::<RustMfi>()?;
    m.add_class::<RustKst>()?;
    m.add_class::<RustFisher>()?;
    m.add_class::<RustVwap>()?;
    m.add_class::<RustTrix>()?;
    m.add_class::<RustMassIndex>()?;
    m.add_class::<RustElderRay>()?;
    m.add_class::<RustCpr>()?;
    m.add_class::<RustKeltner>()?;
    m.add_class::<RustChandelier>()?;
    m.add_class::<RustIchimoku>()?;
    m.add_class::<RustPivotPoints>()?;
    Ok(())
}
