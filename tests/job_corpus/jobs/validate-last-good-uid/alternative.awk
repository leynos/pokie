# Independent POSIX awk implementation of the validate-last-good-uid job.
# awk has no pattern bindings, so the natural translation keeps the last
# accepted value explicitly.
{ sub(/\r+$/, "") }
{
    if (match($0, /uid=[^ \t]+/)) {
        raw = substr($0, RSTART + 4, RLENGTH - 4)
        if (raw ~ /^[+-]?[0-9]+$/) {
            value = raw + 0
            if (value >= 0) {
                uid = value
                accepted++
            }
        }
    }
}
END {
    if (accepted > 0) {
        print uid, accepted
    } else {
        print "None", 0
    }
}
