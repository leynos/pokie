# Independent POSIX awk implementation of the filter-missing-email job.
# Run with -F, by the job definition; an absent field reads as the empty string.
{
    sub(/\r+$/, "")
}
$3 == "" { print $1 }
