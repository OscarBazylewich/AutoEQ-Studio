# AutoEQ Studio's Rust code

The app is moving to Rust in steps. Each part here is a library with its own tests; the Python app keeps working as
it is until the new app uses them.

- `curves\`: measurement and target files read onto the app's frequency grid, levelled, smoothed and averaged, the
  target adjustments, the filter formulas and the GraphicEQ text. `curves\BEHAVIOUR.md` says what each step does.
- `tools\`: `record_curve_fixtures.py` records what the Python app does today (`curves\tests\fixtures\curves.json`,
  the results the library is checked against); `make_char_tables.py` writes `curves\src\char_tables.rs` from Python;
  `make_loudness_tables.py` writes `curves\src\loudness_tables.rs` (the loudness levelling's numbers).

Commands (from this folder; Rust from https://rustup.rs):

    cargo test                                  every test, about 3 seconds once built
    cargo run --release --example speed         times the curves library on the sample files
    cargo run --release --example whole_run     one whole run of the fixtures' jobs (rust\tools\time_whole_run.py: the app's time)

After a change to how the Python app reads curves, record the fixtures again (from the project folder):

    .venv\Scripts\python.exe rust\tools\record_curve_fixtures.py
