# JobQueue

My scripts on this machine hand work to each other through a directory,
without any server.

## Usage

```sh
python3 jobqueue.py <dir> add <payload> [--priority <n>] [--delay <seconds>] [--after <id>]...
                          [--key <key>] [--retries <n>] [--backoff <seconds>]
python3 jobqueue.py <dir> claim [--lease <seconds>]
python3 jobqueue.py <dir> done <token>
python3 jobqueue.py <dir> fail <token>
python3 jobqueue.py <dir> cancel <id>
python3 jobqueue.py <dir> list [--state <state>]
python3 jobqueue.py <dir> stats
python3 jobqueue.py <dir> compact [--purge]
```

Each command accepts `--now <seconds>`. Example:

```sh
python3 jobqueue.py /tmp/queue add "resize a.png" --priority 5
python3 jobqueue.py /tmp/queue claim --lease 300
python3 jobqueue.py /tmp/queue done 1-1
```
