//! The two services the collector reads: GitHub's REST API and api.osv.dev. Both are traits, so tests and the parity
//! check can answer from memory or from recorded files, as collect.py's tests inject `api` and `osv`.

use anyhow::Result;
use serde_json::Value;
use std::fmt;

/// A failed call. `status` is the HTTP status when there was a response.
#[derive(Debug)]
pub struct ApiError {
    pub endpoint: String,
    pub status: Option<u16>,
    pub message: String,
}

impl ApiError {
    pub fn is_not_found(&self) -> bool {
        self.status == Some(404)
    }
}

impl fmt::Display for ApiError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self.status {
            Some(status) => write!(
                f,
                "GET {} failed (HTTP {status}): {}",
                self.endpoint, self.message
            ),
            None => write!(f, "GET {} failed: {}", self.endpoint, self.message),
        }
    }
}

impl std::error::Error for ApiError {}

/// GitHub's REST API. An endpoint is written as collect.py passes it to `gh api`: `repos/{repo}/releases?per_page=10`.
pub trait GitHub: Sync {
    /// The body of a GET, as JSON text.
    fn get(&self, endpoint: &str) -> Result<Vec<u8>, ApiError>;
    /// The bytes of a release asset or an artifact archive (`Accept: application/octet-stream`).
    fn download(&self, endpoint: &str) -> Result<Vec<u8>, ApiError>;

    fn json(&self, endpoint: &str) -> Result<Value> {
        let body = self.get(endpoint)?;
        Ok(serde_json::from_slice(&body)?)
    }
}

/// api.osv.dev. Only purls are ever sent (ADR-0008).
pub trait Osv: Sync {
    /// POST /v1/querybatch with `{"queries": [...]}`.
    fn query_batch(&self, body: &Value) -> Result<Value>;
    /// GET /v1/vulns/{id}.
    fn vuln(&self, id: &str) -> Result<Value>;
}
