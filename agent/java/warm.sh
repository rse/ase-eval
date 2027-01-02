#!/usr/bin/env bash
##
##  warm.sh -- fill the Maven repository which the sandboxes of the Java cases start
##  with, by building the start project of each case once (no agents, no tokens)
##
##  Usage: agent/java/warm.sh
##
##  The repository is "m2" below ASE_TEST_JAVA_CACHE (default: /var/tmp/ase-java).
##

set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cache="${ASE_TEST_JAVA_CACHE:-/var/tmp/ase-java}"
mkdir -p "$cache/m2"
tmp="$(mktemp -d /var/tmp/ase-java-warm-XXXXXX)" || exit 2
trap 'rm -rf "$tmp"' EXIT
bad=0
for tree in "$here"/../cases/{booking,clinicfix,filestore,orders,conduit}-fleet/tree; do
    name="$(basename "$(dirname "$tree")")"
    cp -r "$tree" "$tmp/$name"

    #   without a database, the tests cannot run, but their libraries are needed
    (cd "$tmp/$name" && MAVEN_ARGS="-B -ntp -Dmaven.repo.local=$cache/m2" mvn -q package -Dmaven.test.failure.ignore=true) > "$tmp/$name.log" 2>&1 ||
        { bad=1; echo "FAILED: $name"; tail -20 "$tmp/$name.log"; }
done
echo "$cache/m2: $(du -sh "$cache/m2" | cut -f1)"
exit $bad
