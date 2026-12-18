#!/bin/sh
# Independent shell implementation of the filter-error-lines job.
# It does not validate input encodings, so the job declares a divergence on
# invalid-utf8. A no-match status is success for an empty filter.
LC_ALL=C grep -E '(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)' "$@"
status=$?
if [ "$status" -eq 1 ]; then
  exit 0
fi
exit "$status"
