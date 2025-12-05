import pygame
import math
import sys
import gif_pygame
import time
import numpy as np
import math


# -------------------
# CONFIGURATION
# -------------------
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60

# Robot parameters
ROBOT_RADIUS = 20
ROBOT_SPEED = 2.0
ROTATE_SPEED = 3.0

POINTS = 0

OBSTACLE_DATA = [
    (200, 150, 40),
    (400, 300, 60),
    (600, 450, 30),
]

EXCAVATION_ZONE = [(10, 490), (190, 490), (190, 590), (10, 590)]
DEPOSITION_ZONE = [(610, 10), (790, 10), (790, 90), (610, 90)]

WHITE = (255, 255, 255)
GREY = (120, 120, 120)
BLACK = (0, 0, 0)
RED = (255, 100, 100)
BLUE = (100, 100, 255)
BROWN = (150, 100, 50)

Robot_length = 75
Robot_wheel_width = 6
Robot_base_width = 23

disturbance_map = np.zeros((600, 800), dtype=np.float32)


class Robot:
    def __init__(self, x, y, heading_deg=0):
        self.x = x
        self.y = y
        self.heading = heading_deg
        self.frame_index = 0
        self.frame_timer = 0
        self.frame_interval = 2  # frames between animation updates
        self.frame_interval_2 = 8
        self.points = 0

        # --- Load movement frames ---
        self.move_frames = [
            pygame.image.load(f"robot_move_{i}.png").convert_alpha()
            for i in range(6)
        ]

        # --- Load excavation frames ---
        self.dig_frames = [
            pygame.image.load(f"robot_dig_{i}.png").convert_alpha()
            for i in range(5)
        ]

        # --- Load deposition frames ---
        self.deposit_frames = [
            pygame.image.load(f"deposition_{i}.png").convert_alpha()
            for i in range(3)
        ]

        # --- Load fill sprites (0–5) and overflow sprite ---
        self.fill_sprites = [
            pygame.image.load(f"fill_{i}.png").convert_alpha()
            for i in range(6)
        ]
        self.overflow_sprite = pygame.image.load("overflow.png").convert_alpha()

        # State
        self.current_image = self.move_frames[0]
        self.regolith_mass = 0.0  # 0–5
        self.is_digging = False
        self.is_depositing = False

        # Overlay offsets (relative to robot center, in local coords)
        self.fill_offset = (10, 2)        # tweak to match robot
        self.deposit_offset = (-40, 2)      # separate position for deposit animation

    def update(self, disturbance_map, keys_pressed, roughness, tone_go, tone_spin, tone_dig):
        moving = False
        turning = False
        digging = False
        depositing = False

        if keys_pressed[pygame.K_w] or keys_pressed[pygame.K_s]:
            moving = True
        elif keys_pressed[pygame.K_a] or keys_pressed[pygame.K_d]:
            turning = True
        elif keys_pressed[pygame.K_e]:
            digging = True
        elif keys_pressed[pygame.K_q]:
            depositing = True

        # Save current action states
        self.is_digging = digging
        self.is_depositing = False

        # --- MOVEMENT ---
        if moving and not (turning or digging or depositing):
            direction = 1 if keys_pressed[pygame.K_w] else -1
            rad = math.radians(self.heading)
            self.x += direction * ROBOT_SPEED * math.cos(rad) * roughness
            self.y += direction * ROBOT_SPEED * math.sin(rad) * roughness

            self.frame_timer += 1
            if self.frame_timer >= self.frame_interval:
                self.frame_timer = 0
                self.frame_index = (self.frame_index + 1) % len(self.move_frames)
            self.current_image = self.move_frames[self.frame_index]
            update_track_disturbance(
                disturbance_map,
                self.x, self.y,
                self.heading,
                track_length=Robot_length,
                track_width=Robot_wheel_width,
                track_offset=Robot_base_width
            )
            tone_go.play()

        # --- TURNING ---
        elif turning and not (moving or digging or depositing):
            if keys_pressed[pygame.K_a]:
                self.heading -= ROTATE_SPEED * roughness
            if keys_pressed[pygame.K_d]:
                self.heading += ROTATE_SPEED * roughness
            self.current_image = self.move_frames[0]
            self.frame_timer = 0
            self.frame_index = 0
            tone_spin.play()

        # --- DIGGING ---
        elif digging and not (moving or turning or depositing):
            # Graphics update
            self.frame_timer += 1
            if self.frame_timer >= self.frame_interval_2:
                self.frame_timer = 0
                self.frame_index = (self.frame_index + 1) % len(self.dig_frames)
            self.current_image = self.dig_frames[self.frame_index % len(self.dig_frames)]
            
            x_prev, y_prev = self.x, self.y  # save before movement
            
            
            # Slow movement
            
            direction = 1
            rad = math.radians(self.heading)
            self.x += direction * ROBOT_SPEED * math.cos(rad) * roughness * 0.1
            self.y += direction * ROBOT_SPEED * math.sin(rad) * roughness * 0.1
            
            update_track_disturbance(
                disturbance_map,
                self.x, self.y,
                self.heading,
                track_length=Robot_length,
                track_width=Robot_wheel_width,
                track_offset=Robot_base_width
                
            )            
            
            update_excavation_disturbance(disturbance_map, x_prev, y_prev, self.x, self.y, excavation_width=16)
     
            tone_dig.play()
            # Add to regolith mass
            if self.regolith_mass < 5.0:
                self.regolith_mass = min(5.0, self.regolith_mass + 0.01)
                

        # --- DEPOSITING ---
        elif depositing and not (moving or turning or digging):
            # Subtract from regolith mass
            if self.regolith_mass > 0.0:
                self.regolith_mass = max(0.0, self.regolith_mass - 0.02)
                self.is_depositing = True
                self.frame_timer += 1
                if self.frame_timer >= self.frame_interval_2:
                    self.frame_timer = 0
                    self.frame_index = (self.frame_index + 1) % len(self.deposit_frames)
                self.current_image = self.move_frames[0]  # robot itself doesn't change
                
                if (self.x < 790 and self.x > 610 and self.y > 10 and self.y < 90):
                    self.points += 1
                
            else:
                self.frame_timer += 1
                if self.frame_timer >= self.frame_interval_2:
                    self.frame_timer = 0
                    self.frame_index = (self.frame_index + 1) % len(self.deposit_frames)
                self.current_image = self.move_frames[0]  # robot itself doesn't change
                
            

        # --- IDLE ---
        else:
            self.frame_timer = 0
            self.frame_index = 0
            self.current_image = self.move_frames[0]

        # Clamp position to screen
        self.x = max(ROBOT_RADIUS, min(SCREEN_WIDTH - ROBOT_RADIUS, self.x))
        self.y = max(ROBOT_RADIUS, min(SCREEN_HEIGHT - ROBOT_RADIUS, self.y))

    def draw(self, screen):
        # --- Base robot ---
        rotated_robot = pygame.transform.rotate(self.current_image, -self.heading + 90)
        robot_rect = rotated_robot.get_rect(center=(self.x, self.y))
        screen.blit(rotated_robot, robot_rect)

        # Helper: rotate offset relative to heading
        def rotated_offset(offset):
            dx, dy = offset
            rad = math.radians(self.heading)
            rx = dx * math.cos(rad) - dy * math.sin(rad)
            ry = dx * math.sin(rad) + dy * math.cos(rad)
            return (rx, ry)

        # --- Fill indicator ---
        dx, dy = rotated_offset(self.fill_offset)
        fill_center = (self.x + dx, self.y + dy)
        idx = int(math.floor(self.regolith_mass))
        idx = min(max(idx, 0), 5)
        fill_sprite = self.fill_sprites[idx]
        rotated_fill = pygame.transform.rotate(fill_sprite, -self.heading + 90)
        fill_rect = rotated_fill.get_rect(center=fill_center)
        screen.blit(rotated_fill, fill_rect)

        # --- Overflow indicator (only when full + digging) ---
        if self.regolith_mass >= 5.0 and self.is_digging:
            rotated_overflow = pygame.transform.rotate(self.overflow_sprite, -self.heading + 90)
            overflow_rect = rotated_overflow.get_rect(center=fill_center)
            screen.blit(rotated_overflow, overflow_rect)

        # --- Deposition animation overlay (if depositing) ---
        if self.is_depositing:
            dx, dy = rotated_offset(self.deposit_offset)
            deposit_center = (self.x + dx, self.y + dy)
            deposit_sprite = self.deposit_frames[self.frame_index % len(self.deposit_frames)]
            rotated_deposit = pygame.transform.rotate(deposit_sprite, -self.heading + 90)
            deposit_rect = rotated_deposit.get_rect(center=deposit_center)
            screen.blit(rotated_deposit, deposit_rect)


import random

class Obstacle:
    def __init__(self, x, y, radius):
        self.x = x
        self.y = y
        self.radius = radius

        # Randomly decide obstacle type
        self.type = random.choice(["mound", "crater"])

        # Load and rescale texture
        img = pygame.image.load(f"{self.type}.png").convert_alpha()
        diameter = int(self.radius * 2)
        self.image = pygame.transform.smoothscale(img, (diameter, diameter))

        # Get rect centered on position
        self.rect = self.image.get_rect(center=(self.x, self.y))

    def draw(self, screen):
        screen.blit(self.image, self.rect)



# -------------------
# MAIN LOOP
# -------------------




def update_track_disturbance(disturbance_map, x, y, heading_deg,
                             track_length=40, track_width=6, track_offset=15):
    """
    Increases soil disturbance under the robot's two tracks by 4 (max 20).

    disturbance_map : np.ndarray
        2D float array (height, width) representing soil disturbance.
    x, y : float
        Robot center position (pixels).
    heading_deg : float
        Robot heading (0 = east, 90 = north).
    track_length, track_width, track_offset : float
        Dimensions and lateral offset of tracks (pixels).
    """
    height, width = disturbance_map.shape
    rad = math.radians(heading_deg)

    # Unit vectors (forward and perpendicular)
    ux, uy = math.cos(rad), math.sin(rad)
    px, py = -uy, ux

    half_L = track_length / 2
    half_W = track_width / 2
    disturbance_increment = 0.04

    # Centers of left and right tracks
    centers = [
        (x + px * track_offset, y + py * track_offset),   # left track
        (x - px * track_offset, y - py * track_offset)    # right track
    ]

    for cx, cy in centers:
        # Bounding box around each track to limit calculations
        min_x = int(max(0, cx - abs(ux)*half_L - abs(px)*half_W))
        max_x = int(min(width - 1, cx + abs(ux)*half_L + abs(px)*half_W))
        min_y = int(max(0, cy - abs(uy)*half_L - abs(py)*half_W))
        max_y = int(min(height - 1, cy + abs(uy)*half_L + abs(py)*half_W))

        yy, xx = np.mgrid[min_y:max_y+1, min_x:max_x+1]
        vx = xx - cx
        vy = yy - cy

        # Project pixel positions relative to the track’s center
        proj = vx * ux + vy * uy
        perp = vx * px + vy * py
        mask = (np.abs(proj) <= half_L) & (np.abs(perp) <= half_W)

        # Apply disturbance increase (cap at 20)
        submap = disturbance_map[min_y:max_y+1, min_x:max_x+1]
        submap[mask] = np.minimum(submap[mask] + disturbance_increment, 20.0)


def update_excavation_disturbance(disturbance_map, x_prev, y_prev, x, y, excavation_width=10):
    """
    Updates the disturbance map (numpy array of shape (600, 800))
    for the excavation path between (x_prev, y_prev) and (x, y).

    disturbance_map: np.ndarray of floats, shape (height, width)
    excavation_width: total width of the disturbed path in pixels
    """
    height, width = disturbance_map.shape

    # Convert to vector form
    dx = x - x_prev
    dy = y - y_prev
    dist = math.hypot(dx, dy)

    # Unit direction and perpendicular vectors
    ux = dx / dist
    uy = dy / dist
    px = -uy  # perpendicular vector
    py = ux

    half_w = excavation_width / 2

    # Bounding box to limit computations
    min_x = int(max(0, min(x, x_prev) - half_w))
    max_x = int(min(width - 1, max(x, x_prev) + half_w))
    min_y = int(max(0, min(y, y_prev) - half_w))
    max_y = int(min(height - 1, max(y, y_prev) + half_w))

    # Create coordinate grid within bounding box
    yy, xx = np.mgrid[min_y:max_y+1, min_x:max_x+1]

    # Vector from start point to each pixel center
    vx = xx - x_prev
    vy = yy - y_prev

    # Projection along the motion direction (0 to dist)
    proj = vx * ux + vy * uy

    # Perpendicular distance to path
    perp = np.abs(vx * px + vy * py)

    # Mask for points within the rectangle
    mask = (proj >= 0) & (proj <= dist) & (perp <= half_w)

    # Apply maximum disturbance of 20.0
    disturbance_map[min_y:max_y+1, min_x:max_x+1][mask] = np.maximum(
        disturbance_map[min_y:max_y+1, min_x:max_x+1][mask],
        20.0
    )

    
def disturbance_overlay_surface(disturbance_map):
        """
        Returns a pygame.Surface showing the disturbance map as a semi-transparent black overlay.
        More disturbed areas (value near 20) are more transparent.
        """
        height, width = disturbance_map.shape
    
        # Normalize disturbance to [0, 1]
        alpha = np.clip((disturbance_map / 60.0), 0, 1)
    
        # Convert to 0–255 alpha values (255 = opaque, 0 = transparent)
        alpha_img = (alpha * 255).astype(np.uint8)
    
        # Create an RGBA image (black color with alpha)
        rgba = np.zeros((height, width, 4), dtype=np.uint8)
        rgba[..., 3] = alpha_img  # alpha channel only, RGB already black
    
        # Convert to pygame surface
        surface = pygame.image.frombuffer(rgba.tobytes(), (width, height), "RGBA")
        #print(surface)
        return surface

def check_collisions(robot, obstacles):
    for obs in obstacles:
        dx = robot.x - obs.x
        dy = robot.y - obs.y
        dist = math.hypot(dx, dy)
        if dist < (ROBOT_RADIUS + obs.radius):
            return True
    return False

def generate_obstacles(n):
    obstacles_pre = [Obstacle(random.randint(0, 800), random.randint(0, 600), random.randint(10, 30)) for i in range(n)]
    obstacles = []
    for i in range(len(obstacles_pre)):
        obst = obstacles_pre[i]
        intersects = False

        if ((obst.y > 450 and obst.x < 250) or (obst.y < 150 and obst.x > 550)):
            intersects = True
        for obst_2 in obstacles:
            #print((obst.x - obst_2.x) ** 2 + (obst.y - obst_2.y) ** 2, (obst.radius + obst_2.radius) ** 2)
            if ((obst.x - obst_2.x) ** 2 + (obst.y - obst_2.y) ** 2 < (obst.radius + obst_2.radius) ** 2):
                intersects = True
        if not intersects:
            obstacles.append(obstacles_pre[i])
    return obstacles


def compute_track_disturbance(disturbance_map, x, y, heading_deg,
                              track_length=40, track_width=6, track_offset=15):
    """
    Returns the average disturbance value under the robot's two tracks.

    Parameters
    ----------
    disturbance_map : np.ndarray
        2D float array, (height, width)
    x, y : float
        Robot center position (in pixels)
    heading_deg : float
        Robot heading in degrees (0 = east, 90 = north)
    track_length : float
        Length of each track rectangle (pixels)
    track_width : float
        Width of each track (pixels)
    track_offset : float
        Half-distance between tracks (pixels from center to each track)
    """
    height, width = disturbance_map.shape
    rad = math.radians(heading_deg)

    # Unit direction and perpendicular vectors
    ux, uy = math.cos(rad), math.sin(rad)
    px, py = -uy, ux

    half_L = track_length / 2
    half_W = track_width / 2

    # Center positions of left and right tracks
    centers = [
        (x + px * track_offset, y + py * track_offset),   # left
        (x - px * track_offset, y - py * track_offset)    # right
    ]

    total_sum = 0.0
    total_count = 0

    for cx, cy in centers:
        # Bounding box for the track
        min_x = int(max(0, cx - abs(ux)*half_L - abs(px)*half_W))
        max_x = int(min(width - 1, cx + abs(ux)*half_L + abs(px)*half_W))
        min_y = int(max(0, cy - abs(uy)*half_L - abs(py)*half_W))
        max_y = int(min(height - 1, cy + abs(uy)*half_L + abs(py)*half_W))

        yy, xx = np.mgrid[min_y:max_y+1, min_x:max_x+1]
        vx = xx - cx
        vy = yy - cy

        proj = vx * ux + vy * uy
        perp = vx * px + vy * py

        mask = (np.abs(proj) <= half_L) & (np.abs(perp) <= half_W)
        disturbed_cells = disturbance_map[min_y:max_y+1, min_x:max_x+1][mask]

        if disturbed_cells.size > 0:
            total_sum += disturbed_cells.sum()
            total_count += disturbed_cells.size

    return (total_sum / total_count) if total_count > 0 else 0.0   

def generate_tone(frequency, duration, volume=0.5, sample_rate=44100):
    # Generate time array
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    
    # Generate sine wave
    tone = np.sin(2 * np.pi * frequency * t)
    
    # Apply volume and convert to 16-bit format
    tone = (tone * volume * 32767).astype(np.int16)
    
    # Convert to stereo (2 channels)
    tone = np.column_stack((tone, tone))
    
    # Create Pygame sound object
    return pygame.sndarray.make_sound(tone)

def main():
    nuclear = pygame.image.load("nuclear.png")
    pygame.init()
    pygame.mixer.init()
    pygame.font.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("I am mentally ill")
    clock = pygame.time.Clock()
    
    my_font = pygame.font.SysFont('Arial', 30)

    robot = Robot(72, 542)
    obstacles = generate_obstacles(50)

    running = True
    
    #General Visuals
    
    crane = pygame.transform.scale_by(pygame.image.load("crane.png"), (1.2, 1.2))
    robot_default = pygame.transform.scale_by(pygame.image.load("robot_start.png"), (1.44, 1.44))
    dust_frames = [
        pygame.image.load(f"dust_{i}.png")
        for i in range(15)
    ]    
    
    safe = pygame.image.load("safe.png")
    depo = pygame.image.load("depo.png")
    
    #End of General Visuals
    
    
    #Sound effects
    
    sfx_boom = pygame.mixer.Sound('sfx_boom.mp3')
    sfx_clown = pygame.mixer.Sound('sfx_clown.mp3')
    tone_444hz = generate_tone(443.5, 1.0 / 60)
    tone_344hz = generate_tone(343.5, 1.0 / 60)
    tone_244hz = generate_tone(243.5, 1.0 / 60)
    
    #End of sound effects
    
    disturbance_map = np.zeros((600, 800), dtype=np.float32)
    
    # to skip - 11.5s
    
    
    screen.fill(GREY)
    screen.blit(safe, (10, 490))
    screen.blit(depo, (610, 10))
    for obs in obstacles:
        obs.draw(screen)
        pass
    pygame.display.flip()
    sfx_clown.play()
    for i in range(360):
        clock.tick(FPS)
        screen.fill(GREY)
        screen.blit(safe, (10, 490))
        screen.blit(depo, (610, 10))
        for obs in obstacles:
            obs.draw(screen)
            pass
        screen.blit(robot_default, (-120 + i * 120 / 360, 470))
        screen.blit(crane, (-120 + i * 120 / 360, 470))
        pygame.display.flip()        
    for i in range(15):
        clock.tick(FPS)
        screen.fill(GREY)
        screen.blit(safe, (10, 490))
        screen.blit(depo, (610, 10))
        for obs in obstacles:
            obs.draw(screen)
            pass
        screen.blit(dust_frames[i], (0, 470))
        screen.blit(pygame.transform.scale_by(robot_default, ((1 / (1 + 0.44 * i / 15)), (1 / (1 + 0.44 * i / 15)))), (i * 22 / 15, 470 + 22 * i / 15))
        screen.blit(crane, (0, 470))
        pygame.display.flip()
    for i in range(15):
        clock.tick(FPS)
        screen.fill(GREY)
        screen.blit(safe, (10, 490))
        screen.blit(depo, (610, 10))
        for obs in obstacles:
            obs.draw(screen)
            pass
        screen.blit(pygame.transform.scale_by(robot_default, (1/1.44, 1/1.44)), (22, 492))
        screen.blit(crane, (0 - 120 * (15 / 315) * (i / 15), 470))
        pygame.display.flip()  
    for i in range(300):
        clock.tick(FPS)
        screen.fill(GREY)
        screen.blit(safe, (10, 490))
        screen.blit(depo, (610, 10))        
        for obs in obstacles:
            obs.draw(screen)
            pass
        screen.blit(pygame.transform.scale_by(robot_default, (1/1.44, 1/1.44)), (22, 492))
        screen.blit(crane, (0 - i * 120 / 300 - 120 * (15 / 315), 470))
        pygame.display.flip()  
    
    
    while running:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False


        avg_disturbance = compute_track_disturbance(
            disturbance_map, robot.x, robot.y, robot.heading,
            Robot_length, Robot_wheel_width, Robot_base_width
        )
        keys = pygame.key.get_pressed()
        
        
        
        robot.update(disturbance_map, keys, max(0, 1.0 - min(avg_disturbance / 20.0, 1.0) * 2), tone_444hz, tone_344hz, tone_244hz)
        
    
        # Collision detection
        
        #print(np.sum(disturbance_map))
    
        # --- DRAW ---
        screen.fill(GREY)
        
        overlay = disturbance_overlay_surface(disturbance_map)
        screen.blit(overlay, (0, 0))
        #pygame.display.flip()
        # Zones
        screen.blit(safe, (10, 490))
        screen.blit(depo, (610, 10))
    
        # Obstacles
        for obs in obstacles:
            obs.draw(screen)
            pass

        # Robot
        robot.draw(screen)
        
        screen.blit(my_font.render(f"Points: {robot.points}", True, (255, 50, 50)), (10, 10))
        
        
        if check_collisions(robot, obstacles):
            screen.blit(nuclear, (-200, 0))
            sfx_clown.stop()
            sfx_boom.play()
            pygame.display.flip()
            time.sleep(5)
            
            print("You rov'd your last er")
            running = False
        
        
    
        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
