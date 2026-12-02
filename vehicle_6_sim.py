"""
Braitenberg Vehicle 6: Selection, the Impersonal Engineer.

A table with a lamp above its centre. Vehicles drive around on it; any vehicle
that crosses the edge falls off and is lost. Each time one falls, a random
survivor is copied, with copying errors, and the copy is put back on the table.
Nothing in the code scores or designs the vehicles: staying on the table is
the only selection.

Each vehicle is mirror-symmetric and carries two numbers (its genome):
    w_same   weight from each sensor to the wheel on its own side
    w_cross  weight from each sensor to the opposite wheel

    v_L = b + w_same * s_L + w_cross * s_R
    v_R = b + w_same * s_R + w_cross * s_L

    s_L, s_R  light readings, s = 1 / (1 + (d / R0)^2), d = distance to the lamp
    b         fixed base speed; wheel speeds are clamped to [V_MIN, V_MAX]

Subtracting: v_R - v_L = (w_same - w_cross) * (s_R - s_L). With the light on
the left, the vehicle turns toward it when v_R > v_L, i.e. when
    D = w_cross - w_same > 0.
D is the "turns toward light" trait; vehicles are coloured by it.

Modes:
    Selection: a fallen vehicle is replaced by a mutated copy of a survivor.
    Control:   a fallen vehicle is replaced by a brand-new random vehicle,
               so nothing is inherited.

Controls: F = fast-forward on/off, C = switch selection/control (restarts),
R = restart.
"""
import pygame
import math
import random

# --- Window and table ---
WIDTH, HEIGHT = 1200, 900
FPS = 60
TABLE = (40, 70, 840, 830)          # x0, y0, x1, y1: leaving this rectangle = falling off
LAMP = ((TABLE[0] + TABLE[2]) / 2, (TABLE[1] + TABLE[3]) / 2)
R0 = 200.0                          # light falloff scale (px)

# --- Body ---
WHEEL_BASE = 16
SENSOR_DIST = 25
SENSOR_ANGLE = 0.6
BASE_SPEED = 2.0                    # b
V_MIN, V_MAX = 1.0, 6.0             # every vehicle keeps moving
WHEEL_NOISE_SIGMA = 0.3

# --- Evolution ---
POP_SIZE = 30
INIT_WEIGHT = 3.0                   # starting weights drawn from [-3, 3]
MUTATION_SIGMA = 0.2                # copying error added to each weight
FAST_STEPS = 12                     # simulation steps per frame when fast-forwarding


def light(x, y):
    d2 = (x - LAMP[0]) ** 2 + (y - LAMP[1]) ** 2
    return 1.0 / (1.0 + d2 / (R0 * R0))


def random_spot():
    x0, y0, x1, y1 = TABLE
    return random.uniform(x0 + 30, x1 - 30), random.uniform(y0 + 30, y1 - 30), random.uniform(0, math.tau)


class Vehicle:
    def __init__(self, w_same, w_cross, generation=0):
        self.w_same = w_same
        self.w_cross = w_cross
        self.generation = generation        # number of copying steps from a random ancestor
        self.x, self.y, self.angle = random_spot()

    @property
    def D(self):
        return self.w_cross - self.w_same

    def sensors(self):
        a = self.angle
        return ((self.x + SENSOR_DIST * math.cos(a - SENSOR_ANGLE), self.y + SENSOR_DIST * math.sin(a - SENSOR_ANGLE)),
                (self.x + SENSOR_DIST * math.cos(a + SENSOR_ANGLE), self.y + SENSOR_DIST * math.sin(a + SENSOR_ANGLE)))

    def update(self):
        (lx, ly), (rx, ry) = self.sensors()
        s_l, s_r = light(lx, ly), light(rx, ry)
        v_l = BASE_SPEED + self.w_same * s_l + self.w_cross * s_r
        v_r = BASE_SPEED + self.w_same * s_r + self.w_cross * s_l
        v_l = min(max(v_l, V_MIN), V_MAX) + random.gauss(0, WHEEL_NOISE_SIGMA)
        v_r = min(max(v_r, V_MIN), V_MAX) + random.gauss(0, WHEEL_NOISE_SIGMA)

        # Geometric update: move each wheel along the heading, rebuild the axle
        fx, fy = math.cos(self.angle), math.sin(self.angle)
        ax, ay = -fy, fx                                   # axle points to the vehicle's right
        h = WHEEL_BASE / 2
        plx, ply = self.x - ax * h + fx * v_l, self.y - ay * h + fy * v_l
        prx, pry = self.x + ax * h + fx * v_r, self.y + ay * h + fy * v_r
        self.x, self.y = (plx + prx) / 2, (ply + pry) / 2
        self.angle = math.atan2(pry - ply, prx - plx) - math.pi / 2

    def on_table(self):
        x0, y0, x1, y1 = TABLE
        return x0 <= self.x <= x1 and y0 <= self.y <= y1


def random_vehicle():
    return Vehicle(random.uniform(-INIT_WEIGHT, INIT_WEIGHT), random.uniform(-INIT_WEIGHT, INIT_WEIGHT))


class Population:
    def __init__(self, selection=True):
        self.selection = selection
        self.vehicles = [random_vehicle() for _ in range(POP_SIZE)]
        self.steps = 0
        self.fall_steps = []        # simulation step of every fall
        self.copies = 0

    def step(self):
        self.steps += 1
        for v in self.vehicles:
            v.update()
        survivors = [v for v in self.vehicles if v.on_table()]
        fallen = len(self.vehicles) - len(survivors)
        for _ in range(fallen):
            self.fall_steps.append(self.steps)
            if self.selection and survivors:
                parent = random.choice(survivors)
                child = Vehicle(parent.w_same + random.gauss(0, MUTATION_SIGMA),
                                parent.w_cross + random.gauss(0, MUTATION_SIGMA),
                                parent.generation + 1)
                self.copies += 1
            else:
                child = random_vehicle()
            survivors.append(child)
        self.vehicles = survivors

    def falls_per_minute(self, window_steps=60 * FPS):
        recent = [s for s in self.fall_steps if s > self.steps - window_steps]
        span = min(self.steps, window_steps) / (60 * FPS)
        return len(recent) / span if span > 0 else 0.0

    def mean_D(self):
        return sum(v.D for v in self.vehicles) / len(self.vehicles)

    def frac_toward(self):
        return sum(v.D > 0 for v in self.vehicles) / len(self.vehicles)


# --- Drawing ---
def d_color(D):
    """Warm for turns-toward-light (D > 0), cool for turns-away (D < 0)."""
    t = max(-1.0, min(1.0, D / 4.0))
    if t >= 0:
        return (int(150 + 105 * t), int(150 + 20 * t), int(150 - 110 * t))
    t = -t
    return (int(150 - 90 * t), int(150 + 20 * t), int(150 + 105 * t))


def draw_table(screen):
    x0, y0, x1, y1 = TABLE
    pygame.draw.rect(screen, (30, 30, 36), (x0, y0, x1 - x0, y1 - y0))
    for r, c in [(260, 38), (170, 48), (100, 62), (50, 85)]:
        pygame.draw.circle(screen, (c, c, int(c * 0.8)), (int(LAMP[0]), int(LAMP[1])), r)
    pygame.draw.circle(screen, (255, 230, 120), (int(LAMP[0]), int(LAMP[1])), 10)
    pygame.draw.rect(screen, (120, 120, 130), (x0, y0, x1 - x0, y1 - y0), 1)


def draw_vehicle(screen, v):
    (lx, ly), (rx, ry) = v.sensors()
    c = d_color(v.D)
    pygame.draw.line(screen, (170, 170, 170), (v.x, v.y), (lx, ly), 1)
    pygame.draw.line(screen, (170, 170, 170), (v.x, v.y), (rx, ry), 1)
    pygame.draw.circle(screen, c, (int(v.x), int(v.y)), 7)


def draw_panel(screen, pop, history, font, small):
    px = 870
    # Genome scatter: x = w_same, y = w_cross, range [-LIM, LIM]
    LIM = 6.0
    sx, sy, size = px, 70, 300
    pygame.draw.rect(screen, (22, 22, 28), (sx, sy, size, size))
    pygame.draw.rect(screen, (90, 90, 100), (sx, sy, size, size), 1)
    to_px = lambda a, b: (sx + (a + LIM) / (2 * LIM) * size, sy + size - (b + LIM) / (2 * LIM) * size)
    pygame.draw.line(screen, (60, 60, 70), to_px(0, -LIM), to_px(0, LIM), 1)
    pygame.draw.line(screen, (60, 60, 70), to_px(-LIM, 0), to_px(LIM, 0), 1)
    pygame.draw.line(screen, (200, 200, 210), to_px(-LIM, -LIM), to_px(LIM, LIM), 1)   # D = 0
    screen.blit(small.render("turns toward light", True, d_color(4)), (sx + 8, sy + 8))
    t = small.render("turns away", True, d_color(-4))
    screen.blit(t, (sx + size - t.get_width() - 8, sy + size - 22))
    for v in pop.vehicles:
        a = max(-LIM, min(LIM, v.w_same)); b = max(-LIM, min(LIM, v.w_cross))
        pygame.draw.circle(screen, d_color(v.D), [int(c) for c in to_px(a, b)], 4)
    screen.blit(small.render("w_same", True, (180, 180, 190)), (sx + size // 2 - 22, sy + size + 4))
    screen.blit(small.render("w_cross", True, (180, 180, 190)), (sx, sy - 18))

    # Falls per minute over time
    gx, gy, gw, gh = px, 430, 300, 150
    pygame.draw.rect(screen, (22, 22, 28), (gx, gy, gw, gh))
    pygame.draw.rect(screen, (90, 90, 100), (gx, gy, gw, gh), 1)
    screen.blit(small.render("falls per minute", True, (180, 180, 190)), (gx, gy - 18))
    if len(history) > 1:
        top = max(max(h[0] for h in history), 1.0)
        n = len(history)
        pts = [(gx + i / (n - 1) * gw, gy + gh - h[0] / top * (gh - 10)) for i, h in enumerate(history)]
        pygame.draw.lines(screen, (230, 230, 240), False, pts, 2)
        t = small.render(f"max {top:.0f}", True, (140, 140, 150))
        screen.blit(t, (gx + gw - t.get_width(), gy - 18))

    lines = [
        ("SELECTION" if pop.selection else "CONTROL: no inheritance", (255, 255, 255)),
        (f"time      {pop.steps / FPS / 60:5.1f} min", (200, 200, 210)),
        (f"falls/min {pop.falls_per_minute():5.1f}", (200, 200, 210)),
        (f"mean D    {pop.mean_D():+5.2f}", (200, 200, 210)),
        (f"toward    {pop.frac_toward():5.0%}", (200, 200, 210)),
        (f"copies    {pop.copies:5d}", (200, 200, 210)),
    ]
    for i, (s, c) in enumerate(lines):
        screen.blit(font.render(s, True, c), (px, 610 + i * 24))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 6: Selection, the Impersonal Engineer")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Courier", 16, bold=True)
    small = pygame.font.SysFont("Arial", 13, bold=True)

    selection = True
    pop = Population(selection)
    history = []        # (falls per minute,) sampled once per simulated second
    fast = False

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_f:
                    fast = not fast
                if event.key == pygame.K_c:
                    selection = not selection
                    pop = Population(selection); history = []
                if event.key == pygame.K_r:
                    pop = Population(selection); history = []

        for _ in range(FAST_STEPS if fast else 1):
            pop.step()
            if pop.steps % FPS == 0:
                history.append((pop.falls_per_minute(),))

        screen.fill((8, 8, 10))
        draw_table(screen)
        for v in pop.vehicles:
            draw_vehicle(screen, v)
        draw_panel(screen, pop, history, font, small)
        title = "Vehicle 6: Selection" + ("   [fast-forward]" if fast else "")
        screen.blit(font.render(title, True, (255, 255, 255)), (40, 30))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
