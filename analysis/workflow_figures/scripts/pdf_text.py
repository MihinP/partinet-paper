"""Group gs txtwrite spans into text lines: y, x0, x1, font, size, text."""
import re, sys
spans = []
cur = None
for l in sys.stdin:
    m = re.match(r'<span bbox="(\d+) (\d+) (\d+) (\d+)" font="([^"]+)" size="([\d.]+)">', l)
    if m:
        x0, y0, x1, y1 = map(int, m.groups()[:4]); cur = [y0, x0, x1, m.group(5).split('+')[-1], float(m.group(6)), '']
        spans.append(cur)
    else:
        cur[5] += re.search(r'c="([^"]*)"', l).group(1)
spans.sort(key=lambda s: (s[0], s[1]))
lines = []
for s in spans:
    if lines and lines[-1][0] == s[0] and lines[-1][3] == s[3] and s[1] - lines[-1][2] < 12:
        lines[-1][2] = s[2]; lines[-1][5] += s[5]
    else:
        lines.append(list(s))
for y, x0, x1, f, sz, t in lines:
    print(f"{y}\t{x0}\t{x1}\t{f}\t{sz:g}\t{t}")
