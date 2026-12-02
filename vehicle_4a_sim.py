"""
Braitenberg Vehicle 4a: Values and Special Tastes (smooth version).

Same two-sensor, two-wheel body as Vehicles 2 and 3, but each connection is
non-monotonic: wheel speed rises with stimulus up to a peak, then falls again.

    f(s) = PEAK_SPEED * (s / PEAK_STIMULUS) * exp(1 - s / PEAK_STIMULUS)

    s              stimulus at the sensor (inverse-square field)
    PEAK_STIMULUS  stimulus at which the wheel is driven hardest
    PEAK_SPEED     wheel speed added at that peak

f is 0 at s = 0, reaches PEAK_SPEED at s = PEAK_STIMULUS, and decays toward 0
for large s. Because the field falls with distance, PEAK_STIMULUS picks out a
preferred distance from each source.

  Crossed: far from a source it turns toward it (like 2b); once past the peak
      the nearer sensor drives its wheel less, so it turns away (like 3b). The
      two pull against each other and the vehicle circles the source. The orbit
      sits a little outside the peak ring: circling needs the two wheels to
      differ, and exactly at the peak the response curve is flat, so it can't.
      With two sources it orbits one, gets pulled off by the other, and hops.
  Uncrossed: the mirror image. It turns away from sources while the stimulus
      is below the peak and toward them once above it.

Controls: T = toggle crossed/uncrossed, R = reset vehicle, click = move a source.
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

# --- Motors ---
BASE_SPEED = 1.0        # idle speed with no stimulus
MAX_SPEED = 8.0

# --- Non-monotonic connection ---
SOURCE_INTENSITY = 5000
PEAK_STIMULUS = 0.35    # sensor reading of 5000/d^2 = 0.35 at d ~ 120 px
PEAK_SPEED = 4.0

# --- Noise ---
WHEEL_NOISE_SIGMA = 0.3
POS_DRIFT_SIGMA = 0.1


def response(s):
    """Peaked, smooth response: rises to PEAK_SPEED at PEAK_STIMULUS, then decays."""
    x = s / PEAK_STIMULUS
    return PEAK_SPEED * x * math.exp(1 - x)


class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.angle = random.uniform(0, math.tau)
        self.crossed = True
        self.v_l = 0
        self.v_r = 0

    def get_sensor_positions(self):
        l_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle - SENSOR_ANGLE)
        r_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle + SENSOR_ANGLE)
        return l_pos, r_pos

    def update(self, sources):
        l_sens, r_sens = self.get_sensor_positions()

        # 1. SENSE (inverse-square field, summed over sources)
        l_raw = sum(s.intensity / max(l_sens.distance_squared_to(s.pos), 100) for s in sources)
        r_raw = sum(s.intensity / max(r_sens.distance_squared_to(s.pos), 100) for s in sources)

        # 2. CONNECT (non-monotonic)
        l_drive = response(l_raw)
        r_drive = response(r_raw)

        # 3. WIRE
        if self.crossed:
            target_vl = BASE_SPEED + r_drive
            target_vr = BASE_SPEED + l_drive
        else:
            target_vl = BASE_SPEED + l_drive
            target_vr = BASE_SPEED + r_drive

        target_vl = max(0, min(target_vl, MAX_SPEED))
        target_vr = max(0, min(target_vr, MAX_SPEED))

        # 4. NOISE on the wheels
        self.v_l = target_vl + random.gauss(0, WHEEL_NOISE_SIGMA)
        self.v_r = target_vr + random.gauss(0, WHEEL_NOISE_SIGMA)

        # 5. GEOMETRIC UPDATE (move each wheel, rebuild the axle)
        forward_vec = pygame.Vector2(1, 0).rotate_rad(self.angle)
        axle_vec = forward_vec.rotate(90)
        p_l = self.pos - (axle_vec * (WHEEL_BASE / 2)) + forward_vec * self.v_l
        p_r = self.pos + (axle_vec * (WHEEL_BASE / 2)) + forward_vec * self.v_r
        self.pos = (p_l + p_r) / 2
        new_axle = p_r - p_l
        self.angle = math.atan2(new_axle.y, new_axle.x) - (math.pi / 2)

        # 6. DRIFT
        self.pos += pygame.Vector2(random.gauss(0, POS_DRIFT_SIGMA), random.gauss(0, POS_DRIFT_SIGMA))

        self.pos.x %= WIDTH
        self.pos.y %= HEIGHT


class Source:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.intensity = SOURCE_INTENSITY


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 4a: Values and Special Tastes (Smooth Peaked Connections)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Courier", 16, bold=True)

    vehicle = Vehicle()
    sources = [Source(random.randint(200, WIDTH - 200), random.randint(200, HEIGHT - 200)) for _ in range(2)]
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
        if len(trail) > 1500: trail.pop(0)

        screen.fill((10, 10, 15))

        # Peak ring: where a single source alone gives PEAK_STIMULUS at the body centre
        ring = int(math.sqrt(SOURCE_INTENSITY / PEAK_STIMULUS))
        for s in sources:
            pygame.draw.circle(screen, (45, 45, 60), (int(s.pos.x), int(s.pos.y)), ring, 1)

        if len(trail) > 2:
            # break the line at screen wraps
            seg = [trail[0]]
            for p in trail[1:]:
                if (p[0] - seg[-1][0]) ** 2 + (p[1] - seg[-1][1]) ** 2 > 2500:
                    if len(seg) > 1: pygame.draw.lines(screen, (80, 80, 110), False, seg, 2)
                    seg = []
                seg.append(p)
            if len(seg) > 1: pygame.draw.lines(screen, (80, 80, 110), False, seg, 2)

        for s in sources:
            pygame.draw.circle(screen, (255, 200, 50), (int(s.pos.x), int(s.pos.y)), 12)

        pygame.draw.circle(screen, (180, 180, 180), (int(vehicle.pos.x), int(vehicle.pos.y)), 12)
        fwd = pygame.Vector2(1, 0).rotate_rad(vehicle.angle)
        axle = fwd.rotate(90)
        wheel_l = vehicle.pos - (axle * (WHEEL_BASE / 2))
        wheel_r = vehicle.pos + (axle * (WHEEL_BASE / 2))
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_l.x), int(wheel_l.y)), 4)
        pygame.draw.circle(screen, (50, 50, 50), (int(wheel_r.x), int(wheel_r.y)), 4)
        l_s, r_s = vehicle.get_sensor_positions()
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, l_s, 1)
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, r_s, 1)
        pygame.draw.circle(screen, (0, 150, 255), (int(l_s.x), int(l_s.y)), 4)
        pygame.draw.circle(screen, (255, 150, 0), (int(r_s.x), int(r_s.y)), 4)

        mode_text = "MODE: 4a CROSSED" if vehicle.crossed else "MODE: 4a UNCROSSED"
        screen.blit(font.render(mode_text, True, (255, 255, 255)), (20, 20))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
