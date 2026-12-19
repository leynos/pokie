# Independent POSIX awk implementation of the filter-first-timeouts job.
# POSIX awk's exit still runs END, and NR counts delivered records only.
BEGIN { shown = 0 }
{
    sub(/\r+$/, "")
}
/timeout/ {
    print $0
    shown += 1
    if (shown == 2) {
        exit
    }
}
END { print "read " NR }
