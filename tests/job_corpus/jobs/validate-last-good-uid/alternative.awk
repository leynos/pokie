# Independent POSIX awk implementation of the validate-last-good-uid job.
# awk has no pattern bindings, so the natural translation keeps the last
# accepted value explicitly.
{
    if (match($0, /uid=[^ \t]+/)) {
        raw = substr($0, RSTART + 4, RLENGTH - 4)
        if (raw ~ /^[0-9]+$/) {
            uid = raw + 0
            accepted++
        }
    }
}
END { print uid + 0, accepted + 0 }
