# Independent POSIX awk implementation of the validate-request-ids job.
{ sub(/\r+$/, "") }
{
    if (match($0, /req=[^ \t]+ ms=[^ \t]+/)) {
        pair = substr($0, RSTART, RLENGTH)
        rid = pair
        sub(/^req=/, "", rid)
        sub(/ ms=.*$/, "", rid)
        ms = pair
        sub(/^req=[^ \t]+ ms=/, "", ms)
        if (rid ~ /^[0-9A-Fa-f]+$/ && ms ~ /^[0-9]+$/) {
            print rid, ms
        } else {
            malformed += 1
        }
    }
}
END { print "malformed", malformed + 0 }
