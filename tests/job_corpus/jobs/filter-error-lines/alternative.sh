#!/bin/sh
# Independent POSIX shell implementation of the filter-error-lines job.
#
# POSIX shell variables cannot hold NUL bytes, so `od` renders each operand as
# decimal byte values. The loop matches the ASCII word-boundary approximation
# used by the awk alternative, strips trailing carriage returns, and rebuilds
# the matching record with printf octal escapes. This keeps NUL bytes, uses
# only POSIX features, and creates no temporary files. The C-locale word class
# treats non-ASCII bytes as boundaries, so the job declares divergences for
# invalid UTF-8 and non-ASCII word characters.
if [ "$#" -eq 0 ]; then
  set -- -
fi

dump_operand() {
  if [ "$1" = "-" ]; then
    LC_ALL=C od -v -A n -t u1
  else
    LC_ALL=C od -v -A n -t u1 -- "$1"
  fi
}

flush_record() {
  if [ "$mstate" -eq 5 ]; then
    matched=1
  fi
  if [ "$matched" -eq 1 ]; then
    while :; do
      case "$record" in
        *" 13") record=${record%" 13"} ;;
        *) break ;;
      esac
    done
    format=""
    for byte in $record; do
      high=$((byte / 64))
      mid=$(((byte / 8) % 8))
      low=$((byte % 8))
      format="${format}\\0${high}${mid}${low}"
    done
    printf '%b' "${format}\\012" || return $?
  fi
  record=""
  matched=0
  mstate=0
  prev_word=0
  return 0
}

for operand in "$@"; do
  bytes=$(dump_operand "$operand") || exit $?
  record=""
  matched=0
  mstate=0
  prev_word=0
  for byte in $bytes; do
    if [ "$byte" -eq 10 ]; then
      flush_record || exit $?
      continue
    fi
    record="${record} ${byte}"
    case "$byte" in
      4[89]|5[0-7]|6[5-9]|7[0-9]|8[0-9]|90|95|9[7-9]|10[0-9]|11[0-9]|12[0-2])
        is_word=1
        ;;
      *)
        is_word=0
        ;;
    esac
    case "$mstate" in
      0)
        if [ "$byte" -eq 69 ] && [ "$prev_word" -eq 0 ]; then
          mstate=1
        fi
        ;;
      5)
        if [ "$is_word" -eq 0 ]; then
          matched=1
        fi
        mstate=0
        ;;
      *)
        case "$mstate" in
          1|2|4) expect=82 ;;
          3) expect=79 ;;
        esac
        if [ "$byte" -eq "$expect" ]; then
          mstate=$((mstate + 1))
        else
          mstate=0
        fi
        ;;
    esac
    prev_word=$is_word
  done
  flush_record || exit $?
done
exit 0
