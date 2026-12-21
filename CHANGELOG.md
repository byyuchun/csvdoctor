# Changelog

All notable changes to csvdoctor are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project aims to follow semantic versioning.

## [Unreleased]

## [0.1.0] - 2026-12-21

### Added

- Strict CSV parsing with actionable errors, encoding/delimiter options, automatic delimiter detection, and dialect inspection.
- Structural inspection and column profiles with type inference, missingness, cardinality, extrema, and numeric summaries.
- Nine validation rules with row-numbered reports, JSON output, GitHub annotations, JUnit XML, and JSON/TOML rule files.
- Minimum-row validation to prevent header-only exports from passing silently.
- Versioned JSON schema inference, required fields, and schema drift checks.
- Keyed or row-multiset snapshot diffs.
- Column selection, deletion, and renaming; declarative filtering, sorting, and limits.
- Trimming, missing-value aliases, and stable full-row or keyed deduplication.
- Inner, left, right, and outer keyed joins with collision-safe prefixes.
- Value frequencies and grouped count, unique, sum, and mean aggregates.
- CSV, JSON array, and JSON Lines conversion with optional scalar coercion.
- Python 3.10–3.14 CI, Ruff checks, package metadata, usage documentation, and workflow examples.

### Compatibility

- The command-line interface and `schema_version: 1` schema format are the primary stable interfaces.
- Table-processing commands load input into memory; streaming validation is planned for very large files.
