"""The three output formats of a report."""

import csv
import io
import json

from .reports import Report

PATH_WIDTH = 40
LEFT       = { "field", "path", "status", "hour", "bar", "percentile" }
GROUPED    = { "requests", "bytes", "value" }
PERCENT    = { "share", "error_rate" }


#   shorten a long path, for the display only
def shorten(path: str) -> str:
    return path if len(path) <= PATH_WIDTH else path[:PATH_WIDTH - 3] + "..."


#   format one cell of a table
def table_cell(row: list, column: str, value: object) -> str:
    if value is None:
        return "-"
    if column == "path":
        return shorten(str(value))
    text = f"{value:,}" if column in GROUPED and not isinstance(value, str) else str(value)
    if column in PERCENT or (column == "value" and row[0] in PERCENT):
        text += "%"
    return text


#   render the text table with aligned columns
def render_table(report: Report, header: bool = True) -> str:
    cells  = [ [ table_cell(row, column, value) for column, value in zip(report.columns, row) ] for row in report.rows ]
    widths = [ max(map(len, column)) for column in zip(report.columns, *cells) ]
    lines  = [ report.columns, [ "-" * width for width in widths ] ] if header else []
    out    = ""
    for line in [ *lines, *cells ]:
        out += "  ".join(
            cell.ljust(width) if column in LEFT else cell.rjust(width)
            for column, cell, width in zip(report.columns, line, widths)
        ).rstrip(" ") + "\n"
    return out


#   leave out the column which exists in the table only
def without_bar(report: Report) -> Report:
    if "bar" not in report.columns:
        return report
    index = report.columns.index("bar")
    drop  = lambda row: row[:index] + row[index + 1:]
    return Report(drop(report.columns), [ drop(row) for row in report.rows ], report.single)


#   render comma-separated values
def render_csv(report: Report, header: bool = True) -> str:
    report = without_bar(report)
    out    = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    if header:
        writer.writerow(report.columns)
    writer.writerows(report.rows)
    return out.getvalue()


#   render JSON, as an object for a single report, else as an array of objects
def render_json(report: Report, header: bool = True) -> str:
    report = without_bar(report)
    data   = dict(report.rows) if report.single else [ dict(zip(report.columns, row)) for row in report.rows ]
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


FORMATS = { "table": render_table, "csv": render_csv, "json": render_json }


#   render a report in one of the formats
def render(report: Report, format: str = "table", header: bool = True) -> str:
    return FORMATS[format](report, header)
