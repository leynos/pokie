#!/bin/sh
# Independent shell implementation of the filter-error-lines job.
# It does not validate input encodings, so the job declares a divergence on
# invalid-utf8. Each operand is filtered separately so grep never prefixes
# matching records with a file name, and a no-match status is success for an
# empty filter. A temporary file carries grep's output because POSIX shell
# variables cannot hold NUL bytes; grep keeps its exit status while sed
# removes trailing carriage returns from each matched record.
if [ "$#" -eq 0 ]; then
  set -- -
fi
cr=$(printf '\r')
tmp=$(mktemp "${TMPDIR:-/tmp}/filter-error-lines.XXXXXX") || exit 1
trap 'rm -f "$tmp"' 0 1 2 15
for operand in "$@"; do
  LC_ALL=C grep -a -E '(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)' -- "$operand" > "$tmp"
  status=$?
  if [ "$status" -gt 1 ]; then
    exit "$status"
  fi
  if [ "$status" -eq 0 ]; then
    sed "s/${cr}*\$//" "$tmp"
  fi
done
exit 0
