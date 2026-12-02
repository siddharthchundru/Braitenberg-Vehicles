"""
Braitenberg Vehicle 3: Love.

Same body as Vehicle 2, but the connections are inhibitory: more stimulus means
a slower wheel.
  3a (uncrossed): turns toward the source and slows to a stop facing it ("lover").
  3b (crossed): slows near the source but turns away and drifts off toward
      other stimuli ("explorer").

Controls: T = toggle 3a/3b, R = reset vehicle, click = move a source.
"""
import pygame
import math
import random

# --- Simulation ---
WIDTH, HEIGHT = 1200, 900
FPS = 60

# --- Body ---
WHEEL_BASE = 20
SENSOR_DIST = 40
SENSOR_ANGLE = 0.6      # radians either side of the heading

# --- Sensing and amplification (inhibitory) ---
MAX_SPEED = 6.0
BASE_SPEED = 4.0        # speed with no stimulus; stimulus subtracts from this
# Sensors read an inverse-square field; STIMULUS_EXPONENT = 1 passes it through linearly.
STIMULUS_EXPONENT = 1
SENSITIVITY = 1.0
SOURCE_INTENSITY = 5000

# --- Noise ---
# Applied to wheel speeds, so random turning comes out of the kinematics
# instead of being added to the heading directly.
WHEEL_NOISE_SIGMA = 0.5
POS_DRIFT_SIGMA = 0.1    # small slippage of the whole body

class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.angle = random.uniform(0, math.tau)
        self.crossed = False # False = 3a (Lover), True = 3b (Explorer)
        self.v_l = 0
        self.v_r = 0
        
    def get_sensor_positions(self):
        # Calculate sensor positions based on current body state
        l_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle - SENSOR_ANGLE)
        r_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle + SENSOR_ANGLE)
        return l_pos, r_pos

    def update(self, sources):
        l_sens, r_sens = self.get_sensor_positions()
        
        # --- 1. SENSE (Inverse Square Law) ---
        l_raw = sum(s.intensity / max(l_sens.distance_squared_to(s.pos), 100) for s in sources)
        r_raw = sum(s.intensity / max(r_sens.distance_squared_to(s.pos), 100) for s in sources)

        # --- 2. AMPLIFY (inhibitory: subtracts from wheel speed) ---
        l_inhibit = (l_raw ** STIMULUS_EXPONENT) * SENSITIVITY
        r_inhibit = (r_raw ** STIMULUS_EXPONENT) * SENSITIVITY

        # --- 3. WIRE ---
        # Only which wheel each sensor inhibits is set here; the turning
        # direction falls out of the geometric update below.
        if not self.crossed:
            # 3a LOVER (Uncrossed): Left Input slows Left Wheel
            target_vl = BASE_SPEED - l_inhibit
            target_vr = BASE_SPEED - r_inhibit
        else:
            # 3b EXPLORER (Crossed): Left Input slows Right Wheel
            target_vl = BASE_SPEED - r_inhibit
            target_vr = BASE_SPEED - l_inhibit

        # Apply limits
        target_vl = max(0, min(target_vl, MAX_SPEED))
        target_vr = max(0, min(target_vr, MAX_SPEED))

        # --- 4. NOISE on the wheels ---
        # A randomly faster left wheel pivots the vehicle right, and vice versa.
        noise_l = random.gauss(0, WHEEL_NOISE_SIGMA)
        noise_r = random.gauss(0, WHEEL_NOISE_SIGMA)
        
        # Update actual velocities
        self.v_l = target_vl + noise_l
        self.v_r = target_vr + noise_r

        # --- 5. GEOMETRIC UPDATE (move each wheel, rebuild the axle) ---
        
        # A. Calculate Forward and Axle Vectors
        # Forward points where the car is facing
        forward_vec = pygame.Vector2(1, 0).rotate_rad(self.angle)
        # Axle points 90 degrees to the right of forward
        axle_vec = forward_vec.rotate(90) 

        # B. Determine Current Wheel Positions
        # Center - Half Axle = Left Wheel
        # Center + Half Axle = Right Wheel
        p_l = self.pos - (axle_vec * (WHEEL_BASE / 2))
        p_r = self.pos + (axle_vec * (WHEEL_BASE / 2))

        # C. Move the Wheels independently along the forward vector
        p_l += forward_vec * self.v_l
        p_r += forward_vec * self.v_r

        # D. Calculate New Body State from Wheel Positions
        # New Center is the average of the two wheels
        self.pos = (p_l + p_r) / 2
        
        # New Angle is derived from the new Axle Vector
        new_axle = p_r - p_l
        # The angle of the axle, minus 90 degrees (pi/2), is our forward angle
        self.angle = math.atan2(new_axle.y, new_axle.x) - (math.pi / 2)

        # --- 6. TRANSLATIONAL DRIFT ---
        # Slight slippage of the whole body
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
    pygame.display.set_caption("Vehicle 3: Love (Lover & Explorer)")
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

        screen.fill((15, 15, 20))

        # Draw Trail
        if len(trail) > 2:
            pygame.draw.lines(screen, (80, 80, 110), False, trail, 2)

        # Draw Sources
        for s in sources:
            pygame.draw.circle(screen, (255, 200, 50), (int(s.pos.x), int(s.pos.y)), 12)
        
        # Draw Vehicle Body
        pygame.draw.circle(screen, (180, 180, 180), (int(vehicle.pos.x), int(vehicle.pos.y)), 12)
        
        # Draw Sensors and Wheels (Visualizing the geometry)
        l_s, r_s = vehicle.get_sensor_positions()
        
        # Current wheel positions
        fwd = pygame.Vector2(1,0).rotate_rad(vehicle.angle)
        axle = fwd.rotate(90)
        wheel_l = vehicle.pos - (axle * (WHEEL_BASE/2))
        wheel_r = vehicle.pos + (axle * (WHEEL_BASE/2))
        
        # Draw Axle
        pygame.draw.line(screen, (100, 100, 100), wheel_l, wheel_r, 2)
        # Draw Wheels
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_l.x), int(wheel_l.y)), 4)
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_r.x), int(wheel_r.y)), 4)
        
        # Draw Sensor Lines
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, l_s, 1)
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, r_s, 1)
        pygame.draw.circle(screen, (0, 150, 255), (int(l_s.x), int(l_s.y)), 4) 
        pygame.draw.circle(screen, (255, 150, 0), (int(r_s.x), int(r_s.y)), 4)
        
        mode_text = "MODE: 3b (EXPLORER)" if vehicle.crossed else "MODE: 3a (LOVER)"
        screen.blit(font.render(mode_text, True, (255, 255, 255)), (20, 20))
        
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()