def length_of_longest(s):
    seen = {}
    left = 0
    longest = 0
    for right, ch in enumerate(s):
        if ch in seen:
            left = seen[ch] + 1
        seen[ch] = right
        longest = max(longest, right - left + 1)
    return longest


for s, expected in [("abba", 2), ("tmmzuxt", 5), ("", 0), ("dvdf", 3)]:
    got = length_of_longest(s)
    print(repr(s), "->", got, "expected", expected, "OK" if got == expected else "FAIL")