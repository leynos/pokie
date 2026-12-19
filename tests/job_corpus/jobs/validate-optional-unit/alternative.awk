# Independent POSIX awk implementation of the validate-optional-unit job.
#
# POSIX awk has no capture groups. match(), substr(), and split() recover the
# number and the optional unit; an empty unit is indistinguishable from an
# absent one, which matches the proposed pattern's behaviour.
{ sub(/\r+$/, "") }
/size=[0-9]+/ {
    if (match($0, /size=[0-9]+( unit=[A-Za-z0-9_]+)?/)) {
        text = substr($0, RSTART, RLENGTH)
        n = text
        sub(/^size=/, "", n)
        sub(/ unit=.*$/, "", n)
        unit = ""
        if (index(text, " unit=") > 0) {
            unit = text
            sub(/^.* unit=/, "", unit)
        }
        if (unit == "") {
            print n + 0, "bytes"
        } else if (unit == "KiB") {
            print (n + 0) * 1024, "bytes"
        } else {
            print "unknown unit", unit
        }
    }
}
