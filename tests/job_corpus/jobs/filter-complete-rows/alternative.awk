# Independent POSIX awk implementation of the filter-complete-rows job.
#
# POSIX awk has no general float() conversion, so the explicit decimal pattern
# accepts only ASCII decimals; exponent notation is the declared divergence on
# float-spellings. The field loop mirrors the program's try/except/finally and
# `next`: each attempted field increments seen, and the first failure skips the
# rest of that record.
{ sub(/\r+$/, "") }
NR > 1 {
    split($0, fields, ",")
    total = 0
    aborted = 0
    for (field = 2; field <= 4; field++) {
        seen++
        if (fields[field] ~ /^[+-]?[0-9]+(\.[0-9]+)?$/) {
            total += fields[field] + 0
        } else {
            skipped++
            aborted = 1
            break
        }
    }
    if (!aborted) {
        printf "%s %.1f\n", fields[1], total
    }
}
END { print seen + 0, skipped + 0 }
