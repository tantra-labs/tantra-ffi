//! In-process runtime pyclass: `InprocRuntime` (`tantra.client.Client.inproc`).
//!
//! This module is the FFI composition root: it owns a Tokio runtime plus the
//! HTTP-free [`InprocDispatcher`] and dispatches `/api/v2` requests without a
//! socket, `axum`, `tower`, or `http`. Owning a runtime and calling `block_on`
//! from a Python thread is the boundary itself, not library/dispatch code
//! (`.agents/rules/scalability-and-concurrency.md` section 2.3 bans it only
//! inside the latter). The GIL is released around every blocking call
//! (`py.detach`).

use std::sync::Arc;

use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyModule;
use tantra_runtime_engine::inproc::{InprocConfig, InprocDispatcher};

fn rt_err(e: impl std::fmt::Display) -> PyErr {
    PyRuntimeError::new_err(e.to_string())
}

struct InprocInner {
    /// `None` once closed; dropped with `shutdown_background` so a drop under the GIL never
    /// blocks on worker threads that may themselves need the GIL.
    rt: Option<Arc<tokio::runtime::Runtime>>,
    dispatcher: Option<Arc<InprocDispatcher>>,
}

/// The runtime's `/api/v2` dispatcher, served in-process without HTTP.
#[pyclass(module = "tantra._tantra", name = "InprocRuntime", frozen)]
pub struct InprocRuntime {
    inner: parking_lot::Mutex<InprocInner>,
}

#[pymethods]
impl InprocRuntime {
    #[new]
    #[pyo3(signature = (data_dir, *, journals_dir=None, profiles_dir=None, portfolios_dir=None, tokens_file=None))]
    fn new(
        py: Python<'_>,
        data_dir: String,
        journals_dir: Option<String>,
        profiles_dir: Option<String>,
        portfolios_dir: Option<String>,
        tokens_file: Option<String>,
    ) -> PyResult<Self> {
        let mut cfg = InprocConfig::new(data_dir);
        cfg.journals_dir = journals_dir.map(Into::into);
        cfg.profiles_dir = profiles_dir.map(Into::into);
        cfg.portfolios_dir = portfolios_dir.map(Into::into);
        cfg.tokens_file = tokens_file.map(Into::into);

        let rt = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .map_err(rt_err)?;
        let dispatcher = py
            .detach(|| InprocDispatcher::new(&cfg))
            .map_err(|e| PyRuntimeError::new_err(format!("{e:#}")))?;

        Ok(Self {
            inner: parking_lot::Mutex::new(InprocInner {
                rt: Some(Arc::new(rt)),
                dispatcher: Some(Arc::new(dispatcher)),
            }),
        })
    }

    /// Dispatch one request; returns `(status, body_bytes)`.
    fn request(
        &self,
        py: Python<'_>,
        method: &str,
        path: &str,
        headers: Vec<(String, String)>,
        body: Option<Vec<u8>>,
    ) -> PyResult<(u16, Vec<u8>)> {
        if !path.starts_with("/api/v2/") {
            return Err(PyValueError::new_err("path must start with /api/v2/"));
        }
        let (rt, dispatcher) = {
            let guard = self.inner.lock();
            let (Some(rt), Some(dispatcher)) = (guard.rt.as_ref(), guard.dispatcher.as_ref())
            else {
                return Err(PyRuntimeError::new_err("in-process runtime is closed"));
            };
            (Arc::clone(rt), Arc::clone(dispatcher))
        };
        let method = method.to_owned();
        let path = path.to_owned();
        let body = body.unwrap_or_default();
        Ok(py.detach(|| {
            rt.block_on(async move { dispatcher.dispatch(&method, &path, &headers, &body).await })
        }))
    }

    /// Drain run workers; idempotent.
    fn close(&self, py: Python<'_>) {
        let (dispatcher, rt) = {
            let mut guard = self.inner.lock();
            (guard.dispatcher.take(), guard.rt.take())
        };
        py.detach(move || {
            if let Some(dispatcher) = dispatcher {
                let _ = dispatcher.shutdown();
            }
            if let Some(rt) = rt {
                if let Ok(rt) = Arc::try_unwrap(rt) {
                    rt.shutdown_background();
                }
            }
        });
    }
}

impl Drop for InprocRuntime {
    fn drop(&mut self) {
        // Never block in drop (it may run with the GIL held): run workers are left to the
        // process, and the runtime is shut down without waiting. `close()` drains cleanly.
        if let Some(rt) = self.inner.get_mut().rt.take() {
            if let Ok(rt) = Arc::try_unwrap(rt) {
                rt.shutdown_background();
            }
        }
    }
}

pub fn init(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<InprocRuntime>()?;
    Ok(())
}
