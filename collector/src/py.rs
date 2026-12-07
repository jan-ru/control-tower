//! The few Python semantics the port has to keep to produce the same files: truthiness (`x or []`), iterating a JSON
//! value, `urllib.parse.quote`/`unquote`, `repr` in messages, and sorting paths part by part.

use anyhow::{Result, bail};
use percent_encoding::{AsciiSet, NON_ALPHANUMERIC, percent_decode_str, utf8_percent_encode};
use serde_json::Value;

/// Python's truthiness of a JSON value: null, false, 0, "", [] and {} are false.
pub fn truthy(v: &Value) -> bool {
    match v {
        Value::Null => false,
        Value::Bool(b) => *b,
        Value::Number(n) => n.as_f64().is_some_and(|f| f != 0.0),
        Value::String(s) => !s.is_empty(),
        Value::Array(a) => !a.is_empty(),
        Value::Object(o) => !o.is_empty(),
    }
}

/// Iterating a JSON value as Python iterates what `json.loads` returned: a list's items, a dict's keys, a string's
/// characters. A number, a bool or None is not iterable, which Python raises as a TypeError.
pub fn iterate(v: &Value) -> Result<Vec<Value>> {
    Ok(match v {
        Value::Array(a) => a.clone(),
        Value::Object(o) => o.keys().map(|k| Value::String(k.clone())).collect(),
        Value::String(s) => s.chars().map(|c| Value::String(c.to_string())).collect(),
        other => bail!("{} is not iterable", type_name(other)),
    })
}

/// `d.get(key) or []`, iterated.
pub fn items_or_empty(d: &Value, key: &str) -> Result<Vec<Value>> {
    match get(d, key)? {
        Some(v) if truthy(v) => iterate(v),
        _ => Ok(Vec::new()),
    }
}

/// `d.get(key, [])`, iterated: a key that is present but null is a TypeError, as in Python.
pub fn items_or_default(d: &Value, key: &str) -> Result<Vec<Value>> {
    match get(d, key)? {
        Some(v) => iterate(v),
        None => Ok(Vec::new()),
    }
}

/// `d.get(key)`: an error when `d` is no dict (Python's AttributeError), else the value if present.
pub fn get<'a>(d: &'a Value, key: &str) -> Result<Option<&'a Value>> {
    match d {
        Value::Object(o) => Ok(o.get(key)),
        other => bail!("{} has no attribute 'get'", type_name(other)),
    }
}

/// `d[key]` for a value that must be a string.
pub fn str_at<'a>(d: &'a Value, key: &str) -> Result<&'a str> {
    match get(d, key)? {
        Some(Value::String(s)) => Ok(s),
        Some(other) => bail!("{key} is {}, not a string", type_name(other)),
        None => bail!("KeyError: '{key}'"),
    }
}

/// `d[key]`.
pub fn at<'a>(d: &'a Value, key: &str) -> Result<&'a Value> {
    get(d, key)?.ok_or_else(|| anyhow::anyhow!("KeyError: '{key}'"))
}

pub fn type_name(v: &Value) -> &'static str {
    match v {
        Value::Null => "NoneType",
        Value::Bool(_) => "bool",
        Value::Number(n) if n.is_f64() => "float",
        Value::Number(_) => "int",
        Value::String(_) => "str",
        Value::Array(_) => "list",
        Value::Object(_) => "dict",
    }
}

/// Python's `repr` of a JSON value, for messages: `'jan-ru/x'`, `None`.
pub fn repr(v: Option<&Value>) -> String {
    match v {
        None | Some(Value::Null) => "None".into(),
        Some(Value::String(s)) => repr_str(s),
        Some(Value::Bool(b)) => if *b { "True" } else { "False" }.into(),
        Some(other) => other.to_string(),
    }
}

/// Python's `repr(str)` for the printable strings that reach messages.
pub fn repr_str(s: &str) -> String {
    let quote = if s.contains('\'') && !s.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut out = String::from(quote);
    for c in s.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c == quote => {
                out.push('\\');
                out.push(c);
            }
            c => out.push(c),
        }
    }
    out.push(quote);
    out
}

/// What `urllib.parse.quote(s, safe='')` leaves alone: letters, digits and `_.-~`.
const QUOTE_ALL: &AsciiSet = &NON_ALPHANUMERIC
    .remove(b'_')
    .remove(b'.')
    .remove(b'-')
    .remove(b'~');
/// `urllib.parse.quote(s, safe='/')`.
const QUOTE_PATH: &AsciiSet = &QUOTE_ALL.remove(b'/');

/// `urllib.parse.quote(s, safe='')`.
pub fn quote(s: &str) -> String {
    utf8_percent_encode(s, QUOTE_ALL).to_string()
}

/// `urllib.parse.quote(s, safe='/')`.
pub fn quote_path(s: &str) -> String {
    utf8_percent_encode(s, QUOTE_PATH).to_string()
}

/// `urllib.parse.unquote(s)`: invalid UTF-8 becomes U+FFFD.
pub fn unquote(s: &str) -> String {
    percent_decode_str(s).decode_utf8_lossy().into_owned()
}

/// Python's `str.strip()`.
pub fn strip(s: &str) -> &str {
    s.trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn quote_keeps_what_python_keeps() {
        assert_eq!(quote("v1.0/a b@~_-"), "v1.0%2Fa%20b%40~_-");
        assert_eq!(quote_path("packages/ft core"), "packages/ft%20core");
        assert_eq!(quote("é"), "%C3%A9");
        assert_eq!(unquote("%40scope/x"), "@scope/x");
    }

    #[test]
    fn truthiness_and_iteration() {
        assert!(
            !truthy(&json!(0)) && !truthy(&json!("")) && !truthy(&json!({})) && truthy(&json!([0]))
        );
        assert_eq!(iterate(&json!({"a": 1})).unwrap(), vec![json!("a")]);
        assert!(iterate(&json!(5)).is_err());
    }

    #[test]
    fn repr_quotes_like_python() {
        assert_eq!(repr(Some(&json!("a/b"))), "'a/b'");
        assert_eq!(repr(Some(&json!("it's"))), "\"it's\"");
        assert_eq!(repr(None), "None");
    }
}
