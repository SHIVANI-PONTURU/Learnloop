def group_anagrams(words):
    groups = {}
    for w in words:
        key = frozenset(w)
        groups.setdefault(key, []).append(w)
    return list(groups.values())


for words, expected in [(["aab", "abb"], 2), ([""], 1), (["a"], 1)]:
    got = group_anagrams(words)
    print(words, "->", got, "groups", len(got), "expected", expected,
          "OK" if len(got) == expected else "FAIL")