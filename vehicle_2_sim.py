"""
Braitenberg Vehicle 2: Fear and Aggression.

Two sensors, two motors, excitatory connections: more stimulus means a faster wheel.
  2a (uncrossed): each sensor drives the wheel on its own side, so the vehicle
      turns away from the source ("coward").
  2b (crossed): each sensor drives the opposite wheel, so the vehicle turns
      toward the source and speeds up as it closes in ("aggressor").

Kinematics: differential drive, updated by moving each wheel along the heading
and recomputing position and heading from the new axle.
Controls: T = toggle 2a/2b, R = reset vehicle, click = move a source.
"""
import pygame
import math
import random

# --- Simulation ---
WIDTH, HEIGHT = 1200, 900
FPS = 60

# --- Body ---
WHEEL_BASE = 20
MAX_SPEED = 8.0
BASE_SPEED = 2.0        # idle speed with no stimulus
SENSOR_DIST = 40
SENSOR_ANGLE = 0.6      # radians either side of the heading

# --- Sensing and amplification (excitatory) ---
# Sensors read an inverse-square field; STIMULUS_EXPONENT = 1 passes it through linearly.
STIMULUS_EXPONENT = 1
SENSITIVITY = 1.0
SOURCE_INTENSITY = 5000

# --- Noise ---
WHEEL_NOISE_SIGMA = 0.5  # Gaussian jitter on each wheel's speed
POS_DRIFT_SIGMA = 0.1    # small slippage of the whole body

class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.angle = random.uniform(0, math.tau)
        self.crossed = False # False = 2a (Coward), True = 2b (Aggressor)
        self.v_l = 0
        self.v_r = 0
        
    def get_sensor_positions(self):
        l_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle - SENSOR_ANGLE)
        r_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle + SENSOR_ANGLE)
        return l_pos, r_pos

    def update(self, sources):
        l_sens, r_sens = self.get_sensor_positions()
        
        # 1. SENSE
        l_raw = sum(s.intensity / max(l_sens.distance_squared_to(s.pos), 100) for s in sources)
        r_raw = sum(s.intensity / max(r_sens.distance_squared_to(s.pos), 100) for s in sources)

        # 2. AMPLIFY (excitatory: adds to wheel speed)
        l_drive = (l_raw ** STIMULUS_EXPONENT) * SENSITIVITY
        r_drive = (r_raw ** STIMULUS_EXPONENT) * SENSITIVITY

        # 3. WIRE (Vehicle 2 Logic)
        if not self.crossed:
            # MODE 2a: COWARD (Uncrossed)
            # Light on Left -> Left Wheel Fast -> Turns Right (Runs Away)
            target_vl = BASE_SPEED + l_drive
            target_vr = BASE_SPEED + r_drive
        else:
            # MODE 2b: AGGRESSOR (Crossed)
            # Light on Left -> Right Wheel Fast -> Turns Left (Attacks)
            target_vl = BASE_SPEED + r_drive
            target_vr = BASE_SPEED + l_drive

        # Cap Speeds
        target_vl = max(0, min(target_vl, MAX_SPEED))
        target_vr = max(0, min(target_vr, MAX_SPEED))

        # 4. NOISE on the wheels
        noise_l = random.gauss(0, WHEEL_NOISE_SIGMA)
        noise_r = random.gauss(0, WHEEL_NOISE_SIGMA)
        
        self.v_l = target_vl + noise_l
        self.v_r = target_vr + noise_r

        # 5. GEOMETRIC UPDATE (move each wheel, rebuild the axle)
        
        # A. Current Orientation
        forward_vec = pygame.Vector2(1, 0).rotate_rad(self.angle)
        axle_vec = forward_vec.rotate(90) 

        # B. Wheel Positions
        p_l = self.pos - (axle_vec * (WHEEL_BASE / 2))
        p_r = self.pos + (axle_vec * (WHEEL_BASE / 2))

        # C. Move Wheels
        p_l += forward_vec * self.v_l
        p_r += forward_vec * self.v_r

        # D. New Body State
        self.pos = (p_l + p_r) / 2
        
        new_axle = p_r - p_l
        self.angle = math.atan2(new_axle.y, new_axle.x) - (math.pi / 2)

        # 6. TRANSLATIONAL DRIFT
        self.pos += pygame.Vector2(random.gauss(0, POS_DRIFT_SIGMA), random.gauss(0, POS_DRIFT_SIGMA))

        # Screen Wrap
        self.pos.x %= WIDTH
        self.pos.y %= HEIGHT

class Source:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.intensity = SOURCE_INTENSITY 

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 2: Fear and Aggression (Coward & Aggressor)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Courier", 16, bold=True)
    
    vehicle = Vehicle()
    sources = [Source(random.randint(50, WIDTH-50), random.randint(50, HEIGHT-50)) for _ in range(2)]
    trail = []

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_t: 
                    vehicle.crossed = not vehicle.crossed
                    trail = []
                if event.key == pygame.K_r: 
                    vehicle = Vehicle(); trail = []
            if event.type == pygame.MOUSEBUTTONDOWN:
                sources[0].pos = pygame.Vector2(pygame.mouse.get_pos())

        vehicle.update(sources)
        trail.append(tuple(vehicle.pos))
        if len(trail) > 500: trail.pop(0)

        screen.fill((10, 10, 15))

        # Draw Trail
        if len(trail) > 2:
            pygame.draw.lines(screen, (80, 80, 110), False, trail, 2)

        for s in sources:
            pygame.draw.circle(screen, (255, 200, 50), (int(s.pos.x), int(s.pos.y)), 12)
        
        # Draw Vehicle Body
        pygame.draw.circle(screen, (150, 150, 150), (int(vehicle.pos.x), int(vehicle.pos.y)), 12)
        
        l_s, r_s = vehicle.get_sensor_positions()
        
        # Wheels
        fwd = pygame.Vector2(1,0).rotate_rad(vehicle.angle)
        axle = fwd.rotate(90)
        wheel_l = vehicle.pos - (axle * (WHEEL_BASE/2))
        wheel_r = vehicle.pos + (axle * (WHEEL_BASE/2))
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_l.x), int(wheel_l.y)), 4)
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_r.x), int(wheel_r.y)), 4)

        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, l_s, 2)
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, r_s, 2)
        
        # Sensor brightness shows the speed of the wheel on that side
        l_heat = min(255, int((vehicle.v_l / MAX_SPEED) * 255))
        r_heat = min(255, int((vehicle.v_r / MAX_SPEED) * 255))
        
        pygame.draw.circle(screen, (l_heat, l_heat, 0), (int(l_s.x), int(l_s.y)), 5) 
        pygame.draw.circle(screen, (r_heat, r_heat, 0), (int(r_s.x), int(r_s.y)), 5)
        
        mode_text = "MODE: 2b (AGGRESSOR)" if vehicle.crossed else "MODE: 2a (COWARD)"
        screen.blit(font.render(mode_text, True, (255, 255, 255)), (20, 20))
        
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()