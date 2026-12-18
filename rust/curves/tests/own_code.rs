//! The library is the app's own code: no file of the code it replaces is copied into it, built into it or read by
//! it, and none of that code's names appear in it. This test reads every file of the library and fails on any of
//! the words below; it also checks itself on a planted line, so it cannot pass by reading nothing.

use std::path::{Path, PathBuf};

/// The other code's place, its names, and every way to pull an outside file into a build.
const FORBIDDEN: &[&str] = &[
    "squig", "vendor", "graphtool", "equalizer.js", "cringraph", "listener800", "include_str!", "include_bytes!",
    "include!(", "#[path", "#![path", "boa_engine", "rquickjs", "quickjs", "deno_core", "mini_racer", "\"v8\"", "v8 =",
    "tsvparse", "f_values", "fr_to_ind", "avgcurves", "smooth_prep", "smooth_eval", "smooth_param", "init_normalize",
    "find_offset", "normof", "norm_par", "setsiteconfig", "adjusttarget", "loadcurves", "previewcurve", "countpoints",
    "graphiceqtext", "as_graphic_eq", "calc_gains", "calc_preamp", "filters_to_coeffs", "lowshelf", "highshelf",
    "peaking", "graphiceqrawfrequences", "graphiceqfrequences", "defaultsamplerate", "runautoeq",
];

/// The words of FORBIDDEN in a file's text (case left out), with their line numbers.
fn findings(text: &str) -> Vec<(usize, &'static str)> {
    let mut out = Vec::new();
    for (n, line) in text.lines().enumerate() {
        let lower = line.to_lowercase();
        for &w in FORBIDDEN {
            if lower.contains(w) {
                out.push((n + 1, w));
            }
        }
    }
    out
}

fn files_under(dir: &Path, out: &mut Vec<PathBuf>) {
    for entry in std::fs::read_dir(dir).expect("a folder of the library") {
        let path = entry.unwrap().path();
        if path.is_dir() {
            files_under(&path, out);
        } else {
            out.push(path);
        }
    }
}

#[test]
fn the_library_names_nothing_of_the_code_it_replaces() {
    let here = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let this_file = here.join("tests").join("own_code.rs");
    let mut files = Vec::new();
    for d in ["src", "tests", "examples"] {
        if here.join(d).exists() {
            files_under(&here.join(d), &mut files);
        }
    }
    for f in [here.join("Cargo.toml"), here.join("BEHAVIOUR.md"), here.join("..").join("Cargo.toml"), here.join("..").join("Cargo.lock")] {
        if f.exists() {
            files.push(f);
        }
    }
    assert!(files.iter().any(|f| f.ends_with("lib.rs")) && files.iter().any(|f| f.ends_with("curves.json")), "{files:?}");
    let mut problems = Vec::new();
    for f in &files {
        if *f == this_file {
            continue; // (this file lists the words)
        }
        // (read as bytes: a file that isn't UTF-8 is still searched, not taken as empty)
        let text = String::from_utf8_lossy(&std::fs::read(f).expect("a file of the library")).into_owned();
        for (line, word) in findings(&text) {
            problems.push(format!("{}:{line}: {word}", f.display()));
        }
    }
    assert!(problems.is_empty(), "the library names the code it replaces:\n{}", problems.join("\n"));
    // (no build script, so nothing is fetched or generated from elsewhere while building)
    assert!(!here.join("build.rs").exists());
}

/// Every library the build uses, from Cargo.lock: serde and serde_json and what they need, nothing else (no
/// JavaScript engine that could run the old code under another name).
const ALLOWED_PACKAGES: &[&str] = &["curves", "itoa", "memchr", "proc-macro2", "quote", "serde", "serde_core", "serde_derive",
    "serde_json", "syn", "unicode-ident", "zmij", "ryu"];

#[test]
fn the_build_uses_only_serde_and_what_it_needs() {
    let lock = std::fs::read_to_string(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("Cargo.lock")).expect("Cargo.lock");
    let names: Vec<&str> = lock.lines().filter_map(|l| l.strip_prefix("name = \"")).map(|l| l.trim_end_matches('"')).collect();
    assert!(names.contains(&"curves") && names.contains(&"serde"), "{names:?}");
    let other: Vec<&&str> = names.iter().filter(|n| !ALLOWED_PACKAGES.contains(n)).collect();
    assert!(other.is_empty(), "libraries the build uses that weren't checked: {other:?}");
}

#[test]
fn the_check_finds_a_planted_name() {
    assert_eq!(findings("ok\nlet x = include_str!(\"../../app/eq/vendor/squiglink/equalizer.js\");"),
               vec![(2, "squig"), (2, "vendor"), (2, "equalizer.js"), (2, "include_str!")]);
    assert_eq!(findings("fn smooth_prep() {}\nTsvParse"), vec![(1, "smooth_prep"), (2, "tsvparse")]);
    assert!(findings("fn read_rows() {} // a low shelf").is_empty());
    assert_eq!(findings("#[path = \"../x.rs\"] mod x;\ninclude!(\"y.rs\");"), vec![(1, "#[path"), (2, "include!(")]);
    assert_eq!(findings("boa_engine = \"0.20\""), vec![(1, "boa_engine")]);
}

/// The one exception the user allowed (2026-12-18): the loudness levelling's tables, numbers copied from the old
/// engine (src/loudness_tables.rs, written by rust/tools/make_loudness_tables.py). The file may hold numbers and
/// the four table names only: no code.
#[test]
fn the_copied_loudness_tables_are_numbers_only() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("src").join("loudness_tables.rs");
    let text = std::fs::read_to_string(path).expect("loudness_tables.rs");
    let mut tables = Vec::new();
    for (n, line) in text.lines().enumerate() {
        let l = line.trim();
        if l.is_empty() || l.starts_with("//") || matches!(l, "[" | "]," | "];") {
            continue;
        }
        if let Some(rest) = l.strip_prefix("pub const ") {
            // exactly "NAME: [f64; N] = [" or "NAME: [[f64; N]; 4] = [", nothing else on the line
            let (name, ty) = rest.split_once(": ").unwrap_or(("", ""));
            let digits = |s: &str| !s.is_empty() && s.chars().all(|c| c.is_ascii_digit());
            let ok_type = ty.strip_prefix("[f64; ").and_then(|t| t.strip_suffix("] = [")).is_some_and(digits)
                || ty.strip_prefix("[[f64; ").and_then(|t| t.strip_suffix("]; 4] = [")).is_some_and(digits);
            assert!(ok_type && name.chars().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit() || c == '_'), "line {}: {l}", n + 1);
            tables.push(name.to_owned());
            continue;
        }
        assert!(l.chars().all(|c| c.is_ascii_digit() || " ,.-e".contains(c)), "line {} isn't numbers: {l}", n + 1);
    }
    assert_eq!(tables, ["ISO_2023", "FREE_FIELD_2023", "ISO_2003", "FREE_FIELD_2003"]);
}
