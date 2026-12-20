#!/bin/sh
# Independent POSIX shell pipeline implementation of the aggregate-csv-by-header
# job. Bytes pass through awk without decoding. The runner supplies the selected
# awk executable as JOB_CORPUS_AWK, so the pipeline does not depend on PATH's
# awk.
#
# POSIX sh has no pipefail, and a pipeline reports only its last status. Capture
# each stage separately so an upstream failure cannot be hidden by partial
# output that later stages turn into an apparently valid aggregate.
#
# Each team is wrapped in x and y sentinels before it enters a shell variable.
# The sentinels keep empty team names distinct from absent output, preserve
# leading and trailing whitespace, and prevent command substitution from
# discarding the final line as trailing newline; the last awk removes them
# without field splitting the team.
teams=$(
  LC_ALL=C "${JOB_CORPUS_AWK:-awk}" -F, \
    '{ sub(/\r$/, ""); if (FNR > 1 && NF >= 2) print "x" $2 "y" }' "$@"
) || exit $?
[ -n "$teams" ] || exit 0
sorted=$(
  printf '%s\n' "$teams" | LC_ALL=C sort
) || exit $?
counted=$(
  printf '%s\n' "$sorted" | LC_ALL=C uniq -c
) || exit $?
printf '%s\n' "$counted" | LC_ALL=C "${JOB_CORPUS_AWK:-awk}" '
  {
    match($0, /^[[:space:]]*[0-9]+ /)
    count = substr($0, 1, RLENGTH - 1) + 0
    encoded = substr($0, RLENGTH + 1)
    team = encoded
    sub(/^x/, "", team)
    sub(/y$/, "", team)
    printf "%s %d\n", team, count
  }
'
