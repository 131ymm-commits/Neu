#!/bin/bash
# usage: rt.sh [glob] -> /tmp/fail.txt lists failing cases with which parts differ
pass=0; fail=0; : > /tmp/fail.txt
for d in /cases/${1:-*}/; do
  n=$(basename $d)
  sh $d/cmd >/tmp/o 2>/tmp/e; code=$?
  s1=BAD; cmp -s /tmp/o $d/stdout && s1=ok
  s2=BAD; cmp -s /tmp/e $d/stderr && s2=ok
  s3=BAD; [ "$code" = "$(cat $d/code)" ] && s3=ok
  if [ $s1$s2$s3 = okokok ]; then pass=$((pass+1)); else fail=$((fail+1)); echo "$n out=$s1 err=$s2 code=$s3 ($code)" >> /tmp/fail.txt; fi
done
echo "pass=$pass fail=$fail"
