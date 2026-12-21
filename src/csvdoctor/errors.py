"""Domain exceptions with messages suitable for command-line users."""


class CsvDoctorError(Exception):
    """Base class for expected, user-facing failures."""


class TableReadError(CsvDoctorError):
    """Raised when a CSV input cannot be decoded or parsed."""


class ValidationConfigError(CsvDoctorError):
    """Raised when a validation rule or schema is invalid."""


class ColumnNotFoundError(CsvDoctorError):
    """Raised when a requested column is absent or ambiguous."""
