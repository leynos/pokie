#!/bin/sh
# Independent shell pipeline implementation of the aggregate-status-counts job.
# It passes input bytes to awk without decoding, so the job declares a
# divergence on invalid-utf8. The runner supplies the selected awk executable
# as JOB_CORPUS_AWK, so the pipeline does not depend on PATH's awk.
LC_ALL=C "${JOB_CORPUS_AWK:-awk}" 'NF >= 9 { print $9 }' "$@" \
  | LC_ALL=C sort \
  | uniq -c \
  | LC_ALL=C "${JOB_CORPUS_AWK:-awk}" '{ print $2, $1 }'
