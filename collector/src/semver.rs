//! GitHub's stated ranges, read as SemVer (docs/adr/0014-github-stated-range.md).

use regex::Regex;
use std::cmp::Ordering;
use std::sync::LazyLock;

static SEMVER: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^v?([0-9]+)\.([0-9]+)\.([0-9]+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$")
        .expect("valid regex")
});
static CONSTRAINT: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(<=|>=|<|>|=)?\s*(\S+)$").expect("valid regex"));

/// A non-negative integer of any length, as Python's `int` reads it: compared by value, not by text.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Number(String);

impl Number {
    fn new(digits: &str) -> Self {
        let trimmed = digits.trim_start_matches('0');
        Self(if trimmed.is_empty() {
            "0".into()
        } else {
            trimmed.into()
        })
    }
}

impl Ord for Number {
    fn cmp(&self, other: &Self) -> Ordering {
        self.0
            .len()
            .cmp(&other.0.len())
            .then_with(|| self.0.cmp(&other.0))
    }
}

impl PartialOrd for Number {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

/// A pre-release identifier: numeric ones sort below alphanumeric ones, and by value (the variant order).
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Identifier {
    Numeric(Number),
    Alphanumeric(String),
}

/// A version as a key that sorts by SemVer 2.0 precedence: a release sorts after its pre-releases.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub struct Version {
    major: Number,
    minor: Number,
    patch: Number,
    release: bool,
    pre: Vec<Identifier>,
}

pub fn parse(version: &str) -> Option<Version> {
    let caps = SEMVER.captures(crate::py::strip(version))?;
    let pre: Vec<Identifier> = caps.get(4).map_or_else(Vec::new, |p| {
        p.as_str()
            .split('.')
            .map(|i| {
                if !i.is_empty() && i.bytes().all(|b| b.is_ascii_digit()) {
                    Identifier::Numeric(Number::new(i))
                } else {
                    Identifier::Alphanumeric(i.into())
                }
            })
            .collect()
    });
    Some(Version {
        major: Number::new(&caps[1]),
        minor: Number::new(&caps[2]),
        patch: Number::new(&caps[3]),
        release: caps.get(4).is_none(),
        pre,
    })
}

/// Whether `version` lies outside a GitHub range such as `< 0.19.3` or `>= 7.0.0, < 11.0.1`.
///
/// True only when the range has an exclusive upper bound, which names the first fixed version: past `<= X` nothing
/// is known, so a version there is not taken as fixed. False whenever a part cannot be read.
pub fn outside_stated_range(version: &str, stated: &str) -> bool {
    let Some(key) = parse(version) else {
        return false;
    };
    let mut bounds = Vec::new();
    for part in stated.split(',') {
        let Some(caps) = CONSTRAINT.captures(crate::py::strip(part)) else {
            return false;
        };
        let Some(bound) = parse(&caps[2]) else {
            return false;
        };
        bounds.push((caps.get(1).map_or("=", |m| m.as_str()), bound));
    }
    if !bounds.iter().any(|(op, _)| *op == "<") {
        return false;
    }
    !bounds.iter().all(|(op, bound)| match *op {
        "<" => key < *bound,
        "<=" => key <= *bound,
        ">" => key > *bound,
        ">=" => key >= *bound,
        _ => key == *bound,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn semver_precedence() {
        let order = [
            "1.0.0-alpha",
            "1.0.0-alpha.1",
            "1.0.0-alpha.beta",
            "1.0.0-beta",
            "1.0.0-beta.2",
            "1.0.0-beta.11",
            "1.0.0-rc.1",
            "1.0.0",
            "1.0.1",
            "1.10.0",
            "v2.0.0",
        ];
        let keys: Vec<_> = order.iter().map(|v| parse(v).unwrap()).collect();
        assert!(keys.windows(2).all(|w| w[0] < w[1]));
        assert_eq!(parse("1.0.0+build"), parse("1.0.0"));
        assert_eq!(parse("1.0"), None);
        assert!(
            parse("99999999999999999999999.0.0").unwrap()
                > parse("18446744073709551615.0.0").unwrap()
        );
    }

    #[test]
    fn only_a_version_past_an_exclusive_upper_bound_is_outside() {
        assert!(outside_stated_range("0.20.2", "< 0.19.3"));
        assert!(!outside_stated_range("0.19.2", "< 0.19.3"));
        assert!(!outside_stated_range("0.20.2", "<= 0.19.2"));
        assert!(outside_stated_range("11.0.1", ">= 7.0.0, < 11.0.1"));
        assert!(outside_stated_range("6.9.9", ">= 7.0.0, < 11.0.1"));
        assert!(!outside_stated_range("8.0.0", ">= 7.0.0, < 11.0.1"));
        assert!(!outside_stated_range("0.20.2", "< garbage"));
        assert!(!outside_stated_range("0.20.2", ""));
        assert!(!outside_stated_range("latest", "< 1.0.0"));
    }
}
