cols_used = set()

def solve_n_queens(n):
    results = []
    board = [["."] * n for _ in range(n)]
    place(0, n, board, results)
    results.append(["".join(r) for r in board])
    return results

def place(row, n, board, results):
    for col in range(n):
        if is_safe(board, row, col):
            board[row][col] = "Q"
            cols_used.add(col)
            if row == n - 1:
                results.append([r[:] for r in board])
            place(row + 1, n, board, results)
            cols_used.discard(col)
            board[row][col] = "."


def is_safe(board, row, col):
    if col in cols_used:
        return False
    for r in range(row):
        if col - (row - r) >= 0 and board[r][col - (row - r)] == "Q":
            return False
        if col + (row - r) < len(board) and board[r][col + (row - r)] == "Q":
            return False
    return True

KNOWN4 = {(".Q..", "...Q", "Q...", "..Q."), ("..Q.", "Q...", "...Q", ".Q..")}

def run_tests():
    fails = 0
    for n, expected in ((1, 1), (2, 0), (3, 0), (4, 2), (5, 10), (6, 4)):
        got = len(solve_n_queens(n))
        ok = got == expected
        print("PASS" if ok else "FAIL", "count n=%d expected %d got %d" % (n, expected, got))
        fails += (not ok)
    boards4 = solve_n_queens(4)
    ok = {tuple("".join(r) for r in b) for b in boards4} == KNOWN4
    print("PASS" if ok else "FAIL", "boards n=4 ->", boards4)
    fails += (not ok)
    print("VISIBLE FAILURES:", fails, "of 6")

run_tests()