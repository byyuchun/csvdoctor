"""Encoding and delimiter discovery for CSV exports."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from csvdoctor.errors import TableReadError, ValidationConfigError

CANDIDATE_DELIMITERS = ",;\t|"


@dataclass(frozen=True)
class DialectInfo:
    encoding: str
    delimiter: str
    sample_bytes: int

    def as_dict(self) -> dict[str, object]:
        return {
            "encoding": self.encoding,
            "delimiter": self.delimiter,
            "delimiter_name": {
                ",": "comma",
                ";": "semicolon",
                "\t": "tab",
                "|": "pipe",
            }.get(self.delimiter, "custom"),
            "sample_bytes": self.sample_bytes,
        }


def read_sample(
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
    fallbacks: list[str] | None = None,
    sample_bytes: int = 65536,
) -> tuple[str, str, int]:
    """Read a bounded sample, trying explicitly supplied legacy encodings."""

    if sample_bytes <= 0:
        raise ValidationConfigError("--sample-bytes must be positive")
    try:
        raw = Path(path).read_bytes()[:sample_bytes]
    except OSError as exc:
        raise TableReadError(f"{path}: {exc.strerror or exc}") from exc
    candidates = [encoding, *(fallbacks or [])]
    for candidate in candidates:
        try:
            return raw.decode(candidate), candidate, len(raw)
        except UnicodeError:
            continue
    tried = ", ".join(candidates)
    raise TableReadError(f"{path}: cannot decode sample using {tried}")


def sniff_delimiter(sample: str) -> str:
    """Infer a common CSV delimiter, falling back to comma for one column."""

    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS)
    except csv.Error:
        return ","
    return dialect.delimiter


def inspect_dialect(
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
    fallbacks: list[str] | None = None,
    sample_bytes: int = 65536,
) -> DialectInfo:
    sample, used_encoding, size = read_sample(
        path, encoding=encoding, fallbacks=fallbacks, sample_bytes=sample_bytes
    )
    return DialectInfo(used_encoding, sniff_delimiter(sample), size)
