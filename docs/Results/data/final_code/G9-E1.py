def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []


for nums, target, expected in [([3, 3], 6, [0, 1]), ([1, 5, 5], 10, [1, 2]),
                               ([0, 4, 3, 0], 0, [0, 3])]:
    got = two_sum(nums, target)
    print(nums, target, "->", got, "expected", expected,
          "OK" if got == expected else "FAIL")