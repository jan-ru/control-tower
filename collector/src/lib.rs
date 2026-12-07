//! A Rust port of scripts/collect.py that writes the same files to history/. See README.md for what it replaces,
//! how parity with the Python collector is checked and what is known to differ.

pub mod advisories;
pub mod api;
pub mod collect;
pub mod cvss;
pub mod deliveries;
pub mod fixtures;
pub mod history;
pub mod http;
pub mod metrics;
pub mod par;
pub mod py;
pub mod pyjson;
pub mod releases;
pub mod report;
pub mod semver;
pub mod time;
