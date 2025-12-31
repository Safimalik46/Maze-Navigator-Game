from settings import *
import random

def generate_maze():
    maze = [[1] * MAZE_SIZE for _ in range(MAZE_SIZE)]

    stack = [(1, 1)]
    maze[1][1] = 0
    dirs = [(1,0),(-1,0),(0,1),(0,-1)]

    while stack:
        x, y = stack[-1]
        random.shuffle(dirs)
        carved = False

        for dx, dy in dirs:
            nx, ny = x + dx*2, y + dy*2
            if 1 <= nx < MAZE_SIZE-1 and 1 <= ny < MAZE_SIZE-1 and maze[ny][nx] == 1:
                maze[y+dy][x+dx] = 0
                maze[ny][nx] = 0
                stack.append((nx, ny))
                carved = True
                break

        if not carved:
            stack.pop()
    
    # Ensure goal position is accessible (not a wall)
    goal_x, goal_y = MAZE_SIZE-2, MAZE_SIZE-2
    if maze[goal_y][goal_x] == 1:
        # Carve path to goal if it's a wall
        maze[goal_y][goal_x] = 0
        # Try to connect it to nearby paths
        for dx, dy in [(0,1), (0,-1), (1,0), (-1,0)]:
            nx, ny = goal_x + dx, goal_y + dy
            if 0 <= nx < MAZE_SIZE and 0 <= ny < MAZE_SIZE and maze[ny][nx] == 0:
                break

    return maze
