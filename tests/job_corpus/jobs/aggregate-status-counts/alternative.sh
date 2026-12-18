#!/bin/sh
# Independent shell pipeline implementation of the aggregate-status-counts job.
# It passes input bytes to awk without decoding, so the job declares a
# divergence on invalid-utf8.
LC_ALL=C awk 'NF >= 9 { print $9 }' "$@" | LC_ALL=C sort | uniq -c | LC_ALL=C awk '{ print $2, $1 }'
