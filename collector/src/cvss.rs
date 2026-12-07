//! CVSS v3.x base scores by FIRST's formula, and the severity bands (docs/adr/0008-current-advisories.md).

use std::collections::HashMap;

/// CVSS v3.1's Roundup: the smallest number with one decimal that is not below `value`, free of float noise.
pub fn roundup(value: f64) -> f64 {
    let whole = (value * 100_000.0).round_ties_even() as i64;
    if whole % 10_000 == 0 {
        whole as f64 / 100_000.0
    } else {
        (whole.div_euclid(10_000) + 1) as f64 / 10.0
    }
}

fn weight(metric: &str, value: &str) -> Option<f64> {
    Some(match (metric, value) {
        ("AV", "N") => 0.85,
        ("AV", "A") => 0.62,
        ("AV", "L") => 0.55,
        ("AV", "P") => 0.2,
        ("AC", "L") => 0.77,
        ("AC", "H") => 0.44,
        ("UI", "N") => 0.85,
        ("UI", "R") => 0.62,
        ("C" | "I" | "A", "H") => 0.56,
        ("C" | "I" | "A", "L") => 0.22,
        ("C" | "I" | "A", "N") => 0.0,
        _ => return None,
    })
}

fn privileges(scope: &str, value: &str) -> Option<f64> {
    Some(match (scope, value) {
        ("U", "N") | ("C", "N") => 0.85,
        ("U", "L") => 0.62,
        ("U", "H") => 0.27,
        ("C", "L") => 0.68,
        ("C", "H") => 0.5,
        _ => return None,
    })
}

/// The base score of a CVSS v3.0 or v3.1 vector; None if it is not one.
pub fn score(vector: &str) -> Option<f64> {
    let mut parts = crate::py::strip(vector).split('/');
    if !matches!(parts.next(), Some("CVSS:3.0" | "CVSS:3.1")) {
        return None;
    }
    let mut metrics = HashMap::new();
    for part in parts {
        // A part that is no metric, or a metric given twice, makes the vector invalid.
        let (key, value) = part.split_once(':')?;
        if metrics.insert(key, value).is_some() {
            return None;
        }
    }
    let w = |m: &str| weight(m, metrics.get(m)?);
    let scope = *metrics.get("S")?;
    let (av, ac, ui, c, i, a) = (w("AV")?, w("AC")?, w("UI")?, w("C")?, w("I")?, w("A")?);
    let pr = privileges(scope, metrics.get("PR")?)?;
    let iss = 1.0 - (1.0 - c) * (1.0 - i) * (1.0 - a);
    let changed = scope == "C";
    let impact = if changed {
        7.52 * (iss - 0.029) - 3.25 * (iss - 0.02).powf(15.0)
    } else {
        6.42 * iss
    };
    let exploitability = 8.22 * av * ac * pr * ui;
    if impact <= 0.0 {
        return Some(0.0);
    }
    let total = if changed {
        1.08 * (impact + exploitability)
    } else {
        impact + exploitability
    };
    Some(roundup(total.min(10.0)))
}

/// critical ≥ 9.0, high ≥ 7.0, medium ≥ 4.0, low > 0; a score of 0.0 is `none`, listed but not counted.
pub fn band(score: f64) -> &'static str {
    match score {
        s if s >= 9.0 => "critical",
        s if s >= 7.0 => "high",
        s if s >= 4.0 => "medium",
        s if s > 0.0 => "low",
        _ => "none",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn base_scores_match_the_specification() {
        for (vector, want) in [
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 9.8),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1),
            ("CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N", 5.5),
            ("CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:H", 5.9),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N", 0.0),
            ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H/E:P", 9.8),
        ] {
            assert_eq!(score(vector), Some(want), "{vector}");
        }
    }

    #[test]
    fn what_is_not_a_v3_vector_has_no_score() {
        for vector in [
            "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N",
            "AV:N/AC:L/Au:N/C:P/I:P/A:P",
            "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H",
            "CVSS:3.1/AV:N/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            "CVSS:3.1/AV:X/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
            "CVSS:3.1/AV:N/junk/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        ] {
            assert_eq!(score(vector), None, "{vector}");
        }
    }

    #[test]
    fn bands() {
        assert_eq!(
            [9.0, 8.9, 7.0, 4.0, 3.9, 0.1, 0.0].map(band),
            ["critical", "high", "high", "medium", "low", "low", "none"]
        );
    }
}
