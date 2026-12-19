# Independent POSIX awk implementation of the aggregate-status-counts job.
# POSIX leaves for (key in array) order unspecified, so the job compares this
# alternative's lines as a sorted set.
{ sub(/\r+$/, "") }
NF >= 9 { counts[$9]++ }
END {
    for (status in counts) {
        print status, counts[status]
    }
}
