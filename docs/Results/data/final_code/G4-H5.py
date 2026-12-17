def is_match(s, p):
    i = 0
    j = 0
    star_j = -1
    star_i = 0

    while i < len(s) and j < len(p):
        if s[i] == p[j] or p[j] == "?":
            i += 1
            j += 1

        elif p[j] == "*":
            star_j = j
            star_i = i
            j += 1

        elif star_j == -1:
            return False

        else:
            star_i += 1
            i = star_i
            j = star_j + 1

    while j < len(p) and p[j] == "*":
        j += 1

    return i == len(s) and j == len(p)


tests = [
    ("abc", "abc"),
    ("abc", "ab"),
    ("abc", "a?c"),
    ("ac", "a?c"),
    ("abc", "abd"),
    ("abc", "a*c"),
    ("abc", "*"),
]

for s, p in tests:
    print(s, p, is_match(s, p))