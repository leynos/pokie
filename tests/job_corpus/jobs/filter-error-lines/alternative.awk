# Independent POSIX awk implementation of the filter-error-lines job.
#
# It approximates the word boundary without GNU extensions, because CI's awk
# is mawk. It does not validate input encodings, which is why the job declares
# a divergence on invalid-utf8.
{ sub(/\r+$/, "") }
/(^|[^A-Za-z0-9_])ERROR([^A-Za-z0-9_]|$)/ { print $0 }
