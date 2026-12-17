def is_palindrome(x):
    s = str(x)
    return s == s[::-1]


for n, expected in [(0, True), (1221, True), (1000021, False), (-101, False)]:
    got = is_palindrome(n)
    print(n, "->", got, "expected", expected, "OK" if got == expected else "FAIL")