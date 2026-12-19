#!/bin/sh
# Independent shell implementation of the filter-error-lines job.
# It does not validate input encodings, so the job declares a divergence on
# invalid-utf8. Each operand is filtered separately so grep never prefixes
# matching records with a file name, and a no-match status is success for an
# empty filter.
if [ "$#" -eq 0 ]; then
  set -- -
fi
for operand in "$@"; do
  LC_ALL=C grep -E '(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)' -- "$operand"
  status=$?
  if [ "$status" -gt 1 ]; then
    exit "$status"
  fi
done
exit 0
