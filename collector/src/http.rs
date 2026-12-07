//! The real clients: one HTTP agent, reused across calls and threads, instead of a `gh` process per call.

use crate::api::{ApiError, GitHub, Osv};
use crate::py::quote;
use anyhow::{Context, Result};
use serde_json::Value;
use std::time::Duration;
use ureq::Agent;
use ureq::tls::{RootCerts, TlsConfig};

/// The largest body read. ureq's default is 10 MB, and an SBOM can come close to that.
const MAX_BODY: u64 = 256 * 1024 * 1024;
const USER_AGENT: &str = concat!("control-tower-collector/", env!("CARGO_PKG_VERSION"));

pub fn agent() -> Agent {
    Agent::config_builder()
        .timeout_global(Some(Duration::from_secs(60)))
        .http_status_as_error(false)
        .user_agent(USER_AGENT)
        // The platform's trust store, so a corporate or CI proxy CA in it is trusted like curl and gh trust it.
        .tls_config(
            TlsConfig::builder()
                .root_certs(RootCerts::PlatformVerifier)
                .build(),
        )
        .build()
        .into()
}

pub struct HttpGitHub {
    agent: Agent,
    base: String,
    token: Option<String>,
}

impl HttpGitHub {
    /// Authenticates as `gh` does: GH_TOKEN, else GITHUB_TOKEN, else `gh auth token`.
    pub fn from_env(agent: Agent) -> Self {
        let token = ["GH_TOKEN", "GITHUB_TOKEN"]
            .iter()
            .find_map(|k| std::env::var(k).ok().filter(|t| !t.is_empty()))
            .or_else(gh_auth_token);
        let base =
            std::env::var("GITHUB_API_URL").unwrap_or_else(|_| "https://api.github.com".into());
        Self { agent, base, token }
    }

    fn call(&self, endpoint: &str, accept: &str) -> Result<Vec<u8>, ApiError> {
        let url = format!("{}/{}", self.base.trim_end_matches('/'), endpoint);
        let mut request = self
            .agent
            .get(&url)
            .header("Accept", accept)
            .header("X-GitHub-Api-Version", "2022-11-28");
        if let Some(token) = &self.token {
            // ureq drops this header when a download redirects to another host.
            request = request.header("Authorization", &format!("Bearer {token}"));
        }
        let error = |status, message: String| ApiError {
            endpoint: endpoint.to_string(),
            status,
            message,
        };
        let mut response = request.call().map_err(|e| error(None, e.to_string()))?;
        let status = response.status().as_u16();
        let body = response
            .body_mut()
            .with_config()
            .limit(MAX_BODY)
            .read_to_vec()
            .map_err(|e| error(Some(status), e.to_string()))?;
        if (200..300).contains(&status) {
            return Ok(body);
        }
        let message = serde_json::from_slice::<Value>(&body)
            .ok()
            .and_then(|v| v.get("message").and_then(Value::as_str).map(str::to_owned))
            .unwrap_or_else(|| String::from_utf8_lossy(&body).trim().to_string());
        Err(error(Some(status), message))
    }
}

fn gh_auth_token() -> Option<String> {
    let out = std::process::Command::new("gh")
        .args(["auth", "token"])
        .output()
        .ok()?;
    let token = String::from_utf8(out.stdout).ok()?.trim().to_string();
    (out.status.success() && !token.is_empty()).then_some(token)
}

impl GitHub for HttpGitHub {
    fn get(&self, endpoint: &str) -> Result<Vec<u8>, ApiError> {
        self.call(endpoint, "application/vnd.github+json")
    }

    fn download(&self, endpoint: &str) -> Result<Vec<u8>, ApiError> {
        self.call(endpoint, "application/octet-stream")
    }
}

pub struct HttpOsv {
    agent: Agent,
    base: String,
}

impl HttpOsv {
    pub fn new(agent: Agent) -> Self {
        Self {
            agent,
            base: "https://api.osv.dev".into(),
        }
    }

    fn read(
        &self,
        what: &str,
        response: Result<ureq::http::Response<ureq::Body>, ureq::Error>,
    ) -> Result<Value> {
        let mut response = response.with_context(|| format!("OSV {what}"))?;
        let status = response.status().as_u16();
        let body = response
            .body_mut()
            .with_config()
            .limit(MAX_BODY)
            .read_to_vec()
            .with_context(|| format!("OSV {what}"))?;
        anyhow::ensure!((200..300).contains(&status), "OSV {what}: HTTP {status}");
        Ok(serde_json::from_slice(&body)?)
    }
}

impl Osv for HttpOsv {
    fn query_batch(&self, body: &Value) -> Result<Value> {
        let response = self
            .agent
            .post(&format!("{}/v1/querybatch", self.base))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .send(&serde_json::to_vec(body)?);
        self.read("/v1/querybatch", response)
    }

    fn vuln(&self, id: &str) -> Result<Value> {
        let path = format!("/v1/vulns/{}", quote(id));
        let response = self
            .agent
            .get(&format!("{}{path}", self.base))
            .header("Accept", "application/json")
            .call();
        self.read(&path, response)
    }
}
