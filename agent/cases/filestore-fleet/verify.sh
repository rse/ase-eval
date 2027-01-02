#!/usr/bin/env bash
##
##  verify.sh -- verify the hidden suite of this case without any agent, see ../../java/verify.py
##

exec "$(dirname "$0")/../../java/verify.py" "$(dirname "$0")" "$@"
