def get_neighbors(row, col, grid):
    """
    Returns valid adjacent cells (up, down, left, right) that stay within grid bounds.
    """
    rows = len(grid)
    cols = len(grid[0])
    neighbors = []
    
    # Adjacent directions: (row_offset, col_offset)
    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    
    for dr, dc in directions:
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            neighbors.append((nr, nc))
            
    return neighbors

def manhattan(a, b):
    """
    Returns the Manhattan distance between two points a and b.
    a and b should be tuples or lists of (row, col).
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
