#!/bin/sh
# Independent POSIX shell pipeline implementation of the aggregate-csv-by-header
# job. Bytes pass through awk without decoding. The runner supplies the selected
# awk executable as JOB_CORPUS_AWK, so the pipeline does not depend on PATH's
# awk.
#
# POSIX sh has no pipefail, and a pipeline reports only its last status. Capture
# each stage separately so an upstream failure cannot be hidden by partial
# output that later stages turn into an apparently valid aggregate.
rows=$(
  LC_ALL=C "${JOB_CORPUS_AWK:-awk}" -F, \
    '{ sub(/\r+$/, ""); if (FNR > 1) print }' "$@"
) || exit $?
[ -n "$rows" ] || exit 0
teams=$(
  printf '%s\n' "$rows" | cut -s -d, -f2
) || exit $?
[ -n "$teams" ] || exit 0
sorted=$(
  printf '%s\n' "$teams" | LC_ALL=C sort
) || exit $?
counted=$(
  printf '%s\n' "$sorted" | LC_ALL=C uniq -c
) || exit $?
printf '%s\n' "$counted" | LC_ALL=C "${JOB_CORPUS_AWK:-awk}" '{ print $2, $1 }'
