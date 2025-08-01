
import pygame
import sys
import math
import random
import collections

# --- Constants ---
GRID_SIZE = 1000
TILE_SIZE = 20
VIEWPORT_WIDTH = 800
VIEWPORT_HEIGHT = 600
FPS = 60

# Perlin Noise Constants
NOISE_SCALE = 0.05
NOISE_OCTAVES = 4

# Expansion Logic Constants
DISTANCE_PENALTY_FACTOR = 1.0

# Zombie Logic Constants
ZOMBIE_CAP_FACTOR = 5 # Multiplier for survivability to determine max zombies
ZOMBIE_MOVE_RATE = 1 # Number of zombies that attempt to move per second from a tile
ZOMBIE_LIFESPAN = 5000 # milliseconds
ZOMBIE_TILE_LIFESPAN = 5000 # milliseconds for the tile itself to revert

class Zombie:
    def __init__(self, creation_time):
        self.creation_time = creation_time

# Perlin Noise Implementation (Standard 2D)
P = [
    151,160,137,91,149,16,13,144,107,120,115,17,125,18,19,103,129,167,250,195,
    189,249,166,248,172,247,246,245,244,243,242,241,240,239,238,237,236,235,234,
    233,232,231,230,229,228,227,226,225,224,223,222,221,220,219,218,217,216,215,
    214,213,212,211,210,209,208,207,206,205,204,203,202,201,200,199,198,197,196,
    194,193,192,191,190,188,187,186,185,184,183,182,181,180,179,178,177,176,175,
    174,173,171,170,169,168,165,164,163,162,161,159,158,157,156,155,154,153,152,
    150,148,147,146,145,143,142,141,140,139,138,136,135,134,133,132,131,130,128,
    127,126,124,123,122,121,119,118,117,116,114,113,112,111,110,109,108,106,105,
    104,102,101,100,99,98,97,96,95,94,93,92,90,89,88,87,86,85,84,83,82,81,80,79,
    78,77,76,75,74,73,72,71,70,69,68,67,66,65,64,63,62,61,60,59,58,57,56,55,54,
    53,52,51,50,49,48,47,46,45,44,43,42,41,40,39,38,37,36,35,34,33,32,31,30,29,
    28,27,26,25,24,23,22,21,20,15,14,12,11,10,9,8,7,6,5,4,3,2,1,0
] * 2 # Duplicate for easy indexing

def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)

def _lerp(t, a, b):
    return a + t * (b - a)

def _grad(hash_val, x, y):
    h = hash_val & 15
    if h == 0: return x + y
    if h == 1: return -x + y
    if h == 2: return x - y
    if h == 3: return -x - y
    if h == 4: return x + y
    if h == 5: return -x + y
    if h == 6: return x - y
    if h == 7: return -x - y
    if h == 8: return x + y
    if h == 9: return -x + y
    if h == 10: return x - y
    if h == 11: return -x - y
    if h == 12: return x + y
    if h == 13: return -x + y
    if h == 14: return x - y
    if h == 15: return -x - y
    return 0 # Should not happen

def perlin_noise_2d(x, y, octaves=1, persistence=0.5, scale=0.01):
    total = 0
    max_value = 0
    amplitude = 1
    frequency = scale

    for _ in range(octaves):
        # Find unit grid cell containing point
        X = math.floor(x * frequency) & 255
        Y = math.floor(y * frequency) & 255

        # Relative x, y of point in cell
        xf = x * frequency - math.floor(x * frequency)
        yf = y * frequency - math.floor(y * frequency)

        # Fade curves for x, y
        u = _fade(xf)
        v = _fade(yf)

        # Hash coordinates of the 4 corners
        A = (P[X] + Y) & 255
        AA = P[A] # Top-left
        AB = P[A + 1] # Bottom-left
        B = (P[X + 1] + Y) & 255
        BA = P[B] # Top-right
        BB = P[B + 1] # Bottom-right

        # Add blended results from 4 corners
        total += _lerp(v, _lerp(u, _grad(P[AA], xf, yf), _grad(P[BA], xf - 1, yf)),
                         _lerp(u, _grad(P[AB], xf, yf - 1), _grad(P[BB], xf - 1, yf - 1))) * amplitude
        max_value += amplitude
        amplitude *= persistence
        frequency *= 2

    return total / max_value


COLOR_EMPTY = (200, 200, 200)
COLOR_VILLAGE = (100, 200, 100)
COLOR_GRID = (150, 150, 150)

class Tile:
    def __init__(self, x, y, game_grid):
        self.x = x
        self.y = y
        self.is_village = False
        self.population = 0
        self.is_zombie_tile = False
        self.zombies = []
        self.zombie_tile_creation_time = 0
        # Generate survivability using Perlin noise
        # Add a large offset to coordinates to avoid artifacts around (0,0)
        offset_x = self.x + 10000
        offset_y = self.y + 10000
        noise_val = perlin_noise_2d(offset_x, offset_y, octaves=NOISE_OCTAVES, scale=NOISE_SCALE)
        # Map noise from -1 to 1 to -5 to 5, with increased likelihood of extremes
        self.survivability = int(round(noise_val * 10)) # Further adjusted multiplier for more extremes
        self.survivability = max(-5, min(5, self.survivability)) # Clamp to ensure within range
        self.max_zombies_for_tile = (10 + self.survivability) * ZOMBIE_CAP_FACTOR
        self.houses = 0
        self.game_grid = game_grid
        self.custom_color = None
        self.game_grid = game_grid
        self.game_grid = game_grid

        # Smoothing step: Adjust survivability based on neighbors
        neighbors_coords = [
            (self.x - 1, self.y - 1), (self.x, self.y - 1), (self.x + 1, self.y - 1),
            (self.x - 1, self.y),                         (self.x + 1, self.y),
            (self.x - 1, self.y + 1), (self.x, self.y + 1), (self.x + 1, self.y + 1)
        ]

        for nx, ny in neighbors_coords:
            if (nx, ny) in self.game_grid: # Only consider existing neighbors
                neighbor_tile = self.game_grid[(nx, ny)]
                diff = abs(self.survivability - neighbor_tile.survivability)
                if diff > 3:
                    # Adjust current tile's survivability to be within 3 of the neighbor
                    if self.survivability > neighbor_tile.survivability:
                        self.survivability = neighbor_tile.survivability + 3
                    else:
                        self.survivability = neighbor_tile.survivability - 3
                    self.survivability = max(-5, min(5, self.survivability)) # Re-clamp after adjustment

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((VIEWPORT_WIDTH, VIEWPORT_HEIGHT))
        pygame.display.set_caption("Village Growth Simulator")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 24)

        self.grid = {}  # Using a dictionary for sparse grid
        self.camera_x = (TILE_SIZE / 2) - (VIEWPORT_WIDTH / 2)
        self.camera_y = (TILE_SIZE / 2) - (VIEWPORT_HEIGHT / 2)
        self.zoom = 1.0
        self.last_clicked_tile = None
        self.last_population_update_time = pygame.time.get_ticks()
        self.last_zombie_update_time = pygame.time.get_ticks()

    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                self.handle_input(event)

            self.update()
            self.draw()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit()

    def handle_input(self, event):
        # Handle keyboard for scrolling
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.camera_x -= 10
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.camera_x += 10
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            self.camera_y -= 10
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            self.camera_y += 10

        # Handle mouse for zooming and clicking
        if event.type == pygame.MOUSEWHEEL:
            self.zoom *= 1.1 if event.y > 0 else 0.9
            self.zoom = max(0.5, min(self.zoom, 3.0)) # Clamp zoom level
        
        if event.type == pygame.MOUSEBUTTONDOWN:
            mouse_x, mouse_y = event.pos
            tile_x, tile_y = self.screen_to_grid(mouse_x, mouse_y)
            
            if (tile_x, tile_y) not in self.grid:
                self.grid[(tile_x, tile_y)] = Tile(tile_x, tile_y, self.grid)
            
            clicked_tile = self.grid[(tile_x, tile_y)]

            if event.button == 1: # Left click
                clicked_tile.is_village = True
                clicked_tile.houses += 1
                self.last_clicked_tile = clicked_tile
            elif event.button == 3: # Right click
                clicked_tile.is_zombie_tile = True
                clicked_tile.zombies.append(Zombie(pygame.time.get_ticks()))
                clicked_tile.zombie_tile_creation_time = pygame.time.get_ticks()
                clicked_tile.is_village = False # A tile cannot be both a village and a zombie tile
                # Houses are preserved, population is set to 0
                clicked_tile.population = 0


    def update(self):
        current_time = pygame.time.get_ticks()

        neighbors_delta = [
            (0, -1), (1, 0), (0, 1), (-1, 0),  # Cardinal
            (-1, -1), (1, -1), (-1, 1), (1, 1)  # Diagonal
        ]
        if current_time - self.last_population_update_time >= 1000: # 1000 milliseconds = 1 second
            for coords, tile in self.grid.items():
                if tile.is_village:
                    if tile.houses > 0:
                        tile.population += tile.houses
                    
                    # Apply survivability bonus from houses only if the tile is a village
                    effective_survivability = tile.survivability
                    if tile.is_village:
                        effective_survivability += tile.houses # Each house adds to survivability

                    # New house creation chance
                    population_without_house_support = tile.population - (tile.houses * 5)
                    if population_without_house_support > 0:
                        chance_to_create_house = (population_without_house_support // 5) * 2 # 2% per 5 population
                        chance_to_create_house = min(100, chance_to_create_house) # Cap at 100%

                        if random.randint(1, 100) <= chance_to_create_house:
                            tile.houses += 1

            self.last_population_update_time = current_time

        if current_time - self.last_zombie_update_time >= 1000: # 1000 milliseconds = 1 second
            zombie_tiles_to_process = [coords for coords, tile in self.grid.items() if tile.is_zombie_tile]
            for coords in zombie_tiles_to_process:
                zombie_tile = self.grid[coords]
                
                # Remove expired zombies
                zombie_tile.zombies = [z for z in zombie_tile.zombies if current_time - z.creation_time < ZOMBIE_LIFESPAN]

                if len(zombie_tile.zombies) > 0:
                    # --- Infection Phase ---
                    # Store zombies_on_this_tile_for_infection to avoid issues with movement reducing it
                    zombies_on_this_tile_for_infection = len(zombie_tile.zombies)
                    for dx, dy in neighbors_delta:
                        neighbor_coords = (coords[0] + dx, coords[1] + dy)
                        if neighbor_coords in self.grid:
                            neighbor_tile = self.grid[neighbor_coords]
                            if neighbor_tile.is_village and neighbor_tile.population > 0:
                                # Calculate population lost based on number of zombies on the infecting tile
                                population_lost = min(neighbor_tile.population, zombies_on_this_tile_for_infection)
                                
                                neighbor_tile.population -= population_lost
                                
                                # Add new zombies to the infecting tile, capping at max_zombies_for_tile
                                for _ in range(population_lost):
                                    if len(zombie_tile.zombies) < zombie_tile.max_zombies_for_tile:
                                        zombie_tile.zombies.append(Zombie(current_time))

                                if neighbor_tile.population == 0:
                                    neighbor_tile.is_village = False
                                    # Houses are preserved
                                    neighbor_tile.is_zombie_tile = True # Convert to zombie tile
                                    neighbor_tile.zombie_tile_creation_time = current_time # Set creation time for new zombie tile

                    # --- Movement Phase ---
                    # Find closest village tile (for movement target)
                    closest_village_tile = None
                    min_dist = float('inf')
                    for v_coords, v_tile in self.grid.items():
                        if v_tile.is_village and v_tile.population > 0:
                            dist = math.sqrt((v_coords[0] - coords[0])**2 + (v_coords[1] - coords[1])**2)
                            if dist < min_dist:
                                min_dist = dist
                                closest_village_tile = v_tile
                    
                    if closest_village_tile:
                        # Move one zombie towards the closest village
                        best_move_tile = None
                        best_move_dist = float('inf')
                        for dx, dy in neighbors_delta:
                            new_coords = (coords[0] + dx, coords[1] + dy)
                            if new_coords not in self.grid:
                                self.grid[new_coords] = Tile(new_coords[0], new_coords[1], self.grid)
                            neighbor_tile = self.grid[new_coords]
                            
                            dist_to_village = math.sqrt((closest_village_tile.x - neighbor_tile.x)**2 + (closest_village_tile.y - neighbor_tile.y)**2)
                            if dist_to_village < best_move_dist:
                                best_move_dist = dist_to_village
                                best_move_tile = neighbor_tile
                        
                        if best_move_tile and best_move_tile != zombie_tile: # Ensure it's a valid move and not staying put
                            # Determine how many zombies to move
                            num_zombies_to_move = min(len(zombie_tile.zombies), ZOMBIE_MOVE_RATE)

                            # Only move if there are zombies left to move after infection
                            if num_zombies_to_move > 0: # Check if there's a zombie to move
                                for _ in range(num_zombies_to_move):
                                    if len(best_move_tile.zombies) < best_move_tile.max_zombies_for_tile:
                                        moved_zombie = zombie_tile.zombies.pop(0) # Move the oldest zombie
                                        best_move_tile.zombies.append(moved_zombie)

                                # If the target tile was not a village and not already a zombie tile, convert it to a zombie tile
                                if not best_move_tile.is_village and not best_move_tile.is_zombie_tile:
                                    best_move_tile.is_zombie_tile = True
                                    best_move_tile.zombie_tile_creation_time = current_time # Set creation time for new zombie tile
                                    best_move_tile.is_village = False # Cannot be both
                                    best_move_tile.population = 0 # No population on a newly zombified empty tile
                else: # No zombies left on this tile, check for tile lifespan
                    if current_time - zombie_tile.zombie_tile_creation_time >= ZOMBIE_TILE_LIFESPAN:
                        zombie_tile.is_zombie_tile = False
                        zombie_tile.is_village = False # Revert to empty tile
                        zombie_tile.population = 0
                        # Houses are preserved
                        zombie_tile.zombie_tile_creation_time = 0 # Reset

            self.last_zombie_update_time = current_time

            

        # Village growth logic
        overflowing_tiles = [
            coords for coords, tile in self.grid.items()
            if tile.is_village and tile.population > (10 + tile.survivability)
        ]

        processed_this_frame = set()
        max_tiles_to_process_per_frame = 50 # Limit processing to 50 tiles per frame
        tiles_processed_this_frame = 0

        while overflowing_tiles and tiles_processed_this_frame < max_tiles_to_process_per_frame:
            coords = overflowing_tiles.pop(0)

            if coords in processed_this_frame:
                continue

            tile = self.grid.get(coords)
            max_pop_for_tile = (10 + tile.survivability)
            if not tile or tile.population <= max_pop_for_tile:
                # If tile is no longer maxed out, remove custom color
                if tile.custom_color is not None:
                    tile.custom_color = None
                continue

            # If tile reaches max population, set a random bright color
            if tile.custom_color is None:
                tile.custom_color = (random.randint(100, 255), random.randint(100, 255), random.randint(100, 255))

            

            overflow = tile.population - max_pop_for_tile
            tile.population = max_pop_for_tile
            processed_this_frame.add(coords)
            tiles_processed_this_frame += 1

            # Distribute overflow to neighbors (all 8 directions)
            neighbors_delta = [
                (0, -1), (1, 0), (0, 1), (-1, 0),  # Cardinal
                (-1, -1), (1, -1), (-1, 1), (1, 1)  # Diagonal
            ]
            
            # Calculate priority for each neighbor and sort them
            prioritized_neighbors = []
            for dx, dy in neighbors_delta:
                new_coords = (tile.x + dx, tile.y + dy)
                if new_coords not in self.grid:
                    self.grid[new_coords] = Tile(new_coords[0], new_coords[1], self.grid)
                neighbor_tile = self.grid[new_coords]
                
                # Calculate priority: survivability - current population
                priority = neighbor_tile.survivability - neighbor_tile.population
                prioritized_neighbors.append((priority, new_coords, neighbor_tile))
            
            # Sort neighbors by priority (descending)
            prioritized_neighbors.sort(key=lambda x: x[0], reverse=True)

            # Distribute the overflow population point by point to the neighbors in priority order
            for _ in range(overflow):
                target_neighbor = self.find_best_target_tile(coords, max_distance=3)

                if target_neighbor is None:
                    # No suitable neighbor found, break out of loop
                    break

                target_neighbor.is_village = True
                target_neighbor.population += 1

                # If the target was a zombie tile and now has population, convert it to a village tile
                if target_neighbor.is_zombie_tile and target_neighbor.population > 0:
                    target_neighbor.is_zombie_tile = False
                    target_neighbor.zombies = [] # Ensure no zombies remain
                    target_neighbor.is_village = True
                    target_neighbor.custom_color = None # Reset custom color when converting from zombie to village

                if target_neighbor.population > (10 + target_neighbor.survivability) and (target_neighbor.x, target_neighbor.y) not in overflowing_tiles:
                    overflowing_tiles.append((target_neighbor.x, target_neighbor.y))


    def draw(self):
        self.screen.fill((0, 0, 0))
        
        scaled_tile_size = TILE_SIZE * self.zoom

        for x in range(int(self.camera_x // scaled_tile_size), int((self.camera_x + VIEWPORT_WIDTH) // scaled_tile_size) + 1):
            for y in range(int(self.camera_y // scaled_tile_size), int((self.camera_y + VIEWPORT_HEIGHT) // scaled_tile_size) + 1):
                tile_coords = self.grid_to_screen(x, y)
                
                rect = pygame.Rect(tile_coords[0], tile_coords[1], scaled_tile_size, scaled_tile_size)
                
                if (x,y) not in self.grid:
                    self.grid[(x,y)] = Tile(x,y, self.grid) # Create tile and assign survivability once

                current_tile = self.grid[(x,y)]

                # Get population and survivability (accessible to all tile types)
                pop = current_tile.population
                survivability = current_tile.survivability

                # Define base item size and spacing based on zoom (accessible to both village and zombie tiles)
                pop_item_size = max(1, int(scaled_tile_size * 0.08))
                house_item_size = pop_item_size * 2 # Houses are twice as large

                # Center of the tile for drawing items
                center_x, center_y = rect.centerx, rect.centery

                if current_tile.is_village:
                    # Color based on population and survivability
                    if current_tile.custom_color:
                        base_color = current_tile.custom_color
                    else:
                        base_color = self._get_survivability_color(survivability, "village")
                    pygame.draw.rect(self.screen, base_color, rect) # Draw tile background

                    # Calculate house positions
                    house_positions = []
                    if current_tile.houses == 1:
                        house_positions.append((0, 0))
                    elif current_tile.houses == 2:
                        offset = house_item_size * 0.6 # Adjust this offset for desired spacing
                        house_positions.append((-offset, 0))
                        house_positions.append((offset, 0))
                    elif current_tile.houses == 3:
                        offset = house_item_size * 0.7
                        house_positions.append((0, -offset))
                        house_positions.append((-offset * 0.866, offset * 0.5)) # Approx cos(30), sin(30)
                        house_positions.append((offset * 0.866, offset * 0.5))
                    elif current_tile.houses == 4:
                        offset = house_item_size * 0.5
                        house_positions.append((-offset, -offset))
                        house_positions.append((offset, -offset))
                        house_positions.append((-offset, offset))
                        house_positions.append((offset, offset))
                    else: # current_tile.houses > 4, use spiral
                        spiral_offset_x, spiral_offset_y = 0.0, 0.0
                        spiral_dx_dir = [1, 0, -1, 0] # Right, Down, Left, Up
                        spiral_dy_dir = [0, 1, 0, -1]
                        spiral_direction = 0
                        spiral_steps_in_current_segment = 0
                        spiral_segment_length = 1
                        spiral_turns = 0
                        spiral_step = house_item_size + pop_item_size * 0.5 # Generous spacing for houses

                        for i in range(current_tile.houses):
                            if i > 0:
                                spiral_offset_x += spiral_dx_dir[spiral_direction] * spiral_step
                                spiral_offset_y += spiral_dy_dir[spiral_direction] * spiral_step
                                spiral_steps_in_current_segment += 1
                                if spiral_steps_in_current_segment == spiral_segment_length:
                                    spiral_steps_in_current_segment = 0
                                    spiral_direction = (spiral_direction + 1) % 4
                                    spiral_turns += 1
                                    if spiral_turns % 2 == 0:
                                        spiral_segment_length += 1
                            house_positions.append((spiral_offset_x, spiral_offset_y))

                    # --- Draw Houses ---
                    max_house_offset = 0.0 # To determine where population circles start
                    for offset_x, offset_y in house_positions:
                        display_x = center_x + offset_x
                        display_y = center_y + offset_y

                        # Draw a simple house shape
                        house_base_height = house_item_size * 0.6
                        house_roof_height = house_item_size * 0.4
                        house_width = house_item_size
                        house_base_rect = pygame.Rect(display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2, house_width, house_base_height)
                        pygame.draw.rect(self.screen, (255, 255, 255), house_base_rect)
                        roof_points = [
                            (display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                            (display_x + house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                            (display_x, display_y - house_base_height / 2 - house_roof_height / 2)
                        ]
                        pygame.draw.polygon(self.screen, (255, 255, 255), roof_points)

                        # Update max_house_offset
                        max_house_offset = max(max_house_offset, math.sqrt(offset_x**2 + offset_y**2) + house_item_size / 2)

                    # --- Draw Population (Concentric Circles) ---
                    pop_spacing = pop_item_size * 1.5 # Spacing between population dots
                    current_radius = max_house_offset + pop_spacing # Start population circles outside houses
                    current_angle = 0.0
                    
                    remaining_pop = pop
                    while remaining_pop > 0:
                        circumference = 2 * math.pi * current_radius
                        max_items_on_current_circle = max(1, int(circumference / pop_spacing)) # Ensure at least 1 item
                        
                        items_to_draw_on_this_circle = min(remaining_pop, max_items_on_current_circle)
                        
                        for i in range(items_to_draw_on_this_circle):
                            angle_increment = (2 * math.pi) / items_to_draw_on_this_circle
                            display_x = center_x + current_radius * math.cos(current_angle)
                            display_y = center_y + current_radius * math.sin(current_angle)

                            pop_rect = pygame.Rect(display_x - pop_item_size / 2, display_y - pop_item_size / 2, pop_item_size, pop_item_size)
                            pygame.draw.rect(self.screen, (0, 0, 0), pop_rect) # Black

                            current_angle += angle_increment
                            remaining_pop -= 1
                        
                        current_radius += pop_spacing # Move to the next circle
                        current_angle = 0.0 # Reset angle for the new circle

                elif current_tile.is_zombie_tile:
                    # Color based on survivability for zombie tiles
                    survivability = current_tile.survivability
                    base_color = self._get_survivability_color(survivability, "zombie")
                    pygame.draw.rect(self.screen, base_color, rect) # Draw tile background

                    # Draw houses if they exist on this zombie tile
                    if current_tile.houses > 0:
                        # Recalculate house positions (same logic as village tiles)
                        house_positions = []
                        if current_tile.houses == 1:
                            house_positions.append((0, 0))
                        elif current_tile.houses == 2:
                            offset = house_item_size * 0.6
                            house_positions.append((-offset, 0))
                            house_positions.append((offset, 0))
                        elif current_tile.houses == 3:
                            offset = house_item_size * 0.7
                            house_positions.append((0, -offset))
                            house_positions.append((-offset * 0.866, offset * 0.5))
                            house_positions.append((offset * 0.866, offset * 0.5))
                        elif current_tile.houses == 4:
                            offset = house_item_size * 0.5
                            house_positions.append((-offset, -offset))
                            house_positions.append((offset, -offset))
                            house_positions.append((-offset, offset))
                            house_positions.append((offset, offset))
                        else: # current_tile.houses > 4, use spiral
                            spiral_offset_x, spiral_offset_y = 0.0, 0.0
                            spiral_dx_dir = [1, 0, -1, 0]
                            spiral_dy_dir = [0, 1, 0, -1]
                            spiral_direction = 0
                            spiral_steps_in_current_segment = 0
                            spiral_segment_length = 1
                            spiral_turns = 0
                            spiral_step = house_item_size + pop_item_size * 0.5

                            for i in range(current_tile.houses):
                                if i > 0:
                                    spiral_offset_x += spiral_dx_dir[spiral_direction] * spiral_step
                                    spiral_offset_y += spiral_dy_dir[spiral_direction] * spiral_step
                                    spiral_steps_in_current_segment += 1
                                    if spiral_steps_in_current_segment == spiral_segment_length:
                                        spiral_steps_in_current_segment = 0
                                        spiral_direction = (spiral_direction + 1) % 4
                                        spiral_turns += 1
                                        if spiral_turns % 2 == 0:
                                            spiral_segment_length += 1
                                house_positions.append((spiral_offset_x, spiral_offset_y))

                        for offset_x, offset_y in house_positions:
                            display_x = center_x + offset_x
                            display_y = center_y + offset_y

                            house_base_height = house_item_size * 0.6
                            house_roof_height = house_item_size * 0.4
                            house_width = house_item_size
                            house_base_rect = pygame.Rect(display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2, house_width, house_base_height)
                            pygame.draw.rect(self.screen, (255, 255, 255), house_base_rect)
                            roof_points = [
                                (display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                                (display_x + house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                                (display_x, display_y - house_base_height / 2 - house_roof_height / 2)
                            ]
                            pygame.draw.polygon(self.screen, (255, 255, 255), roof_points)

                    # Define base item size for zombies
                    zombie_item_size = max(1, int(scaled_tile_size * 0.08))

                    # Center of the tile for drawing items
                    center_x, center_y = rect.centerx, rect.centery

                    # Draw zombies in concentric circles
                    zombie_spacing = zombie_item_size * 1.5 # Spacing between zombie dots
                    current_radius = zombie_spacing # Start from center
                    current_angle = 0.0
                    
                    remaining_zombies = len(current_tile.zombies)
                    while remaining_zombies > 0:
                        circumference = 2 * math.pi * current_radius
                        max_items_on_current_circle = max(1, int(circumference / zombie_spacing)) # Ensure at least 1 item
                        
                        items_to_draw_on_this_circle = min(remaining_zombies, max_items_on_current_circle)
                        
                        for i in range(items_to_draw_on_this_circle):
                            angle_increment = (2 * math.pi) / items_to_draw_on_this_circle
                            display_x = center_x + current_radius * math.cos(current_angle)
                            display_y = center_y + current_radius * math.sin(current_angle)

                            zombie_rect = pygame.Rect(display_x - zombie_item_size / 2, display_y - zombie_item_size / 2, zombie_item_size, zombie_item_size)
                            pygame.draw.rect(self.screen, (0, 255, 0), zombie_rect) # Green

                            current_angle += angle_increment
                            remaining_zombies -= 1
                        
                        current_radius += zombie_spacing # Move to the next circle
                        current_angle = 0.0 # Reset angle for the new circle

                else: # Empty tile
                    base_color = self._get_survivability_color(survivability, "empty")
                    pygame.draw.rect(self.screen, base_color, rect)

                # --- Draw Houses (always, if they exist) ---
                if current_tile.houses > 0:
                    # Recalculate house positions (same logic as village tiles)
                    house_positions = []
                    if current_tile.houses == 1:
                        house_positions.append((0, 0))
                    elif current_tile.houses == 2:
                        offset = house_item_size * 0.6
                        house_positions.append((-offset, 0))
                        house_positions.append((offset, 0))
                    elif current_tile.houses == 3:
                        offset = house_item_size * 0.7
                        house_positions.append((0, -offset))
                        house_positions.append((-offset * 0.866, offset * 0.5))
                        house_positions.append((offset * 0.866, offset * 0.5))
                    elif current_tile.houses == 4:
                        offset = house_item_size * 0.5
                        house_positions.append((-offset, -offset))
                        house_positions.append((offset, -offset))
                        house_positions.append((-offset, offset))
                        house_positions.append((offset, offset))
                    else: # current_tile.houses > 4, use spiral
                        spiral_offset_x, spiral_offset_y = 0.0, 0.0
                        spiral_dx_dir = [1, 0, -1, 0]
                        spiral_dy_dir = [0, 1, 0, -1]
                        spiral_direction = 0
                        spiral_steps_in_current_segment = 0
                        spiral_segment_length = 1
                        spiral_turns = 0
                        spiral_step = house_item_size + pop_item_size * 0.5

                        for i in range(current_tile.houses):
                            if i > 0:
                                spiral_offset_x += spiral_dx_dir[spiral_direction] * spiral_step
                                spiral_offset_y += spiral_dy_dir[spiral_direction] * spiral_step
                                spiral_steps_in_current_segment += 1
                                if spiral_steps_in_current_segment == spiral_segment_length:
                                    spiral_steps_in_current_segment = 0
                                    spiral_direction = (spiral_direction + 1) % 4
                                    spiral_turns += 1
                                    if spiral_turns % 2 == 0:
                                        spiral_segment_length += 1
                                house_positions.append((spiral_offset_x, spiral_offset_y))

                    for offset_x, offset_y in house_positions:
                        display_x = center_x + offset_x
                        display_y = center_y + offset_y

                        house_base_height = house_item_size * 0.6
                        house_roof_height = house_item_size * 0.4
                        house_width = house_item_size
                        house_base_rect = pygame.Rect(display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2, house_width, house_base_height)
                        pygame.draw.rect(self.screen, (255, 255, 255), house_base_rect)
                        roof_points = [
                            (display_x - house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                            (display_x + house_width / 2, display_y - house_base_height / 2 + house_roof_height / 2),
                            (display_x, display_y - house_base_height / 2 - house_roof_height / 2)
                        ]
                        pygame.draw.polygon(self.screen, (255, 255, 255), roof_points)

                pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)

        if self.last_clicked_tile:
            outline_x, outline_y = self.grid_to_screen(self.last_clicked_tile.x, self.last_clicked_tile.y)
            outline_rect = pygame.Rect(outline_x, outline_y, scaled_tile_size, scaled_tile_size)
            pygame.draw.rect(self.screen, (255, 255, 0), outline_rect, 3) # Yellow outline, 3 pixels thick

        pygame.display.flip()

    def screen_to_grid(self, screen_x, screen_y):
        scaled_tile_size = TILE_SIZE * self.zoom
        grid_x = math.floor((screen_x + self.camera_x) / scaled_tile_size)
        grid_y = math.floor((screen_y + self.camera_y) / scaled_tile_size)
        return grid_x, grid_y

    def grid_to_screen(self, grid_x, grid_y):
        scaled_tile_size = TILE_SIZE * self.zoom
        screen_x = grid_x * scaled_tile_size - self.camera_x
        screen_y = grid_y * scaled_tile_size - self.camera_y
        return screen_x, screen_y


    def _get_survivability_color(self, survivability_value, tile_type):
        # Normalize survivability from -5 to 5 to a 0-1 range
        normalized_survivability = (survivability_value + 5) / 10.0

        if tile_type == "village":
            start_color = (100, 100, 50)  # Darker, sickly green for -5
            mid_color = (100, 200, 100)   # Original village color for 0
            end_color = (150, 255, 150)   # Vibrant green for 5

            if normalized_survivability <= 0.5: # From -5 to 0
                t = normalized_survivability * 2
                r = int(start_color[0] + (mid_color[0] - start_color[0]) * t)
                g = int(start_color[1] + (mid_color[1] - start_color[1]) * t)
                b = int(start_color[2] + (mid_color[2] - start_color[2]) * t)
            else: # From 0 to 5
                t = (normalized_survivability - 0.5) * 2
                r = int(mid_color[0] + (end_color[0] - mid_color[0]) * t)
                g = int(mid_color[1] + (end_color[1] - mid_color[1]) * t)
                b = int(mid_color[2] + (end_color[2] - mid_color[2]) * t)
        elif tile_type == "zombie":
            start_color = (50, 0, 50)  # Very dark purple for -5
            mid_color = (100, 0, 100)   # Dark purple for 0
            end_color = (150, 0, 150)   # Slightly less dark purple for 5

            if normalized_survivability <= 0.5: # From -5 to 0
                t = normalized_survivability * 2
                r = int(start_color[0] + (mid_color[0] - start_color[0]) * t)
                g = int(start_color[1] + (mid_color[1] - start_color[1]) * t)
                b = int(start_color[2] + (mid_color[2] - start_color[2]) * t)
            else: # From 0 to 5
                t = (normalized_survivability - 0.5) * 2
                r = int(mid_color[0] + (end_color[0] - mid_color[0]) * t)
                g = int(mid_color[1] + (end_color[1] - mid_color[1]) * t)
                b = int(mid_color[2] + (end_color[2] - mid_color[2]) * t)
        else: # Empty tile
            # Define the four color points for non-village tiles
            color_neg5 = (139, 0, 0)     # Dark red for -5
            color_neg3 = (80, 80, 80)    # Dark grey for -3
            color_pos3 = (220, 220, 220) # Light grey for 3
            color_pos5 = (150, 255, 150) # Light green for 5

            if normalized_survivability <= 0.2: # From -5 to -3 (normalized 0.0 to 0.2)
                t = normalized_survivability / 0.2 # Scale 0-0.2 to 0-1
                start_c, end_c = color_neg5, color_neg3
            elif normalized_survivability <= 0.8: # From -3 to 3 (normalized 0.2 to 0.8)
                t = (normalized_survivability - 0.2) / 0.6 # Scale 0.2-0.8 to 0-1
                start_c, end_c = color_neg3, color_pos3
            else: # From 3 to 5 (normalized 0.8 to 1.0)
                t = (normalized_survivability - 0.8) / 0.2 # Scale 0.8-1.0 to 0-1
                start_c, end_c = color_pos3, color_pos5

            r = int(start_c[0] + (end_c[0] - start_c[0]) * t)
            g = int(start_c[1] + (end_c[1] - start_c[1]) * t)
            b = int(start_c[2] + (end_c[2] - start_c[2]) * t)

        return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


    def find_best_target_tile(self, start_coords, max_distance):
        queue = collections.deque([(start_coords, 0)])  # (coords, distance)
        visited = {start_coords}
        
        all_candidates = [] # Store all valid candidates with their scores

        while queue:
            current_coords, dist = queue.popleft()

            if dist > max_distance: # Stop if beyond max_distance
                continue

            # Check neighbors (all 8 directions)
            neighbors_delta = [
                (0, -1), (1, 0), (0, 1), (-1, 0),  # Cardinal
                (-1, -1), (1, -1), (-1, 1), (1, 1)  # Diagonal
            ]

            for dx, dy in neighbors_delta:
                neighbor_coords = (current_coords[0] + dx, current_coords[1] + dy)

                if neighbor_coords not in visited:
                    visited.add(neighbor_coords)
                    
                    if neighbor_coords not in self.grid:
                        self.grid[neighbor_coords] = Tile(neighbor_coords[0], neighbor_coords[1], self.grid)
                    neighbor_tile = self.grid[neighbor_coords]

                    # Determine if the neighbor is a valid candidate for population expansion
                    is_valid_candidate = False
                    score = -float('inf') # Initialize with a very low score

                    if neighbor_tile.is_village:
                        if neighbor_tile.population < (10 + neighbor_tile.survivability):
                            is_valid_candidate = True
                            score = (neighbor_tile.survivability - neighbor_tile.population) - (DISTANCE_PENALTY_FACTOR * (dist + 1))
                    elif not neighbor_tile.is_zombie_tile: # Empty tile
                        is_valid_candidate = True
                        score = (neighbor_tile.survivability - neighbor_tile.population) - (DISTANCE_PENALTY_FACTOR * (dist + 1)) # Population is 0 for empty tiles
                    elif neighbor_tile.is_zombie_tile and len(neighbor_tile.zombies) == 0: # Empty zombie tile
                        is_valid_candidate = True
                        score = (neighbor_tile.survivability - neighbor_tile.population) - (DISTANCE_PENALTY_FACTOR * (dist + 1))

                    if is_valid_candidate:
                        all_candidates.append((score, neighbor_tile))
                    
                    queue.append((neighbor_coords, dist + 1))
        
        if all_candidates:
            # Sort by score (descending)
            all_candidates.sort(key=lambda x: x[0], reverse=True)
            return all_candidates[0][1] # Return the best tile object
        return None


if __name__ == "__main__":
    game = Game()
    game.run()
