#!/bin/sh
# Independent shell pipeline implementation of the aggregate-status-counts job.
# It passes input bytes to awk without decoding, so the job declares a
# divergence on invalid-utf8. The runner supplies the selected awk executable
# as JOB_CORPUS_AWK, so the pipeline does not depend on PATH's awk.
#
# POSIX sh has no pipefail, and a pipeline reports only its last status. Capture
# each stage separately so an upstream failure cannot be hidden by partial
# output that later stages turn into an apparently valid aggregate.
statuses=$(
  LC_ALL=C "${JOB_CORPUS_AWK:-awk}" \
    '{ sub(/\r+$/, ""); if (NF >= 9) print $9 }' "$@"
) || exit $?
[ -n "$statuses" ] || exit 0
sorted=$(
  printf '%s\n' "$statuses" | LC_ALL=C sort
) || exit $?
counted=$(
  printf '%s\n' "$sorted" | LC_ALL=C uniq -c
) || exit $?
printf '%s\n' "$counted" | LC_ALL=C "${JOB_CORPUS_AWK:-awk}" '{ print $2, $1 }'
