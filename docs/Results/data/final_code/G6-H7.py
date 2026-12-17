def group_words(words, maxWidth):
    lines = []
    cur = []
    count = 0
    for w in words:
        if count + len(cur) + len(w) <= maxWidth:
            cur.append(w)
            count = count + len(w)
        else:
            lines.append(cur)
            cur = [w]
            count = len(w)
    lines.append(cur)
    return lines


def pad_line(line, maxWidth):
    if len(line) == 1:
        return line[0].ljust(maxWidth)
    total = maxWidth - sum(len(w) for w in line)
    gaps = len(line) - 1
    each = total // gaps
    extra = total % gaps
    s = ""
    for i in range(len(line) - 1):
        if i < extra:
            s = s + line[i] + " " * (each + 1)
        else:
            s = s + line[i] + " " * each
    s = s + line[-1]
    return s


def fullJustify(words, maxWidth):
    lines = group_words(words, maxWidth)
    out = []
    for line in lines:
        if line == lines[-1]:
            s = " ".join(line)
            out.append(s.ljust(maxWidth))
        else:
            out.append(pad_line(line, maxWidth))
    return out


tests = [
    (["This","is","an","example","of","text","justification."], 16,
     ['This    is    an', 'example  of text', 'justification.  ']),
    (["Science","is","what","we","understand","well","enough","to","explain","to","a","computer.","Art","is","everything","else","we","do"], 20,
     ['Science  is  what we', 'understand      well', 'enough to explain to', 'a  computer.  Art is', 'everything  else  we', 'do                  ']),
    (["ab","cd","ef","gh"], 6,
     ['ab  cd', 'ef gh ']),
]

bad = 0
for i, (words, width, want) in enumerate(tests, 1):
    print("--- test", i)
    got = fullJustify(words, width)
    print("   got: ", got)
    print("   want:", want)
    print("   lengths:", [len(x) for x in got], "should all be", width)
    if got == want:
        print("   PASS")
    else:
        print("   FAIL")
        bad = bad + 1

print("failed", bad, "of", len(tests))

assert bad == 0, "visible tests are wrong: " + str(bad) + " of " + str(len(tests))