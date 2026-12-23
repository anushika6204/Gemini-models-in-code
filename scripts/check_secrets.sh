#!/usr/bin/env bash
# Fails if anything shaped like a Google API key is in the project.
cd "$(dirname "$0")/.."
PATTERN='AIza[0-9A-Za-z_-]{30,}|AQ\.[0-9A-Za-z_-]{30,}'
echo "\$ grep -rnIE '<google-key-pattern>' ."
if grep -rnIE "$PATTERN" . --exclude-dir=.git --exclude-dir=.venv; then
  echo "FAIL: possible key found"; exit 1
fi
echo "PASS: no API key found"
echo "\$ grep -rn 'GEMINI_API_KEY' src"
grep -rn --include='*.py' 'GEMINI_API_KEY' src
