# Independent POSIX awk implementation of the filter-server-errors job.
NF >= 9 && $9 ~ /^[0-9]+$/ && $9 + 0 >= 500 { print $7 }
