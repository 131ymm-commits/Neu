# numfmt notes (original = GNU numfmt 9.x; uutils port in /opt/utils/numfmt is a rough ref)
- /tmp/all.txt summary lines: name|args|stdout-head|code (regenerate if /tmp lost)
- Errors: "numfmt: MSG" on stderr. getopt-style: "-1..." treated as option -> "invalid option -- '1'" + "Try 'numfmt --help' for more information." exit 1
- Input parse: exact decimal. "12." "1." ".1"? -> invalid number; "1.2.3","1e3","1,000","123abc","1.22." -> invalid suffix in input
- Suffix w/o --from (scale none) -> "rejecting suffix in input: ‘4M’ (consider using --from)" code 2
- too large convert: "value too large to be converted: ‘X’" code2 (34+ digit numbers)
- Rounding scaled (|s|>=1 or after scaling): |s|<10 -> 1 decimal via method on 10*s; else integer via method.  default from-zero = ceil magnitude (1234->1.3k)
- Unscaled default (no --to, value<base): 0.1->0, 0.9->1, 9.3->9 => NEAREST (half away) ; --round up 999.5 -> 1.0k (method applied, then rescale)
- up=ceil, down=floor, towards-zero=trunc, nearest=half away from zero
- --format %.Nf: round by method at N decimals using exact decimal (1.555 nearest -> 1.56)
- Unscaled default: 9.300000000000000000 w/o --to prints as-is (no rounding when no --to).
- Too large to convert: 34+ digit inputs (6.5e33) fail; 1E=1e18 ok. Threshold guess: abs>=1e33 -> error.
- --to si 999.9 ->1.0k ; 1023.9 iec->1.0K ; 999.99->1.0k
- --to-unit=1024 6000.0 -> 5.9 (from-zero), negative -5.9; up=ceil(-5.8)
- --format: %f with ' grouping, width, 0 pad, - left. --format %.2f 1.555 nearest -> 1.56
- header/field/padding: see cases 0221-0224, 0335(field 3 of 'Hello 40M World 90G' -> error invalid number 'World' exit2 but stdout 'Hello 40M ' printed first)

## Session 2 (context reset; src was empty). Key facts:
- /tmp/summary.txt: per-case one-line summary (regen with loop over /cases: code, stdout, stderr, stdin)
- Args are processed as lines (split by delimiter/field), output each arg + "\n" (or \0 with -z).
  On error mid-line: prefix already built is printed (no newline), then stderr msg, exit 2.
- --invalid=fail/warn/ignore: keep going, print the input field as-is (e.g. "abc"); exit 2 for fail, 0 for warn/ignore.
- Option parsing getopt-style: "-1" -> "invalid option -- '1'" + Try msg, exit 1.
- Errors: invalid number: ‘X’ (no suffix parse), invalid suffix in input: ‘X’, rejecting suffix in input: ‘X’ (consider using --from), exit 2.
- Plan (session 2): exact decimal Dec{digits,scale}; SI k: scale shift; IEC: *5^(10k) and shift. k=0 rounding=nearest (from-zero), up/down/tz as given. k>=1: 1 decimal if <10 else integer; from-zero=ceil magnitude.
- Padding applies to whole output incl. suffix. Errors: invalid padding value/field value/unit size exit 1.
- PROGRESS: /work/src/dec.rs written (Dec: exact decimal, round(dec,Method)). NEXT: /work/src/main.rs (args getopt, parse, scale, output, fields). Field semantics: default-delim field includes leading whitespace; output = ws + number right-aligned to (fieldlen-wslen) when default padding. 1000Q+ -> "value too large to be printed: '1e+33' (cannot handle values > 999Q)" exit 2.

## Session 3: main.rs was broken (did not compile). Decision: REWRITE main.rs cleanly, port logic from /opt/utils/numfmt/src/format.rs (format_string, transform_to/from, parse) which mirrors GNU.
- positional args: each processed as line; --header only applies to stdin. Padding applies to args too.
- format: format width overrides padding; implicit padding (default-delim field width) applies after.
- /tmp/cmds.txt = "name|args" list of all cases.

## Session 3 design (decided, implement next)
- Input parse: num = -?digits(.digits)?; num no digits: first char '.' -> invalid suffix, else invalid number. num ends '.' -> invalid number.
  rest empty ok; rest first char unit letter (KMGTPEZYRQ/k): from none -> "rejecting suffix in input: ‘X’ (consider using --from)"; iec-i w/o 'i' -> "missing 'i' suffix in input: ‘X’ (e.g Ki/Mi/Gi)"; valid letter + tail -> "invalid suffix in input ‘X’: ‘tail’"; else "invalid suffix in input: ‘X’".
  total digits>=34 -> "value too large to be converted: ‘X’" exit 2.
- Convert (to!=None): cur=v (/to_unit). k loop: k0 r=round(cur,0,m0 (FromZero->Nearest)); k>=1: r1=round(cur,1,m) if |r1|<10 use 1 decimal else round 0. if int part>=base -> cur=r/base, k++. k==11 -> "value too large to be printed: 'Xe+NN' (cannot handle values > 999Q)" exit 2.
- Output: sign, int, '.'+dec digits, unit char (SI k/IEC K / IEC-I Ki), --suffix.
- Format: width/zero/left from %spec override padding; else implicit (ws-mode field with prefix: pad num to field.len()) or --padding.
- Ws mode: per field prefix=ws run; output prefix + converted. Delim mode: split by delim, no implicit pad. Header only for stdin. Errors: abort -> flush partial, msg, exit2; fail -> msg, continue, exit 2; warn -> msg, exit0; ignore -> silent, exit0.
