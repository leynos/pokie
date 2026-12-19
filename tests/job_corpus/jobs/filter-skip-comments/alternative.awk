# Independent POSIX awk implementation of the filter-skip-comments job.
{ sub(/\r+$/, "") }
/^#/ {
    next
}
/ERROR/ {
    print "error:", $0
}
NF > 2 {
    print "long:", NR
}
