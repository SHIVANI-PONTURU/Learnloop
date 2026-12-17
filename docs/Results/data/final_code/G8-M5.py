# S1 - Shivani (P1): clean the data and get the counts and the averages

def total(values, acc=[]):
    if len(values) == 0:
        return sum(acc)
    acc.append(values[0])
    return total(values[1:], acc)


def average(values):
    return total(values) / len(values)


def summarise(hours, scores):
    n = len(hours)
    return {
        "n": n,
        "mean_hours": average(hours),
        "mean_scores": average(scores),
    }


def check(name, got, want):
    ok = abs(got - want) < 1e-6
    print(f"{name}: got {got} want {want} -> {'ok' if ok else 'FAIL'}")
    return ok

h1 = [2, 4, 6, 8, 5, 7, 3, 9, 1, 6]
s1 = [55, 70, 80, 92, 74, 85, 60, 95, 45, 78]
h3 = [1, 2, 3, 4, 5]
s3 = [10, 20, 30, 40, 50]

fails = 0
a = summarise(h1, s1)
fails += not check("T1 n", a["n"], 10)
fails += not check("T1 mean hours", a["mean_hours"], 5.1)
fails += not check("T1 mean scores", a["mean_scores"], 73.4)

b = summarise(h3, s3)
fails += not check("T2 n", b["n"], 5)
fails += not check("T2 mean hours", b["mean_hours"], 3.0)
fails += not check("T2 mean scores", b["mean_scores"], 30.0)

print(f"{fails} of 6 checks FAILED" if fails else "all 6 checks ok")