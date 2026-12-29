"""The exceptions of logstats, each carrying the exit code of the program."""


class LogStatsError(Exception):
    """the common base of all expected errors"""
    exit_code = 1


class UsageError(LogStatsError):
    """wrong options, or files which cannot be read or written"""
    exit_code = 2


class DataError(LogStatsError):
    """a malformed line in the strict mode"""
    exit_code = 3
