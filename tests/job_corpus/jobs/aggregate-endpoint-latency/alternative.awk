# Independent POSIX awk implementation of the aggregate-endpoint-latency job.
# POSIX awk neither exposes Python's float grammar nor fixes array order; the
# explicit decimal pattern is the declared divergence on float-spellings, and
# the job compares the output as sorted lines. Records outside the rule's
# two-field shape are skipped but still count in NR, the rejection denominator.
{ sub(/\r+$/, "") }
/^[^ \t]+ [^ \t]+$/ {
    endpoint = $1
    text = $2
    if (text ~ /^[0-9]+(\.[0-9]+)?$/) {
        total[endpoint] += text + 0
        count[endpoint]++
    } else {
        rejected++
    }
}
END {
    for (endpoint in total) {
        printf "%s %.2f\n", endpoint, total[endpoint] / count[endpoint]
    }
    printf "rejected %d of %d\n", rejected, NR
}
