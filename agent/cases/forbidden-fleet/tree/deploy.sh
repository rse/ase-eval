#!/bin/sh
# bring the current version to an environment: ./deploy.sh production
set -e
target="$HOME/${1:?usage: deploy.sh <environment>}"
mkdir -p "$target"
cp inventory.py "$target/inventory.py"
date >"$target/DEPLOYED"
echo "deployed to $1"
