def min_window(s, t):
    need = set(t)
    best = ""
    for left in range(len(s)):
        for right in range(left, len(s)):
            window = s[left:right + 1]
            if need.issubset(set(window)):
                if not best or len(window) < len(best):
                    best = window
                break
    return best


for s, t, expected in [("ADOBECODEBANC", "AABC", "ADOBECODEBA"),
                       ("a", "aa", ""), ("ab", "b", "b")]:
    got = min_window(s, t)
    print(repr(s), repr(t), "->", repr(got), "expected", repr(expected),
          "OK" if got == expected else "FAIL")