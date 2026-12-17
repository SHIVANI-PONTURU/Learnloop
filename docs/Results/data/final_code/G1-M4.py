mapping = {
    "2": "abc",
    "3": "def",
    "4": "ghi",
    "5": "jkl",
    "6": "mno",
    "7": "pqrs",
    "8": "tuv",
    "9": "wxyz"
}

def letter_combinations(digits):
    if not digits:
        return []

    result = [""]

    for digit in digits:
        new_result = []

        for combo in result:
            for ch in mapping[digit]:
                new_result.append(combo + ch)

        result = new_result

    return result


print("23 ->", letter_combinations("23"))
print("234 ->", letter_combinations("234"))
print("79 ->", letter_combinations("79"))
print("empty ->", letter_combinations(""))
print("2 ->", letter_combinations("2"))