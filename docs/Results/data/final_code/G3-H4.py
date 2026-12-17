def find_empty(board):
    for r in range(9):
        for c in range(9):
            if board[r][c] == ".":
                return (r, c)
    return None

def is_valid(board, row, col, num):
    num_str = str(num)
    for i in range(9):
        if board[row][i] == num_str or board[i][col] == num_str:
            return False
    start_row, start_col = 3 * (row // 3), 3 * (col // 3)
    for r in range(start_row, start_row + 3):
        for c in range(start_col, start_col + 3):
            if board[r][c] == num_str:
                return False
    return True

def solve_sudoku(board):
    find = find_empty(board)
    if not find:
        return True
    
    row, col = find
    for num in range(1, 10):
        if is_valid(board, row, col, num):
            board[row][col] = str(num)
            
            if solve_sudoku(board):
                return True
            
            # Undo step: Erase digit on dead-end branch
            board[row][col] = "."

    return False

# Inline Test Case
test_board = [
    ["5","3",".",".","7",".",".",".","."],
    ["6",".",".","1","9","5",".",".","."],
    [".","9","8",".",".",".",".","6","."],
    ["8",".",".",".","6",".",".",".","3"],
    ["4",".",".","8",".","3",".",".","1"],
    ["7",".",".",".","2",".",".",".","6"],
    [".","6",".",".",".",".","2","8","."],
    [".",".",".","4","1","9",".",".","5"],
    [".",".",".",".","8",".",".","7","9"]
]

print("Solved:", solve_sudoku(test_board))
print("Board cell (0,2):", test_board[0][2])