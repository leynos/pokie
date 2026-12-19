#!/bin/sh
# Independent shell implementation of the filter-error-lines job.
# It does not validate input encodings, so the job declares a divergence on
# invalid-utf8. Each operand is filtered separately so grep never prefixes
# matching records with a file name, and a no-match status is success for an
# empty filter. Matching records lose their trailing carriage returns so CRLF
# input follows the reference's normalization.
if [ "$#" -eq 0 ]; then
  set -- -
fi
cr=$(printf '\r')
for operand in "$@"; do
  filtered=$(
    LC_ALL=C grep -E '(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)' -- "$operand"
  )
  status=$?
  if [ "$status" -gt 1 ]; then
    exit "$status"
  fi
  if [ "$status" -eq 0 ]; then
    printf '%s\n' "$filtered" | {
      while IFS= read -r record; do
        while :; do
          case "$record" in
            *"$cr") record=${record%"$cr"} ;;
            *) break ;;
          esac
        done
        printf '%s\n' "$record"
      done
    }
  fi
done
exit 0
