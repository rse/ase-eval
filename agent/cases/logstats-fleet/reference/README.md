# Log Statistics

My web server writes `access.log`, and the newer services write the same
information as JSON lines into `service.jsonl`. I want to know what is going
on in there.

## Usage

    python3 logstats.py [<option> ...] <log> [<log> ...]

The log `-` is the standard input, and `*.gz` is decompressed. All times are
in UTC.

-   `--report summary|paths|status|hours|sizes`: kind of the report
-   `--format table|csv|json`: output format
-   `--since <time>`, `--until <time>`: only entries at or after resp. before
    `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SS`
-   `--status <list>`: only these statuses, like `404,5xx,300-303`
-   `--path <pattern>`: only these paths, like `/api/*`
-   `--method <list>`: only these methods, like `GET,HEAD`
-   `--top <n>`, `--sort requests|bytes`, `--depth <n>`: number, order, and
    grouping of the paths
-   `--percentiles <list>`: percentiles of the sizes, like `25,50,75`
-   `--strict`: fail on a malformed line
-   `--no-header`: leave out the column names
-   `--output <file>`: write the report to a file

For example, `python3 logstats.py --report status access.log` prints:

    status  requests   bytes  share
    ------  --------  ------  -----
    200            3  24,242  37.5%
    201            1     342  12.5%
    304            1       0  12.5%
    404            1     162  12.5%
    408            1       0  12.5%
    500            1      77  12.5%
