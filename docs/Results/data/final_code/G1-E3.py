VALUES = {
    "I": 1,
    "V": 5,
    "X": 10,
    "L": 50,
    "C": 100,
    "D": 500,
    "M": 1000,
}

def roman_to_int(s):
    total = 0

    for i, ch in enumerate(s):
        if i + 1 < len(s) and VALUES[ch] < VALUES[s[i + 1]]:
            total -= VALUES[ch]
        else:
            total += VALUES[ch]

    return total

while True:
    user_input = input("Enter Roman numeral: ")

    if user_input == "":
        break

    print(roman_to_int(user_input.upper()))