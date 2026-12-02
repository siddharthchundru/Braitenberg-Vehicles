"""
Braitenberg Vehicle 4: Values and Special Tastes (threshold version, closest to 4b).

Same four-sensor body and world as Vehicle 3c, but each connection passes its
input through a non-monotonic step function instead of a linear one:
  below 0.2   -> no effect
  0.2 - 0.6   -> +4 (excite)
  0.6 - 0.85  -> -3 (inhibit)
  0.85 and up -> +12 (overdrive)
The abrupt switches between regimes are what make the motion look like it is
"deciding" things.

Note: all four modalities use the same response function, so only the wiring
differs between them. Organic and light (uncrossed) behave identically, as do
oxygen and temperature (crossed), apart from their sensor positions and the
size and strength of their sources.

Controls: R = reset vehicle.
"""
import pygame
import math
import random

# --- Simulation ---
WIDTH, HEIGHT = 1200, 900
FPS = 60

# --- Body ---
WHEEL_BASE = 20
SENSOR_DIST = 20
SENSOR_FAN_ANGLE = 0.40 # angular spacing between successive sensor pairs (radians)
FRICTION = 0.35         # threshold subtracted from each motor command

# --- Motors ---
MAX_SPEED = 10.0
BASE_SPEED = 2.0        # slow wander when unstimulated

# NOISE
WHEEL_NOISE_SIGMA = 0.3 

class StimulusPoint:
    def __init__(self, x, y, radius, color, properties, is_solid=False):
        self.pos = pygame.Vector2(x, y)
        self.radius = radius
        self.color = color
        self.is_solid = is_solid  # visual only: draws a bright core

        self.organic = properties.get('organic', 0)
        self.temp    = properties.get('temp', 0)
        self.oxygen  = properties.get('oxygen', 0)
        self.light   = properties.get('light', 0)
        
        self.peak_strength = max(self.organic, self.temp, self.oxygen, self.light)

    def get_intensity_at(self, sensor_pos):
        dist = self.pos.distance_to(sensor_pos)
        if dist > self.radius: return 0.0
        normalized_dist = dist / self.radius
        # Quadratic falloff: 1 at the centre, 0 at the edge of the radius
        return (1.0 - normalized_dist) ** 2

def calculate_motor_speed_v4(sensor_value):
    """
    Vehicle 4 connection: non-monotonic, threshold-based response.
    Returns the amount added to (or subtracted from) the motor command.
    """
    if sensor_value < 0.2:          # below threshold: ignored
        return 0.0
    elif sensor_value < 0.6:        # first band: excitation
        return 4.0
    elif sensor_value < 0.85:       # second band: inhibition
        return -3.0
    else:                           # strongest stimulus: overdrive
        return 12.0

class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.angle = random.uniform(0, math.tau)
        self.v_l = 0
        self.v_r = 0
        self.num_pairs = 4

    def get_sensor_positions(self):
        l_pos_list = []
        r_pos_list = []
        start_angle = 0.6
        for i in range(self.num_pairs):
            current_angle = start_angle + (i * SENSOR_FAN_ANGLE)
            l_vec = pygame.Vector2(SENSOR_DIST + (i*5), 0).rotate_rad(self.angle - current_angle)
            r_vec = pygame.Vector2(SENSOR_DIST + (i*5), 0).rotate_rad(self.angle + current_angle)
            l_pos_list.append(self.pos + l_vec)
            r_pos_list.append(self.pos + r_vec)
        return l_pos_list, r_pos_list

    def update(self, stimuli):
        l_sens, r_sens = self.get_sensor_positions()
        l_raw = [0.0] * 4 # 0:Org, 1:Oxy, 2:Light, 3:Temp
        r_raw = [0.0] * 4

        # --- 1. SENSE ---
        for s in stimuli:
            if s.pos.distance_squared_to(self.pos) > (s.radius + 50)**2: continue
            for i in range(4):
                intensity_l = s.get_intensity_at(l_sens[i])
                intensity_r = s.get_intensity_at(r_sens[i])
                
                if i == 0:   l_raw[0] += intensity_l * s.organic; r_raw[0] += intensity_r * s.organic
                elif i == 1: l_raw[1] += intensity_l * s.oxygen;  r_raw[1] += intensity_r * s.oxygen
                elif i == 2: l_raw[2] += intensity_l * s.light;   r_raw[2] += intensity_r * s.light
                elif i == 3: l_raw[3] += intensity_l * s.temp;    r_raw[3] += intensity_r * s.temp

        # --- 2. BRAIN ---
        # Every input goes through the same threshold function; positive
        # returns excite the motor, negative returns inhibit it.
        motor_l = BASE_SPEED
        motor_r = BASE_SPEED

        # ORGANIC (Uncrossed wiring)
        motor_l += calculate_motor_speed_v4(l_raw[0])
        motor_r += calculate_motor_speed_v4(r_raw[0])

        # OXYGEN (Crossed wiring)
        motor_l += calculate_motor_speed_v4(r_raw[1])
        motor_r += calculate_motor_speed_v4(l_raw[1])

        # LIGHT (Uncrossed wiring)
        motor_l += calculate_motor_speed_v4(l_raw[2])
        motor_r += calculate_motor_speed_v4(r_raw[2])

        # TEMP (Crossed wiring)
        motor_l += calculate_motor_speed_v4(r_raw[3])
        motor_r += calculate_motor_speed_v4(l_raw[3])

        # --- 3. BODY ---
        motor_l -= FRICTION
        motor_r -= FRICTION

        # Clamp to physical limits (0 to MAX)
        target_vl = max(0, min(motor_l, MAX_SPEED))
        target_vr = max(0, min(motor_r, MAX_SPEED))
        
        # Apply noise only if there is energy to move
        if target_vl > 0: target_vl += random.gauss(0, WHEEL_NOISE_SIGMA)
        if target_vr > 0: target_vr += random.gauss(0, WHEEL_NOISE_SIGMA)

        self.v_l = max(0, target_vl)
        self.v_r = max(0, target_vr)

        # Kinematics
        fwd = pygame.Vector2(1, 0).rotate_rad(self.angle)
        axle = fwd.rotate(90)
        p_l = self.pos - (axle * (WHEEL_BASE/2)) + (fwd * self.v_l)
        p_r = self.pos + (axle * (WHEEL_BASE/2)) + (fwd * self.v_r)
        
        self.pos = (p_l + p_r) / 2
        new_axle = p_r - p_l
        self.angle = math.atan2(new_axle.y, new_axle.x) - (math.pi / 2)
        
        # Screen Wrapping
        self.pos.x %= WIDTH
        self.pos.y %= HEIGHT

def generate_world():
    stimuli = []
    # Strengths vary so different sources reach different threshold bands
    for _ in range(3): stimuli.append(StimulusPoint(random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(300, 500), (0, 80, 200), {'oxygen': random.uniform(0.7, 1.2)}))
    for _ in range(3): stimuli.append(StimulusPoint(random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(350, 600), (200, 40, 40), {'light': random.uniform(0.8, 1.5)}))
    for _ in range(5): stimuli.append(StimulusPoint(random.randint(50, WIDTH-50), random.randint(50, HEIGHT-50), random.randint(80, 150), (50, 200, 50), {'organic': 1.0}, is_solid=True))
    for _ in range(4): stimuli.append(StimulusPoint(random.randint(50, WIDTH-50), random.randint(50, HEIGHT-50), random.randint(100, 180), (200, 200, 0), {'temp': 1.0}, is_solid=True))
    return stimuli

def create_glow_surface(radius, color, strength=1.0, is_solid=False):
    surf = pygame.Surface((radius * 2, radius * 2))
    surf.fill((0, 0, 0))
    steps = 40
    base_intensity = 255 if is_solid else 150
    for i in range(steps):
        r = int(radius * (1 - i/steps))
        intensity_factor = ((i/steps) ** 2) * strength
        current_intensity = int(base_intensity * intensity_factor)
        draw_color = tuple(min(255, int(c * (current_intensity / 255))) for c in color)
        if current_intensity > 0:
            pygame.draw.circle(surf, draw_color, (radius, radius), r)
    return surf

def draw_legend(screen, font):
    lx, ly, lw, lh = WIDTH - 340, 20, 320, 160
    overlay = pygame.Surface((lw, lh), pygame.SRCALPHA)
    overlay.fill((20, 20, 20, 200)) 
    screen.blit(overlay, (lx, ly))
    pygame.draw.rect(screen, (100, 100, 100), (lx, ly, lw, lh), 1)

    legend_items = [
        ((50, 255, 50),  "ORGANIC: V4 Uncrossed"),
        ((0, 100, 255),  "OXYGEN : V4 Crossed"),
        ((255, 50, 50),  "LIGHT  : V4 Uncrossed"),
        ((255, 255, 50), "TEMP   : V4 Crossed")
    ]
    for i, (color, text) in enumerate(legend_items):
        pygame.draw.circle(screen, color, (lx + 20, ly + 30 + (i * 35)), 8)
        screen.blit(font.render(text, True, (230, 230, 230)), (lx + 45, ly + 22 + (i * 35)))

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 4: Values and Special Tastes (Threshold Connections)")
    clock = pygame.time.Clock()
    legend_font = pygame.font.SysFont("Arial", 14, bold=True)

    vehicle = Vehicle()
    stimuli = generate_world()
    surface_cache = {}

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r: vehicle = Vehicle()

        vehicle.update(stimuli)
        screen.fill((10, 10, 15)) 

        for s in stimuli:
            key = (s.radius, s.color, s.peak_strength, s.is_solid)
            if key not in surface_cache:
                surface_cache[key] = create_glow_surface(s.radius, s.color, s.peak_strength, s.is_solid)
            screen.blit(surface_cache[key], (s.pos.x - s.radius, s.pos.y - s.radius), special_flags=pygame.BLEND_ADD)

        for s in stimuli:
            if s.is_solid:
                pygame.draw.circle(screen, s.color, (int(s.pos.x), int(s.pos.y)), 5)

        l_s, r_s = vehicle.get_sensor_positions()
        
        pygame.draw.circle(screen, (200, 200, 200), (int(vehicle.pos.x), int(vehicle.pos.y)), 10)
        
        fwd = pygame.Vector2(1, 0).rotate_rad(vehicle.angle)
        axle = fwd.rotate(90) * (WHEEL_BASE/2)
        wl_pos = vehicle.pos - axle
        wr_pos = vehicle.pos + axle
        pygame.draw.line(screen, (150, 150, 150), wl_pos, wl_pos + (fwd * 10), 4)
        pygame.draw.line(screen, (150, 150, 150), wr_pos, wr_pos + (fwd * 10), 4)

        colors = [(50, 255, 50), (0, 100, 255), (255, 50, 50), (255, 255, 50)]
        for i in range(4):
            pygame.draw.circle(screen, colors[i], (int(l_s[i].x), int(l_s[i].y)), 2)
            pygame.draw.circle(screen, colors[i], (int(r_s[i].x), int(r_s[i].y)), 2)

        draw_legend(screen, legend_font)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()