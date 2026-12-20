# Independent POSIX awk implementation of the aggregate-port-changes job.
#
# Under BIND-2 a helper called from a guard reads committed program state, not
# a tentative candidate binding. Awk makes that committed state an explicit
# prev variable that is updated only after the guard succeeds.
{ sub(/\r+$/, "") }
$0 !~ /^svc=[A-Za-z0-9_]+ port=[^ \t]+$/ {
    malformed++
    next
}
{
    name = substr($1, 5)
    text = substr($2, 6)
    if (text !~ /^[+-]?[0-9]+$/) {
        malformed++
        next
    }
    value = text + 0
    if (!have_prev || value != prev) {
        changes++
        print name, value
        prev = value
        have_prev = 1
    }
}
END { print changes + 0, malformed + 0 }
