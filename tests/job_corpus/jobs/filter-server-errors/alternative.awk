# Independent POSIX awk implementation of the filter-server-errors job.
{ sub(/\r+$/, "") }
NF >= 9 && $9 ~ /^[0-9]+$/ && $9 + 0 >= 500 { print $7 }
