//! In-process runtime pyclass: `InprocRuntime` (`tantra.client.Client.inproc`).
//!
//! This module is the FFI composition root: it owns a Tokio runtime plus the
//! runtime's axum router and dispatches `/api/v2` requests without a socket.
//! Owning a runtime and calling `block_on` from a Python thread is the
//! boundary itself, not library/dispatch code (`.agents/rules/
//! scalability-and-concurrency.md` section 2.3 bans it only inside the latter).
//! The GIL is released around every blocking call (`py.detach`).

use std::sync::Arc;

use axum::Router;
use axum::body::Body;
use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyModule;
use tantra_runtime_server::{AppState, ServeConfig, prepare_server};
use tower::util::ServiceExt;

/// Upper bound on a buffered response body.
const MAX_BODY: usize = 64 * 1024 * 1024;

fn rt_err(e: impl std::fmt::Display) -> PyErr {
    PyRuntimeError::new_err(e.to_string())
}

struct InprocInner {
    /// `None` once closed; dropped with `shutdown_background` so a drop under the GIL never
    /// blocks on worker threads that may themselves need the GIL.
    rt: Option<Arc<tokio::runtime::Runtime>>,
    router: Router,
    state: Option<AppState>,
}

/// The runtime's `/api/v2` router, served in-process.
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
        let mut cfg = ServeConfig::new(data_dir);
        if let Some(d) = journals_dir {
            cfg.runs.journals_dir = d.into();
        }
        if let Some(d) = profiles_dir {
            cfg.runs.profiles_dir = d.into();
        }
        if let Some(d) = portfolios_dir {
            cfg.runs.portfolios_dir = d.into();
        }
        if let Some(t) = tokens_file {
            cfg.auth.tokens_file = Some(t.into());
        }
        let rt = tokio::runtime::Builder::new_multi_thread()
            .worker_threads(2)
            .enable_all()
            .build()
            .map_err(rt_err)?;
        let prepared = py
            .detach(|| rt.block_on(prepare_server(&cfg)))
            .map_err(|e| PyRuntimeError::new_err(format!("{e:#}")))?;
        let (router, state) = prepared.into_router();
        Ok(Self {
            inner: parking_lot::Mutex::new(InprocInner {
                rt: Some(Arc::new(rt)),
                router,
                state: Some(state),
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
        let (rt, router) = {
            let guard = self.inner.lock();
            let (Some(rt), Some(_)) = (guard.rt.as_ref(), guard.state.as_ref()) else {
                return Err(PyRuntimeError::new_err("in-process runtime is closed"));
            };
            (Arc::clone(rt), guard.router.clone())
        };
        let mut builder = http::Request::builder().method(method).uri(path);
        for (k, v) in headers {
            builder = builder.header(k, v);
        }
        let req = builder
            .body(Body::from(body.unwrap_or_default()))
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        py.detach(|| {
            rt.block_on(async move {
                let resp = router.oneshot(req).await.map_err(rt_err)?;
                let status = resp.status().as_u16();
                let bytes = axum::body::to_bytes(resp.into_body(), MAX_BODY)
                    .await
                    .map_err(rt_err)?;
                Ok((status, bytes.to_vec()))
            })
        })
    }

    /// Drain run workers; idempotent.
    fn close(&self, py: Python<'_>) {
        let (state, rt) = {
            let mut guard = self.inner.lock();
            (guard.state.take(), guard.rt.take())
        };
        py.detach(move || {
            if let Some(state) = state {
                let _ = state.shutdown_runs();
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
