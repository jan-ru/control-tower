//! Timestamps as Python's `datetime` reads and writes them in collect.py.

use anyhow::{Context, Result, anyhow};
use chrono::{DateTime, FixedOffset, NaiveDate, NaiveDateTime, SecondsFormat, Timelike, Utc};

/// `datetime.fromisoformat(timestamp)` for a timestamp with an offset, as GitHub and metrics.json give them.
/// Python keeps microseconds, so finer digits are dropped.
pub fn instant(timestamp: &str) -> Result<DateTime<FixedOffset>> {
    let parsed = DateTime::parse_from_rfc3339(timestamp).with_context(|| {
        format!(
            "Invalid isoformat string: {}",
            crate::py::repr_str(timestamp)
        )
    })?;
    Ok(to_micros(parsed))
}

/// collect.py's `utc`: an OSV timestamp as an instant; one without a zone, or a bare date, is taken as UTC.
pub fn utc(timestamp: &str) -> Result<DateTime<Utc>> {
    let replaced = timestamp.replace('Z', "+00:00");
    if let Ok(t) = DateTime::parse_from_rfc3339(&replaced) {
        return Ok(to_micros(t).with_timezone(&Utc));
    }
    for format in [
        "%Y-%m-%dT%H:%M:%S%.f",
        "%Y-%m-%d %H:%M:%S%.f",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H",
    ] {
        if let Ok(t) = NaiveDateTime::parse_from_str(&replaced, format) {
            return Ok(to_micros(t.and_utc().fixed_offset()).with_timezone(&Utc));
        }
    }
    NaiveDate::parse_from_str(&replaced, "%Y-%m-%d")
        .map(|d| d.and_hms_opt(0, 0, 0).expect("midnight exists").and_utc())
        .map_err(|_| {
            anyhow!(
                "Invalid isoformat string: {}",
                crate::py::repr_str(timestamp)
            )
        })
}

fn to_micros(t: DateTime<FixedOffset>) -> DateTime<FixedOffset> {
    t.with_nanosecond(t.nanosecond() / 1000 * 1000)
        .expect("fewer nanoseconds stay valid")
}

/// `now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")`.
pub fn stamp(now: DateTime<Utc>) -> String {
    now.to_rfc3339_opts(SecondsFormat::Secs, true)
}

/// `round((end - start).total_seconds() / 3600, 1)`. Rust's `{:.1}` rounds the exact binary value half to even,
/// as Python's `round` does, so ties such as 0.25 come out the same.
pub fn hours_between(start: DateTime<FixedOffset>, end: DateTime<FixedOffset>) -> f64 {
    let micros = (end - start)
        .num_microseconds()
        .expect("release spans fit in i64 microseconds");
    round1(micros as f64 / 1e6 / 3600.0)
}

pub fn round1(x: f64) -> f64 {
    round_to(x, 1)
}

/// Python's `round(x, digits)`.
pub fn round_to(x: f64, digits: usize) -> f64 {
    format!("{x:.digits$}")
        .parse()
        .expect("a formatted float parses")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn instants_compare_across_offsets() {
        assert!(
            instant("2026-01-01T10:00:00+02:00").unwrap()
                < instant("2026-01-01T09:00:00Z").unwrap()
        );
        assert!(instant("2026-01-01T10:00:00").is_err());
    }

    #[test]
    fn osv_timestamps_without_a_zone_are_utc() {
        assert_eq!(
            utc("2024-05-01").unwrap(),
            utc("2024-05-01T00:00:00Z").unwrap()
        );
        assert_eq!(
            utc("2024-05-01T12:30:00").unwrap(),
            utc("2024-05-01T12:30:00+00:00").unwrap()
        );
        assert_eq!(
            utc("2024-05-01T12:30:00.123456789Z").unwrap(),
            utc("2024-05-01T12:30:00.123456Z").unwrap()
        );
    }

    #[test]
    fn hours_round_half_to_even_like_python() {
        let t = |s| instant(s).unwrap();
        assert_eq!(
            hours_between(t("2026-01-01T00:00:00Z"), t("2026-01-01T00:15:00Z")),
            0.2
        ); // 0.25
        assert_eq!(
            hours_between(t("2026-01-01T00:00:00Z"), t("2026-01-01T00:45:00Z")),
            0.8
        ); // 0.75
        assert_eq!(
            hours_between(t("2026-01-01T02:00:00Z"), t("2026-01-01T00:00:00Z")),
            -2.0
        );
        assert_eq!(
            stamp(t("2026-12-07T19:30:05+01:00").with_timezone(&Utc)),
            "2026-12-07T18:30:05Z"
        );
    }
}
