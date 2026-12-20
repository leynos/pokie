# Independent POSIX awk implementation of the aggregate-csv-by-header job.
#
# The runner supplies -F, so the separator is a literal comma. FNR resets per
# operand, which skips a header in every file. POSIX leaves for (key in array)
# order unspecified, so the job compares this alternative's output as sorted
# lines.
{ sub(/\r+$/, "") }
FNR == 1 { next }
NF >= 2 { teams[$2]++ }
END {
    for (team in teams) {
        print team, teams[team]
    }
}
