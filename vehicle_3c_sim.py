"""
Braitenberg Vehicle 3c: four sensor pairs, four wirings, one body.

Each modality has its own sensor pair and its own wiring to the two motors:
  organic     -> uncrossed inhibition (3a, lover: approaches and parks)
  oxygen      -> crossed excitation   (2b, aggressor: rams the source)
  light       -> uncrossed excitation (2a, coward: flees)
  temperature -> crossed inhibition   (3b, explorer: slows, then turns away)
All four act on the same pair of wheels, so the behaviour you see is their sum.

Modelling choices beyond the book:
  - Inhibition divides motor speed (speed / (1 + k * input)) instead of
    subtracting from it, so speed approaches zero smoothly instead of clipping.
  - A friction threshold is subtracted from each motor command; weak commands
    produce no motion at all.
  - The four sensor pairs sit at different angles around the body (fanned out
    from 0.6 rad to 1.8 rad off the heading), so each modality "sees" from a
    different place. Temperature sensors point slightly behind the vehicle.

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
FRICTION = 0.35         # threshold subtracted from each motor command before it moves the wheel

# --- Motors ---
MAX_SPEED = 8.0
BASE_SPEED = 5.0        # must stay above FRICTION or the vehicle never moves

# --- Sensitivities per modality ---
# Sensor pair index: 0 organic, 1 oxygen, 2 light, 3 temperature
SENSITIVITIES = {
    'organic': 15.0,    # inhibitory, uncrossed (3a lover: stops at source)
    'oxygen':  4.0,     # excitatory, crossed   (2b aggressor: rams source)
    'light':   5.0,     # excitatory, uncrossed (2a coward: flees)
    'temp':    8.0      # inhibitory, crossed   (3b explorer: turns away)
}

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
        # Sensor pair i only responds to modality i; all stimuli in range are summed.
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
        motor_l = BASE_SPEED
        motor_r = BASE_SPEED

        # ORGANIC (3a lover): uncrossed inhibition
        # Input left -> slows left wheel -> turns left (toward)
        # Division: speed approaches 0 as input rises, without a hard cutoff.
        motor_l /= (1 + (l_raw[0] * SENSITIVITIES['organic']))
        motor_r /= (1 + (r_raw[0] * SENSITIVITIES['organic']))

        # TEMP (3b explorer): crossed inhibition
        # Input left -> slows right wheel -> turns right (away)
        factor_l = (1 + (r_raw[3] * SENSITIVITIES['temp']))
        factor_r = (1 + (l_raw[3] * SENSITIVITIES['temp']))
        motor_l /= factor_l
        motor_r /= factor_r

        # OXYGEN (2b aggressor): crossed excitation
        # Input left -> speeds right wheel -> turns left (toward)
        motor_l += (r_raw[1] * SENSITIVITIES['oxygen'])
        motor_r += (l_raw[1] * SENSITIVITIES['oxygen'])

        # LIGHT (2a coward): uncrossed excitation
        # Input left -> speeds left wheel -> turns right (away)
        motor_l += (l_raw[2] * SENSITIVITIES['light'])
        motor_r += (r_raw[2] * SENSITIVITIES['light'])

        # --- 3. BODY ---
        # Friction threshold: a weak command (e.g. 0.2) produces no motion.
        motor_l -= FRICTION
        motor_r -= FRICTION

        # Clamp to physical limits (0 to MAX)
        target_vl = max(0, min(motor_l, MAX_SPEED))
        target_vr = max(0, min(motor_r, MAX_SPEED))
        
        # Apply noise only if there is energy to move
        if target_vl > 0: target_vl += random.gauss(0, WHEEL_NOISE_SIGMA)
        if target_vr > 0: target_vr += random.gauss(0, WHEEL_NOISE_SIGMA)

        # Noise must not reverse a wheel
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
    # Oxygen (blue, aggressor)
    for _ in range(3):
        strength = random.uniform(0.5, 1.0)
        stimuli.append(StimulusPoint(random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(300, 500), (0, 80, 200), {'oxygen': strength}))
        
    # Light (red, coward)
    for _ in range(3):
        strength = random.uniform(0.6, 1.2)
        stimuli.append(StimulusPoint(random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(350, 600), (200, 40, 40), {'light': strength}))

    # Organic (green, lover): small radius so the vehicle has somewhere to park
    for _ in range(5):
        stimuli.append(StimulusPoint(random.randint(50, WIDTH-50), random.randint(50, HEIGHT-50), random.randint(60, 90), (50, 200, 50), {'organic': 1.0}, is_solid=True))

    # Temperature (yellow, explorer)
    for _ in range(4):
        stimuli.append(StimulusPoint(random.randint(50, WIDTH-50), random.randint(50, HEIGHT-50), random.randint(80, 120), (200, 200, 0), {'temp': 1.0}, is_solid=True))
            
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
        ((50, 255, 50),  "ORGANIC: 3a (Lover) - Parks"),
        ((0, 100, 255),  "OXYGEN : 2b (Aggressor) - Rams"),
        ((255, 50, 50),  "LIGHT  : 2a (Coward) - Flees"),
        ((255, 255, 50), "TEMP   : 3b (Explorer) - Avoids")
    ]
    for i, (color, text) in enumerate(legend_items):
        pygame.draw.circle(screen, color, (lx + 20, ly + 30 + (i * 35)), 8)
        screen.blit(font.render(text, True, (230, 230, 230)), (lx + 45, ly + 22 + (i * 35)))

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 3c: Four Sensor Pairs")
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

        # Draw Stimuli Glows
        for s in stimuli:
            key = (s.radius, s.color, s.peak_strength, s.is_solid)
            if key not in surface_cache:
                surface_cache[key] = create_glow_surface(s.radius, s.color, s.peak_strength, s.is_solid)
            screen.blit(surface_cache[key], (s.pos.x - s.radius, s.pos.y - s.radius), special_flags=pygame.BLEND_ADD)

        # Draw Solid Centers
        for s in stimuli:
            if s.is_solid:
                pygame.draw.circle(screen, s.color, (int(s.pos.x), int(s.pos.y)), 5)

        # Draw Vehicle
        l_s, r_s = vehicle.get_sensor_positions()
        
        # Body
        pygame.draw.circle(screen, (200, 200, 200), (int(vehicle.pos.x), int(vehicle.pos.y)), 10)
        
        # Wheels
        fwd = pygame.Vector2(1, 0).rotate_rad(vehicle.angle)
        axle = fwd.rotate(90) * (WHEEL_BASE/2)
        wl_pos = vehicle.pos - axle
        wr_pos = vehicle.pos + axle
        pygame.draw.line(screen, (150, 150, 150), wl_pos, wl_pos + (fwd * 10), 4)
        pygame.draw.line(screen, (150, 150, 150), wr_pos, wr_pos + (fwd * 10), 4)

        # Sensor dots
        colors = [(50, 255, 50), (50, 100, 255), (255, 50, 50), (255, 255, 50)]
        for i in range(4):
            pygame.draw.circle(screen, colors[i], (int(l_s[i].x), int(l_s[i].y)), 2)
            pygame.draw.circle(screen, colors[i], (int(r_s[i].x), int(r_s[i].y)), 2)

        draw_legend(screen, legend_font)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()