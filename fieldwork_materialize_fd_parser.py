from pathlib import Path
import re

p = Path('bubblewrap.c')
text = p.read_text()
include_anchor = '#include <ctype.h>\n'
if text.count(include_anchor) != 1:
    raise SystemExit(f'include anchor count={text.count(include_anchor)}')
text = text.replace(include_anchor, include_anchor + '#include <errno.h>\n#include <limits.h>\n', 1)

helper_anchor = 'static void\nparse_args_recurse (int          *argcp,\n'
if text.count(helper_anchor) != 1:
    raise SystemExit(f'helper anchor count={text.count(helper_anchor)}')
helper = '''static int\nparse_fd (const char *value)\n{\n  char *endptr = NULL;\n  long parsed;\n\n  errno = 0;\n  parsed = strtol (value, &endptr, 10);\n  if (value[0] == 0 || endptr[0] != 0 || errno == ERANGE || parsed < 0 || parsed > INT_MAX)\n    die ("Invalid fd: %s", value);\n\n  return (int) parsed;\n}\n\n'''
text = text.replace(helper_anchor, helper + helper_anchor, 1)
for var in ('the_fd', 'file_fd', 'src_fd'):
    text = text.replace(f'          int {var};\n          char *endptr;\n', f'          int {var};\n')
pattern = re.compile(
    r'(?P<indent> +)(?P<var>the_fd|file_fd|src_fd) = strtol \(argv\[1\], &endptr, 10\);\n'
    r'(?P=indent)if \(argv\[1\]\[0\] == 0 \|\| endptr\[0\] != 0 \|\| (?P=var) < 0\)\n'
    r'(?P=indent)  die \("Invalid fd: %s", argv\[1\]\);\n'
)
text, count = pattern.subn(lambda m: f"{m.group('indent')}{m.group('var')} = parse_fd (argv[1]);\n", text)
if count != 15:
    raise SystemExit(f'FD parser replacements={count}, want 15')
if text.count('parse_fd (argv[1]);') != 15:
    raise SystemExit('unexpected shared parser count')
p.write_text(text)

t = Path('tests/test-run.sh')
test = t.read_text()
anchor = '''${BWRAP} --help > help.txt\nassert_file_has_content help.txt "usage: ${BWRAP}"\nok "Help works"\n'''
if test.count(anchor) != 1:
    raise SystemExit(f'test anchor count={test.count(anchor)}')
addition = r'''

# FD arguments are stored as int, so values outside that range must be rejected
# before they can alias a different live descriptor after narrowing.
if printf '%s\0' '--version' | ${BWRAP} --args 4294967296 > oversized-fd-args.txt 2> oversized-fd-args.err; then
    assert_not_reached "oversized --args fd was accepted"
fi
assert_file_has_content oversized-fd-args.err "Invalid fd: 4294967296"

if ${BWRAP} --file 4294967296 /tmp/oversized-fd -- true > oversized-fd-file.txt 2> oversized-fd-file.err; then
    assert_not_reached "oversized --file fd was accepted"
fi
assert_file_has_content oversized-fd-file.err "Invalid fd: 4294967296"
ok "oversized fd arguments are rejected before narrowing"
'''
t.write_text(test.replace(anchor, anchor + addition, 1))
