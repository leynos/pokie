# Independent POSIX awk implementation of the aggregate-endpoint-latency job.
# POSIX awk neither exposes Python's float grammar nor fixes array order; the
# explicit decimal pattern is the declared divergence on float-spellings, and
# the job compares the output as sorted lines.
{
    if (NF == 2 && $1 ~ /^[^ \t]+$/ && $2 ~ /^[0-9]+(\.[0-9]+)?$/) {
        endpoint = $1
        value = $2 + 0
        if (value >= 0) {
            if (value > 0) {
                total[endpoint] += value
                count[endpoint]++
            }
            seen++
            next
        }
    }
    rejected++
}
END {
    for (endpoint in total) {
        printf "%s %.2f\n", endpoint, total[endpoint] / count[endpoint]
    }
    printf "rejected %d of %d\n", rejected, seen + rejected
}
