"""The lines of the log: "<crc32> <json>", numbered by the key "seq".

The first line tells the number of the initial lines, which were written before the log got
its name. So they are never the rest of an interrupted write."""

from __future__ import annotations

import json
import zlib
from dataclasses import dataclass, field

from .errors import DamageError


@dataclass
class Journal:
    """The checked content of a log."""

    records: list[dict] = field(default_factory=list)
    length:  int        = 0       # number of bytes of the intact lines
    torn:    bool       = False   # whether an incomplete last line follows them


def encode(records: list[dict], seq: int = 1) -> bytes:
    """Encode records as lines, where the first one gets the number "seq"."""
    result = []
    for number, record in enumerate(records, seq):
        data = json.dumps({ "seq": number, **record }).encode("utf-8")
        result.append(b"%08x %s\n" % (zlib.crc32(data), data))
    return b"".join(result)


def parse(line: bytes) -> dict | None:
    """Parse a line (without its line break), or return None if it is not intact."""
    data = line[9:]
    if line[:9] != b"%08x " % zlib.crc32(data):
        return None
    try:
        record = json.loads(data.decode("utf-8"))
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def decode(data: bytes) -> Journal:
    """Check and parse a whole log."""
    lines   = data.split(b"\n")
    rest    = lines.pop()
    count   = len(lines) + (1 if rest != b"" else 0)
    result  = Journal()
    initial = 1
    for number in range(1, count + 1):
        record = parse(lines[number - 1]) if number <= len(lines) else None
        if record is None:
            if number < count or number <= initial:
                raise DamageError(number)
            result.torn = True
            break
        if record.get("seq") != number:
            raise DamageError(number)
        if number == 1:
            initial = record["lines"]
        result.records.append(record)
        result.length += len(lines[number - 1]) + 1
    if len(result.records) < initial:
        raise DamageError(len(result.records) + 1)
    return result
