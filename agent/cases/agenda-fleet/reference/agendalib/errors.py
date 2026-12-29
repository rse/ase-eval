"""The exceptions of the calendar agenda tool."""


class UsageError(Exception):
    """An error in the command line (exit code 2)."""


class DataError(Exception):
    """An error in the calendar file (exit code 3)."""
