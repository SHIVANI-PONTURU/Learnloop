def trap(height):
    if not height:
        return 0
    total = 0
    for i in range(len(height)):
        left = max(height[:i + 1])
        right = max(height[i:])
        total += min(left, right) - height[i]
    return total


for h, expected in [([2, 0, 2], 2), ([3], 0), ([], 0), ([4, 2, 3], 1)]:
    got = trap(h)
    print(h, "->", got, "expected", expected, "OK" if got == expected else "FAIL")