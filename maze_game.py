import pygame
import time
import random
import math
import sys
from collections import deque

from settings import *
from maza_generator import generate_maze

# Initialize Pygame
pygame.init()
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("2D Maze Navigator")
clock = pygame.time.Clock()

# Fonts
font_large = pygame.font.Font(None, 48)
font_medium = pygame.font.Font(None, 36)
font_small = pygame.font.Font(None, 24)

###############################################################################
#                             MENU SYSTEM
###############################################################################
state = MENU

def show_menu():
    screen.fill(COLOR_BLACK)
    title = font_large.render("2D MAZE NAVIGATOR", True, COLOR_WHITE)
    title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 150))
    screen.blit(title, title_rect)
    
    y_offset = 250
    options = [
        "1. Start Game",
        "2. Settings",
        f"3. Multiplayer: {'ON' if enable_multiplayer else 'OFF'}",
        "4. Quit",
        "",
        "Controls: WASD to move"
    ]
    
    for option in options:
        if option:
            text = font_medium.render(option, True, COLOR_WHITE)
            text_rect = text.get_rect(center=(SCREEN_WIDTH//2, y_offset))
            screen.blit(text, text_rect)
        y_offset += 50
    
    pygame.display.flip()

def show_settings():
    screen.fill(COLOR_BLACK)
    title = font_large.render("SETTINGS", True, COLOR_WHITE)
    title_rect = title.get_rect(center=(SCREEN_WIDTH//2, 150))
    screen.blit(title, title_rect)
    
    diff_text = font_medium.render(f"Difficulty: {difficulty}", True, COLOR_WHITE)
    diff_rect = diff_text.get_rect(center=(SCREEN_WIDTH//2, 300))
    screen.blit(diff_text, diff_rect)
    
    hint = font_small.render("Up/Down to change | ESC to return", True, COLOR_GRAY)
    hint_rect = hint.get_rect(center=(SCREEN_WIDTH//2, 400))
    screen.blit(hint, hint_rect)
    
    pygame.display.flip()

def show_end_screen(text):
    screen.fill(COLOR_BLACK)
    lines = text.split('\n')
    y_offset = 200
    for line in lines:
        if line:
            text_surface = font_medium.render(line, True, COLOR_WHITE)
            text_rect = text_surface.get_rect(center=(SCREEN_WIDTH//2, y_offset))
            screen.blit(text_surface, text_rect)
        y_offset += 50
    
    restart = font_small.render("Press R to restart | ESC to quit", True, COLOR_GRAY)
    restart_rect = restart.get_rect(center=(SCREEN_WIDTH//2, 500))
    screen.blit(restart, restart_rect)
    
    pygame.display.flip()

# Menu loop
show_menu()
running = True
while state in (MENU, SETTINGS) and running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            global difficulty, enable_multiplayer
            k = event.key
            
            if state == MENU:
                if k == pygame.K_1:
                    state = PLAYING
                elif k == pygame.K_2:
                    state = SETTINGS
                    show_settings()
                elif k == pygame.K_3:
                    enable_multiplayer = not enable_multiplayer
                    show_menu()
                elif k == pygame.K_4 or k == pygame.K_ESCAPE:
                    running = False
            
            elif state == SETTINGS:
                if k == pygame.K_UP:
                    difficulty = min(3, difficulty + 1)
                    show_settings()
                elif k == pygame.K_DOWN:
                    difficulty = max(1, difficulty - 1)
                    show_settings()
                elif k == pygame.K_ESCAPE:
                    state = MENU
                    show_menu()
    
    clock.tick(30)

if not running:
    pygame.quit()
    sys.exit()

###############################################################################
#                        WORLD & MAZE GENERATION
###############################################################################
maze = generate_maze()

# Calculate maze dimensions in pixels
maze_pixel_size = MAZE_SIZE * CELL_SIZE
offset_x = (SCREEN_WIDTH - maze_pixel_size) // 2
offset_y = (SCREEN_HEIGHT - maze_pixel_size) // 2

###############################################################################
#                               PLAYERS
###############################################################################
player1_x = offset_x + CELL_SIZE + CELL_SIZE // 2
player1_y = offset_y + CELL_SIZE + CELL_SIZE // 2
player1_keys = {"w": False, "s": False, "a": False, "d": False}

###############################################################################
#                               MULTIPLAYER
###############################################################################
player2_x = offset_x + CELL_SIZE + CELL_SIZE // 2
player2_y = offset_y + (MAZE_SIZE - 2) * CELL_SIZE + CELL_SIZE // 2
player2_keys = {"up": False, "down": False, "left": False, "right": False}

###############################################################################
#                                ENEMIES
###############################################################################
enemy_count = min(2 + difficulty, 4)
enemy_speed_multiplier = 0.8 + (difficulty * 0.2)

# Find a simple path from start to goal to avoid placing enemies there
def find_simple_path(maze, start_x, start_y, goal_x, goal_y):
    """Find a simple path using BFS to identify critical path cells"""
    queue = deque([(start_x, start_y)])
    visited = {(start_x, start_y)}
    parent = {}
    
    while queue:
        x, y = queue.popleft()
        
        if x == goal_x and y == goal_y:
            # Reconstruct path
            path = []
            current = (goal_x, goal_y)
            while current in parent:
                path.append(current)
                current = parent[current]
            path.append((start_x, start_y))
            return set(path)
        
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nx, ny = x + dx, y + dy
            if (0 <= nx < MAZE_SIZE and 0 <= ny < MAZE_SIZE and 
                maze[ny][nx] == 0 and (nx, ny) not in visited):
                visited.add((nx, ny))
                parent[(nx, ny)] = (x, y)
                queue.append((nx, ny))
    
    return set()  # No path found

# Get critical path cells to avoid
start_x_idx, start_y_idx = 1, 1
goal_x_idx, goal_y_idx = MAZE_SIZE - 2, MAZE_SIZE - 2
critical_path = find_simple_path(maze, start_x_idx, start_y_idx, goal_x_idx, goal_y_idx)

# Expand critical path to include nearby cells (buffer zone)
buffer_zone = set()
for x, y in critical_path:
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            nx, ny = x + dx, y + dy
            if 0 <= nx < MAZE_SIZE and 0 <= ny < MAZE_SIZE:
                buffer_zone.add((nx, ny))

enemies = []
attempts = 0
# Place enemies away from critical path - prefer corners and edges
preferred_zones = [
    # Top-left area
    (1, 1, MAZE_SIZE // 3, MAZE_SIZE // 3),
    # Top-right area  
    (MAZE_SIZE * 2 // 3, 1, MAZE_SIZE - 2, MAZE_SIZE // 3),
    # Bottom-left area
    (1, MAZE_SIZE * 2 // 3, MAZE_SIZE // 3, MAZE_SIZE - 2),
    # Bottom-right area (but not near goal)
    (MAZE_SIZE * 2 // 3, MAZE_SIZE * 2 // 3, MAZE_SIZE - 3, MAZE_SIZE - 3),
]

while len(enemies) < enemy_count and attempts < 200:
    # Try preferred zones first, then random
    if len(enemies) < len(preferred_zones):
        zone = preferred_zones[len(enemies)]
        x_idx = random.randint(zone[0], zone[2])
        y_idx = random.randint(zone[1], zone[3])
    else:
        x_idx = random.randint(2, MAZE_SIZE - 3)
        y_idx = random.randint(2, MAZE_SIZE - 3)
    
    # Check if position is valid and not in critical path
    if (maze[y_idx][x_idx] == 0 and (x_idx, y_idx) not in buffer_zone):
        enemy_x = offset_x + x_idx * CELL_SIZE + CELL_SIZE // 2
        enemy_y = offset_y + y_idx * CELL_SIZE + CELL_SIZE // 2
        enemies.append({
            'x': enemy_x,
            'y': enemy_y,
            'state': 0,  # PATROL
            'patrol_index': 0,
            'patrol_points': [(enemy_x, enemy_y)],
            'last_seen': None,
            'search_timer': 0,
            'speed_multiplier': enemy_speed_multiplier
        })
    attempts += 1

# Add patrol points for enemies - keep them in side areas, away from main path
for enemy in enemies:
    start_x_idx = int((enemy['x'] - offset_x) // CELL_SIZE)
    start_y_idx = int((enemy['y'] - offset_y) // CELL_SIZE)
    
    # Generate patrol points in a pattern around the starting position
    # But avoid the critical path buffer zone
    patrol_attempts = 0
    while len(enemy['patrol_points']) < 4 and patrol_attempts < 150:
        # Try to find nearby open cells that are NOT in the buffer zone
        for radius in range(1, 6):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if dx == 0 and dy == 0:
                        continue
                    x_idx = start_x_idx + dx
                    y_idx = start_y_idx + dy
                    if (1 <= x_idx < MAZE_SIZE - 1 and 1 <= y_idx < MAZE_SIZE - 1 and
                        maze[y_idx][x_idx] == 0 and (x_idx, y_idx) not in buffer_zone):
                        px = offset_x + x_idx * CELL_SIZE + CELL_SIZE // 2
                        py = offset_y + y_idx * CELL_SIZE + CELL_SIZE // 2
                        if (px, py) not in enemy['patrol_points']:
                            enemy['patrol_points'].append((px, py))
                            if len(enemy['patrol_points']) >= 4:
                                break
                if len(enemy['patrol_points']) >= 4:
                    break
            if len(enemy['patrol_points']) >= 4:
                break
        patrol_attempts += 1
        if len(enemy['patrol_points']) >= 4:
            break
    
    # If we couldn't find enough patrol points away from path, use closer ones
    # but still try to avoid the direct critical path
    if len(enemy['patrol_points']) < 3:
        for radius in range(1, 4):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if dx == 0 and dy == 0:
                        continue
                    x_idx = start_x_idx + dx
                    y_idx = start_y_idx + dy
                    if (1 <= x_idx < MAZE_SIZE - 1 and 1 <= y_idx < MAZE_SIZE - 1 and
                        maze[y_idx][x_idx] == 0):
                        px = offset_x + x_idx * CELL_SIZE + CELL_SIZE // 2
                        py = offset_y + y_idx * CELL_SIZE + CELL_SIZE // 2
                        if (px, py) not in enemy['patrol_points']:
                            enemy['patrol_points'].append((px, py))
                            if len(enemy['patrol_points']) >= 3:
                                break
                if len(enemy['patrol_points']) >= 3:
                    break
            if len(enemy['patrol_points']) >= 3:
                break

###############################################################################
#                            TREASURE
###############################################################################
treasures = []
treasure_count = 0

for _ in range(8):
    x = random.randint(1, MAZE_SIZE - 2)
    y = random.randint(1, MAZE_SIZE - 2)
    if maze[y][x] == 0:
        treasures.append({
            'x': offset_x + x * CELL_SIZE + CELL_SIZE // 2,
            'y': offset_y + y * CELL_SIZE + CELL_SIZE // 2,
            'collected': False
        })

###############################################################################
#                              COLLISION
###############################################################################
def check_collision(x, y, radius=PLAYER_SIZE):
    # Check bounds
    if x < offset_x + radius or x > offset_x + maze_pixel_size - radius:
        return True
    if y < offset_y + radius or y > offset_y + maze_pixel_size - radius:
        return True
    
    # Check walls
    cell_x = int((x - offset_x) // CELL_SIZE)
    cell_y = int((y - offset_y) // CELL_SIZE)
    
    if 0 <= cell_x < MAZE_SIZE and 0 <= cell_y < MAZE_SIZE:
        if maze[cell_y][cell_x] == 1:
            return True
    
    # Check adjacent cells for edge collisions
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            nx, ny = cell_x + dx, cell_y + dy
            if 0 <= nx < MAZE_SIZE and 0 <= ny < MAZE_SIZE:
                if maze[ny][nx] == 1:
                    # Check distance to wall
                    wall_x = offset_x + nx * CELL_SIZE
                    wall_y = offset_y + ny * CELL_SIZE
                    dist_x = abs(x - (wall_x + CELL_SIZE // 2))
                    dist_y = abs(y - (wall_y + CELL_SIZE // 2))
                    if dist_x < radius + CELL_SIZE // 2 and dist_y < radius + CELL_SIZE // 2:
                        return True
    
    return False

###############################################################################
#                               GOAL
###############################################################################
goal_x_idx, goal_y_idx = MAZE_SIZE - 2, MAZE_SIZE - 2
if maze[goal_y_idx][goal_x_idx] == 1:
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            nx, ny = goal_x_idx + dx, goal_y_idx + dy
            if 0 <= nx < MAZE_SIZE and 0 <= ny < MAZE_SIZE and maze[ny][nx] == 0:
                goal_x_idx, goal_y_idx = nx, ny
                break
        else:
            continue
        break

goal_x = offset_x + goal_x_idx * CELL_SIZE + CELL_SIZE // 2
goal_y = offset_y + goal_y_idx * CELL_SIZE + CELL_SIZE // 2

start_time = time.time()
end_text = ""

###############################################################################
#                               ENEMY AI
###############################################################################
PATROL = 0
CHASE = 1
SEARCH = 2

def has_line_of_sight(enemy_x, enemy_y, target_x, target_y):
    """Check if enemy has line of sight to target"""
    dx = target_x - enemy_x
    dy = target_y - enemy_y
    dist = math.sqrt(dx*dx + dy*dy)
    
    if dist > 200:  # Max detection range
        return False
    
    steps = int(dist / 5)
    if steps == 0:
        return True
    
    for i in range(steps + 1):
        t = i / steps
        check_x = enemy_x + dx * t
        check_y = enemy_y + dy * t
        
        cell_x = int((check_x - offset_x) // CELL_SIZE)
        cell_y = int((check_y - offset_y) // CELL_SIZE)
        
        if 0 <= cell_x < MAZE_SIZE and 0 <= cell_y < MAZE_SIZE:
            if maze[cell_y][cell_x] == 1:
                return False
    
    return True

def update_enemy(enemy, player_x, player_y):
    speed = ENEMY_SPEED * enemy['speed_multiplier']
    
    if enemy['state'] == PATROL:
        if len(enemy['patrol_points']) == 0:
            # No patrol points, stay in place
            if has_line_of_sight(enemy['x'], enemy['y'], player_x, player_y):
                enemy['state'] = CHASE
            return
        
        target_x, target_y = enemy['patrol_points'][enemy['patrol_index']]
        dx = target_x - enemy['x']
        dy = target_y - enemy['y']
        dist = math.sqrt(dx*dx + dy*dy)
        
        if dist > 8:  # Increased threshold to prevent getting stuck
            move_x = (dx / dist) * speed
            move_y = (dy / dist) * speed
            new_x = enemy['x'] + move_x
            new_y = enemy['y'] + move_y
            
            if not check_collision(new_x, new_y, ENEMY_SIZE):
                enemy['x'] = new_x
                enemy['y'] = new_y
            else:
                # Try moving in X or Y direction separately if blocked
                if not check_collision(new_x, enemy['y'], ENEMY_SIZE):
                    enemy['x'] = new_x
                elif not check_collision(enemy['x'], new_y, ENEMY_SIZE):
                    enemy['y'] = new_y
                else:
                    # Can't move, skip to next patrol point
                    enemy['patrol_index'] = (enemy['patrol_index'] + 1) % len(enemy['patrol_points'])
        else:
            # Reached patrol point, move to next
            enemy['patrol_index'] = (enemy['patrol_index'] + 1) % len(enemy['patrol_points'])
        
        if has_line_of_sight(enemy['x'], enemy['y'], player_x, player_y):
            enemy['state'] = CHASE
    
    elif enemy['state'] == CHASE:
        dx = player_x - enemy['x']
        dy = player_y - enemy['y']
        dist = math.sqrt(dx*dx + dy*dy)
        
        if dist > 0:
            move_x = (dx / dist) * speed * 1.6
            move_y = (dy / dist) * speed * 1.6
            new_x = enemy['x'] + move_x
            new_y = enemy['y'] + move_y
            
            if not check_collision(new_x, new_y, ENEMY_SIZE):
                enemy['x'] = new_x
                enemy['y'] = new_y
            else:
                # Try moving in one direction if blocked
                if not check_collision(new_x, enemy['y'], ENEMY_SIZE):
                    enemy['x'] = new_x
                elif not check_collision(enemy['x'], new_y, ENEMY_SIZE):
                    enemy['y'] = new_y
        
        if has_line_of_sight(enemy['x'], enemy['y'], player_x, player_y):
            enemy['last_seen'] = (player_x, player_y)
        else:
            enemy['state'] = SEARCH
            enemy['search_timer'] = 90
    
    elif enemy['state'] == SEARCH:
        if enemy['last_seen']:
            target_x, target_y = enemy['last_seen']
            dx = target_x - enemy['x']
            dy = target_y - enemy['y']
            dist = math.sqrt(dx*dx + dy*dy)
            
            if dist > 5:
                move_x = (dx / dist) * speed
                move_y = (dy / dist) * speed
                new_x = enemy['x'] + move_x
                new_y = enemy['y'] + move_y
                
                if not check_collision(new_x, new_y, ENEMY_SIZE):
                    enemy['x'] = new_x
                    enemy['y'] = new_y
            else:
                enemy['last_seen'] = None
        
        enemy['search_timer'] -= 1
        if enemy['search_timer'] <= 0:
            enemy['state'] = PATROL
            enemy['patrol_index'] = 0

###############################################################################
#                               MAIN LOOP
###############################################################################
while state == PLAYING and running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_w:
                player1_keys["w"] = True
            elif event.key == pygame.K_s:
                player1_keys["s"] = True
            elif event.key == pygame.K_a:
                player1_keys["a"] = True
            elif event.key == pygame.K_d:
                player1_keys["d"] = True
            
            if enable_multiplayer:
                if event.key == pygame.K_UP:
                    player2_keys["up"] = True
                elif event.key == pygame.K_DOWN:
                    player2_keys["down"] = True
                elif event.key == pygame.K_LEFT:
                    player2_keys["left"] = True
                elif event.key == pygame.K_RIGHT:
                    player2_keys["right"] = True
        
        elif event.type == pygame.KEYUP:
            if event.key == pygame.K_w:
                player1_keys["w"] = False
            elif event.key == pygame.K_s:
                player1_keys["s"] = False
            elif event.key == pygame.K_a:
                player1_keys["a"] = False
            elif event.key == pygame.K_d:
                player1_keys["d"] = False
            
            if enable_multiplayer:
                if event.key == pygame.K_UP:
                    player2_keys["up"] = False
                elif event.key == pygame.K_DOWN:
                    player2_keys["down"] = False
                elif event.key == pygame.K_LEFT:
                    player2_keys["left"] = False
                elif event.key == pygame.K_RIGHT:
                    player2_keys["right"] = False
    
    # Player 1 movement
    move_x, move_y = 0, 0
    if player1_keys["w"]:
        move_y -= PLAYER_SPEED
    if player1_keys["s"]:
        move_y += PLAYER_SPEED
    if player1_keys["a"]:
        move_x -= PLAYER_SPEED
    if player1_keys["d"]:
        move_x += PLAYER_SPEED
    
    if move_x != 0 or move_y != 0:
        new_x = player1_x + move_x
        new_y = player1_y + move_y
        
        if not check_collision(new_x, player1_y):
            player1_x = new_x
        if not check_collision(player1_x, new_y):
            player1_y = new_y
    
    # Player 2 movement (multiplayer)
    if enable_multiplayer:
        move2_x, move2_y = 0, 0
        speed2 = PLAYER_SPEED * 0.8
        if player2_keys["up"]:
            move2_y -= speed2
        if player2_keys["down"]:
            move2_y += speed2
        if player2_keys["left"]:
            move2_x -= speed2
        if player2_keys["right"]:
            move2_x += speed2
        
        if move2_x != 0 or move2_y != 0:
            new2_x = player2_x + move2_x
            new2_y = player2_y + move2_y
            
            if not check_collision(new2_x, player2_y):
                player2_x = new2_x
            if not check_collision(player2_x, new2_y):
                player2_y = new2_y
    
    # Treasure pickup
    for treasure in treasures:
        if not treasure['collected']:
            # Check Player 1
            dx = treasure['x'] - player1_x
            dy = treasure['y'] - player1_y
            if math.sqrt(dx*dx + dy*dy) < PLAYER_SIZE + 10:
                treasure['collected'] = True
                treasure_count += 1
            # Check Player 2 in multiplayer
            elif enable_multiplayer:
                dx = treasure['x'] - player2_x
                dy = treasure['y'] - player2_y
                if math.sqrt(dx*dx + dy*dy) < PLAYER_SIZE + 10:
                    treasure['collected'] = True
                    treasure_count += 1
    
    # Enemy updates
    for enemy in enemies:
        update_enemy(enemy, player1_x, player1_y)
        dx = enemy['x'] - player1_x
        dy = enemy['y'] - player1_y
        if math.sqrt(dx*dx + dy*dy) < PLAYER_SIZE + ENEMY_SIZE:
            state = END
            end_text = "💀 You were caught!"
            break
    
    # Win condition - check both players in multiplayer mode
    player1_at_goal = math.sqrt((goal_x - player1_x)**2 + (goal_y - player1_y)**2) < PLAYER_SIZE + 20
    player2_at_goal = False
    
    if enable_multiplayer:
        player2_at_goal = math.sqrt((goal_x - player2_x)**2 + (goal_y - player2_y)**2) < PLAYER_SIZE + 20
    
    if player1_at_goal or player2_at_goal:
        elapsed = int(time.time() - start_time)
        score = max(0, (500 - elapsed * 2) + (treasure_count * 50))
        winner = "Player 1" if player1_at_goal else "Player 2"
        if enable_multiplayer and (player1_at_goal or player2_at_goal):
            end_text = f"🎉 {winner} escaped!\nScore: {score}\nTreasures: {treasure_count}/8"
        else:
            end_text = f"🎉 You escaped!\nScore: {score}\nTreasures: {treasure_count}/8"
        state = END
    
    # Draw everything
    screen.fill(COLOR_BLACK)
    
    # Draw maze
    for y in range(MAZE_SIZE):
        for x in range(MAZE_SIZE):
            rect_x = offset_x + x * CELL_SIZE
            rect_y = offset_y + y * CELL_SIZE
            if maze[y][x] == 1:
                pygame.draw.rect(screen, COLOR_DARK_GRAY, (rect_x, rect_y, CELL_SIZE, CELL_SIZE))
                pygame.draw.rect(screen, COLOR_GRAY, (rect_x, rect_y, CELL_SIZE, CELL_SIZE), 1)
    
    # Draw goal with pulsing effect
    goal_radius = 20 + int(5 * math.sin(time.time() * 3))
    pygame.draw.circle(screen, COLOR_GREEN, (int(goal_x), int(goal_y)), goal_radius)
    pygame.draw.circle(screen, COLOR_WHITE, (int(goal_x), int(goal_y)), goal_radius, 2)
    # Draw arrow pointing to goal
    dx = goal_x - player1_x
    dy = goal_y - player1_y
    goal_dist = math.sqrt(dx*dx + dy*dy)
    if goal_dist > 50:  # Only show arrow if far from goal
        # Draw mini-map indicator
        indicator_x = SCREEN_WIDTH - 150
        indicator_y = 50
        pygame.draw.circle(screen, COLOR_GREEN, (indicator_x, indicator_y), 8)
        # Draw direction line
        if goal_dist > 0:
            norm_dx = dx / goal_dist
            norm_dy = dy / goal_dist
            end_x = indicator_x + norm_dx * 30
            end_y = indicator_y + norm_dy * 30
            pygame.draw.line(screen, COLOR_GREEN, (indicator_x, indicator_y), (int(end_x), int(end_y)), 2)
    
    # Draw treasures
    for treasure in treasures:
        if not treasure['collected']:
            pygame.draw.circle(screen, COLOR_CYAN, (treasure['x'], treasure['y']), 12)
    
    # Draw enemies
    for enemy in enemies:
        pygame.draw.circle(screen, COLOR_RED, (int(enemy['x']), int(enemy['y'])), ENEMY_SIZE)
        pygame.draw.circle(screen, COLOR_WHITE, (int(enemy['x']), int(enemy['y'])), ENEMY_SIZE, 2)
    
    # Draw players
    pygame.draw.circle(screen, COLOR_WHITE, (int(player1_x), int(player1_y)), PLAYER_SIZE)
    pygame.draw.circle(screen, COLOR_BLACK, (int(player1_x), int(player1_y)), PLAYER_SIZE, 2)
    
    if enable_multiplayer:
        pygame.draw.circle(screen, COLOR_BLUE, (int(player2_x), int(player2_y)), PLAYER_SIZE)
        pygame.draw.circle(screen, COLOR_WHITE, (int(player2_x), int(player2_y)), PLAYER_SIZE, 2)
    
    # Draw UI
    elapsed = int(time.time() - start_time)
    timer_text = font_small.render(f"Time: {elapsed}s | Treasure: {treasure_count}/8", True, COLOR_WHITE)
    screen.blit(timer_text, (10, 10))
    
    # Draw instructions
    instructions = font_small.render("Reach the GREEN circle to win!", True, COLOR_YELLOW)
    screen.blit(instructions, (10, SCREEN_HEIGHT - 30))
    
    pygame.display.flip()
    clock.tick(60)

###############################################################################
#                                END SCREEN
###############################################################################
if running:
    show_end_screen(end_text)
    
    waiting = True
    while waiting and running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    # Restart game by reloading the script
                    pygame.quit()
                    import subprocess
                    subprocess.run([sys.executable, __file__])
                    sys.exit()
                elif event.key == pygame.K_ESCAPE:
                    running = False
        clock.tick(30)

pygame.quit()
sys.exit()
