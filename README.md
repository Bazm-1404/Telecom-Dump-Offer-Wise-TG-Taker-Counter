# Telecom Dump Offer-Wise TG & Taker Counter

A lightweight desktop app for filtering large telecom CSV dumps and summarizing
unique MSISDN takers by campaign, offer, and a selected field value.

**Developer:** Mohammad Zahir Akbari

**Month:** Nov, Dec - 2026

## What it does

- Opens CSV files with a UTF-8 or UTF-8-BOM header.
- Finds the required columns by name, regardless of header capitalization or
  extra spaces: `MSISDN`, `Campaign Name`, and `Offer Name`.
- Lets you filter on any column in the CSV.
- Loads distinct values for a filter field, or accepts values entered manually.
  The two sources can also be combined.
- Matches filter values without case sensitivity and ignores surrounding
  whitespace.
- Counts each non-empty MSISDN once per campaign, offer, and original filter
  value. Duplicate rows do not inflate the count.
- Writes a CSV summary with the selected field and `TG/Taker Count`.
- Uses a temporary SQLite database to process large dumps in batches.

## Requirements

- Python 3.9 or later
- Tkinter (included with most Python distributions; on some Linux distributions
  it may need to be installed separately)

No third-party Python packages are required.

## Run

From the project directory, launch the desktop app with either command:

```powershell
python telecom_dump_offer_wise_tg_taker_counter.py
```

```sh
python -m telecom_dump_counter
```

On macOS/Linux, you can also run the script with `python3`:

```sh
python3 telecom_dump_offer_wise_tg_taker_counter.py
```

1. Browse to an input CSV.
2. Select a filter field.
3. Load distinct values and select one or more, enter values manually, or use
   both.
4. Choose an output path and start counting.

The suggested output filename ends in `_taker_counts.csv`. The output is a CSV
with these columns: `Campaign Name`, `Offer Name`, the chosen filter field, and
`TG/Taker Count`.

## CSV notes

- Required headers are matched by name, with case and repeated whitespace
  normalized. Other columns are optional and can be used as filter fields.
- Rows with a different number of values than the header are rejected with a
  row-numbered error.
- Blank MSISDNs are excluded from the count.
- The output preserves each matched filter value as it appears in the source
  data. Thus, source values such as `North` and `north` are grouped separately
  in the output even though either will match a filter entry for `north`.
- Distinct-value lookup is capped at 50,000 values to keep the selection UI
  usable. Manual filter values remain available for high-cardinality fields.

## Project structure

```text
.
├── .github/
│   └── workflows/
│       └── python-tests.yml       # Automated test workflow
├── .gitignore
├── LICENSE                       # MIT License
├── README.md
├── telecom_dump_counter/
│   ├── __init__.py
│   ├── __main__.py                # Enables `python -m telecom_dump_counter`
│   ├── app.py                     # Tkinter interface
│   └── processor.py               # CSV and SQLite processing
├── tests/
│   └── test_processor.py
└── telecom_dump_offer_wise_tg_taker_counter.py  # Script entry point
```

## Run tests

```powershell
python -m unittest discover -s tests -v
```

The repository also includes a GitHub Actions workflow for running the Python
tests.

## Releases and roadmap

- **Latest release:** [v1.0.0 — Telecom Dump Counter](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/releases/tag/v1.0.0)
- **Duplicate:** [Improve CSV Processing Speed (#1)](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/issues/1) — closed as a duplicate; the work is not marked complete.
- **Planned:** [Add Processing Cancellation (#2)](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/issues/2)
- **Planned:** [Improve CSV Processing Performance (#3)](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/issues/3)

See the [releases](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/releases)
and [issues](https://github.com/Bazm-1404/Telecom-Dump-Offer-Wise-TG-Taker-Counter/issues)
for current updates and work in progress.

## Handling telecom data

CSV dumps may contain sensitive personal data. Keep input dumps and generated
reports out of public repositories; review repository contents before pushing.

## License

This project is distributed under the [MIT License](LICENSE).
