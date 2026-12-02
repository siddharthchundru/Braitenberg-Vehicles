"""
Braitenberg Vehicle 7: Concepts (Mnemotrix wires).

Four kinds of stimulus, as in Vehicles 3c and 4b. Three have built-in wiring
(from 3c); one, NEUTRAL (blue by default), starts with no meaning at all.

    organic (green)      uncrossed inhibition  -> lover: approaches and lingers
    light   (red)        uncrossed excitation  -> coward: flees
    temp    (yellow)     crossed inhibition    -> explorer: slows, turns away
    oxygen  (blue)       crossed excitation    -> aggressor (only if it is not NEUTRAL)

Each stimulus j has a Mnemotrix wire to every other stimulus m, with strength
w_jm starting at 0. An encounter with j starts when its intensity rises above
ENCOUNTER_ON and ends once it has stayed below ENCOUNTER_OFF for
ENCOUNTER_END_FRAMES frames, so hovering at a field's edge counts as one visit.

Learning, once per encounter (when an encounter with j ends):

    w_jm <- w_jm + ETA * c - DECAY * w_jm,    w kept in [0, 1]

    c       co-activation during that encounter: min(1, peak(a_j * a_m) / C_SAT)
    a_j     intensity of stimulus j (0 to 1); a_m likewise
    C_SAT   co-activation that counts as fully together (faint overlap counts less)
    ETA     learning rate; DECAY forgetting rate
With ETA = DECAY, w is a running average over roughly the last 1/DECAY
encounters of how reliably m came together with j: slow, bounded, and settles
to a stable value. Learning per encounter (not per frame) keeps the vehicle's
dwell time out of it; per frame, anything it lingers at gets learned far faster
than anything it flees.

Note: Braitenberg's Mnemotrix wire is symmetric. Here w_jm and w_mj are
separate: each stimulus has its own switch.

Using a wire: when an encounter with j starts, the vehicle flips one coin per
built-in meaning m, with probability w_jm. Each coin that comes up heads routes
j's left and right signals into m's pathway until the encounter ends. Each
pathway takes the strongest signal routed into it, so a learned meaning adds a
second input to an existing response rather than applying it twice. A stimulus
that keeps arriving together with light comes to be fled like light.

Worlds (pairing): blue halos surround every source of one kind, so blue is
felt on the way in and out of that source. Two extra blue test patches contain
nothing else, so the learned response to blue can be seen on its own.
    "organic": blue should come to mean lover    (uncrossed: approach, linger)
    "light":   blue should come to mean coward   (uncrossed: flee)
    "temp":    blue should come to mean explorer (crossed: turn away)
    "none":    blue fields placed independently of everything (control)

Controls: F = fast-forward, P = cycle the pairing (restarts), R = restart.
"""
import pygame
import math
import random

# --- Window ---
WIDTH, HEIGHT = 1200, 900
WORLD_W = 850                       # the world wraps inside 0..WORLD_W x 0..HEIGHT
FPS = 60
FAST_STEPS = 12

# --- Stimuli ---
MODS = ["organic", "oxygen", "light", "temp"]
COLORS = {"organic": (50, 200, 50), "oxygen": (60, 120, 255), "light": (230, 60, 60), "temp": (220, 220, 40)}
WIRING = {"organic": "lover", "oxygen": "aggressor", "light": "coward", "temp": "explorer"}
# Lover gain is lower than in 3c so the vehicle slows to a crawl at a source
# instead of stopping for good: a vehicle that stops exploring stops learning.
GAIN = {"lover": 6.0, "aggressor": 4.0, "coward": 5.0, "explorer": 8.0}
NEUTRAL = "oxygen"                  # the stimulus with no built-in meaning

# --- Body ---
WHEEL_BASE = 20
SENSOR_DIST = 25
SENSOR_ANGLE = 0.6
BASE_SPEED = 3.0
MAX_SPEED = 8.0
FRICTION = 0.35
WHEEL_NOISE_SIGMA = 0.3

# --- Mnemotrix learning (applied once per encounter) ---
ETA = 0.15                          # learning rate
DECAY = 0.15                        # forgetting rate: w averages over ~7 encounters
C_SAT = 0.1                         # co-activation at or above this counts fully
ENCOUNTER_ON = 0.10                 # intensity at which an encounter starts
ENCOUNTER_OFF = 0.05                # ...and ends once it stays below this
ENCOUNTER_END_FRAMES = 20           # ...for this many frames (one visit = one encounter)

# --- World ---
COUNTS = {"light": 3, "organic": 3, "temp": 3}
RADII = {"light": 90, "organic": 70, "temp": 90}
HALO_EXTRA = 60                     # blue halo radius = source radius + HALO_EXTRA
N_LONE_BLUE = 3                     # blue fields in the unpaired world
N_TEST_PATCHES = 2                  # blue patches with nothing inside, in paired worlds
PAIRINGS = ["organic", "light", "temp", "none"]


def innate(m):
    return None if m == NEUTRAL else WIRING[m]


class Source:
    def __init__(self, x, y, radius, kind):
        self.pos = pygame.Vector2(x, y)
        self.radius = radius
        self.kind = kind
        self.test_patch = False

    def intensity_at(self, p):
        # Linear falloff, 1 at the centre and 0 at the edge. (3c's squared
        # falloff leaves almost no signal in the outer ring of a blue halo,
        # which is exactly where a learned warning has to act.)
        d = self.pos.distance_to(p)
        return 0.0 if d >= self.radius else 1.0 - d / self.radius


def generate_world(pair_with):
    """Place sources so that nothing overlaps; blue halos surround the paired kind."""
    def spot(margin):
        return pygame.Vector2(random.uniform(margin, WORLD_W - margin), random.uniform(margin, HEIGHT - margin))

    sources, placed = [], []          # placed: (position, footprint radius)

    def place(kind, r, footprint):
        for _ in range(20000):
            p = spot(min(footprint, 60))
            if all(p.distance_to(q) > footprint + f + 10 for q, f in placed):
                placed.append((p, footprint))
                return p
        return None

    kinds = ["light", "organic", "temp"]
    if pair_with in kinds:            # place the paired kind first: it needs the most room
        kinds.remove(pair_with); kinds.insert(0, pair_with)
    for kind in kinds:
        r = RADII[kind]
        halo = r + HALO_EXTRA if kind == pair_with else 0
        for _ in range(COUNTS[kind]):
            p = place(kind, r, max(r, halo))
            if p is None:
                continue
            sources.append(Source(p.x, p.y, r, kind))
            if halo:
                sources.append(Source(p.x, p.y, halo, NEUTRAL))
    r = max(RADII.values()) + HALO_EXTRA
    if pair_with == "none":           # control: blue dropped at random, ignoring everything else
        for _ in range(N_LONE_BLUE):
            p = spot(r)
            sources.append(Source(p.x, p.y, r, NEUTRAL))
    else:                             # test patches: blue with nothing inside
        for _ in range(N_TEST_PATCHES):
            p = place(NEUTRAL, r, r)
            if p is not None:
                s = Source(p.x, p.y, r, NEUTRAL)
                s.test_patch = True
                sources.append(s)
    return sources


class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WORLD_W / 2, HEIGHT / 2)
        self.angle = random.uniform(0, math.tau)
        self.w = {j: {m: 0.0 for m in MODS if m != j} for j in MODS}   # Mnemotrix wires
        self.peak = {j: {m: 0.0 for m in MODS if m != j} for j in MODS} # co-activation this encounter
        self.active = {m: False for m in MODS}                          # in an encounter?
        self.below = {m: 0 for m in MODS}                               # frames below ENCOUNTER_OFF
        self.gates = {m: set() for m in MODS}                           # learned meanings in use
        self.a = {m: 0.0 for m in MODS}

    def sensors(self):
        return (self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle - SENSOR_ANGLE),
                self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle + SENSOR_ANGLE))

    def update(self, sources):
        l_pos, r_pos = self.sensors()

        # 1. SENSE: one sensor pair reads every modality
        s_l = {m: 0.0 for m in MODS}
        s_r = {m: 0.0 for m in MODS}
        for s in sources:
            if s.pos.distance_squared_to(self.pos) > (s.radius + 40) ** 2:
                continue
            s_l[s.kind] += s.intensity_at(l_pos)
            s_r[s.kind] += s.intensity_at(r_pos)
        for m in MODS:
            s_l[m], s_r[m] = min(s_l[m], 1.0), min(s_r[m], 1.0)
            self.a[m] = max(s_l[m], s_r[m])

        # 2. ENCOUNTERS and LEARNING
        for j in MODS:
            if not self.active[j] and self.a[j] > ENCOUNTER_ON:
                # Start: one coin flip per built-in meaning, with probability w_jm
                self.active[j] = True
                self.gates[j] = {m for m in MODS
                                 if m != j and innate(m) and random.random() < self.w[j][m]}
                self.peak[j] = {m: 0.0 for m in self.peak[j]}
            elif self.active[j]:
                for m in self.peak[j]:   # track the strongest co-activation so far
                    self.peak[j][m] = max(self.peak[j][m], self.a[j] * self.a[m])
                self.below[j] = self.below[j] + 1 if self.a[j] < ENCOUNTER_OFF else 0
                if self.below[j] >= ENCOUNTER_END_FRAMES:
                    self.below[j] = 0
                    # End: Hebbian growth from co-activation, decay toward 0
                    for m, peak in self.peak[j].items():
                        c = min(1.0, peak / C_SAT)
                        w = self.w[j][m] + ETA * c - DECAY * self.w[j][m]
                        self.w[j][m] = min(max(w, 0.0), 1.0)
                    self.active[j] = False
                    self.gates[j] = set()

        # 3. WIRE: each built-in meaning is one pathway. Its input on each side
        #    is the strongest signal routed to it: its own stimulus, plus any
        #    stimulus whose learned switch is on for this encounter.
        path_l = {kind: 0.0 for kind in GAIN}
        path_r = {kind: 0.0 for kind in GAIN}
        for j in MODS:
            kinds = ([innate(j)] if innate(j) else []) + [innate(m) for m in self.gates[j]]
            for kind in kinds:
                path_l[kind] = max(path_l[kind], s_l[j])
                path_r[kind] = max(path_r[kind], s_r[j])
        motor_l = motor_r = BASE_SPEED
        # inhibition divides first...
        motor_l /= (1 + GAIN["lover"] * path_l["lover"]) * (1 + GAIN["explorer"] * path_r["explorer"])
        motor_r /= (1 + GAIN["lover"] * path_r["lover"]) * (1 + GAIN["explorer"] * path_l["explorer"])
        # ...then excitation adds
        motor_l += GAIN["aggressor"] * path_r["aggressor"] + GAIN["coward"] * path_l["coward"]
        motor_r += GAIN["aggressor"] * path_l["aggressor"] + GAIN["coward"] * path_r["coward"]

        # 4. BODY: friction threshold, clamp, noise
        v_l = max(0.0, min(motor_l - FRICTION, MAX_SPEED))
        v_r = max(0.0, min(motor_r - FRICTION, MAX_SPEED))
        if v_l > 0: v_l = max(0.0, v_l + random.gauss(0, WHEEL_NOISE_SIGMA))
        if v_r > 0: v_r = max(0.0, v_r + random.gauss(0, WHEEL_NOISE_SIGMA))

        # 5. GEOMETRIC UPDATE
        fwd = pygame.Vector2(1, 0).rotate_rad(self.angle)
        axle = fwd.rotate(90)
        p_l = self.pos - axle * (WHEEL_BASE / 2) + fwd * v_l
        p_r = self.pos + axle * (WHEEL_BASE / 2) + fwd * v_r
        self.pos = (p_l + p_r) / 2
        new_axle = p_r - p_l
        self.angle = math.atan2(new_axle.y, new_axle.x) - math.pi / 2
        self.pos.x %= WORLD_W
        self.pos.y %= HEIGHT


# --- Drawing ---
def glow(radius, color):
    surf = pygame.Surface((radius * 2, radius * 2))
    surf.fill((0, 0, 0))
    for i in range(30):
        r = int(radius * (1 - i / 30))
        f = ((i / 30) ** 2) * 0.6
        pygame.draw.circle(surf, tuple(int(c * f) for c in color), (radius, radius), r)
    return surf


def draw_panel(screen, v, history, pair_with, steps, font, small):
    px = 880
    # Weight matrix
    screen.blit(small.render("Mnemotrix wires w: from row to column", True, (200, 200, 210)), (px, 40))
    cell = 60
    gx, gy = px + 40, 80
    short = {"organic": "org", "oxygen": "blue", "light": "light", "temp": "temp"}
    for i, j in enumerate(MODS):
        t = small.render(short[j], True, COLORS[j])
        screen.blit(t, (gx - t.get_width() - 6, gy + i * cell + cell // 2 - 7))
        t = small.render(short[j], True, COLORS[j])
        screen.blit(t, (gx + i * cell + cell // 2 - t.get_width() // 2, gy - 18))
        for k, m in enumerate(MODS):
            rect = (gx + k * cell, gy + i * cell, cell - 2, cell - 2)
            if j == m:
                pygame.draw.rect(screen, (25, 25, 30), rect)
                continue
            w = v.w[j][m]
            c = int(30 + 225 * w)
            pygame.draw.rect(screen, (c, c, int(c * 0.9)), rect)
            screen.blit(small.render(f"{w:.2f}", True, (0, 0, 0) if w > 0.5 else (220, 220, 220)),
                        (rect[0] + 12, rect[1] + 21))

    # Weights from the neutral stimulus over time
    gx2, gy2, gw, gh = px, 360, 300, 150
    pygame.draw.rect(screen, (22, 22, 28), (gx2, gy2, gw, gh))
    pygame.draw.rect(screen, (90, 90, 100), (gx2, gy2, gw, gh), 1)
    screen.blit(small.render(f"wires from {short[NEUTRAL]} (0 to 1)", True, (200, 200, 210)), (gx2, gy2 - 18))
    if len(history) > 1:
        n = len(history)
        for m in MODS:
            if m == NEUTRAL:
                continue
            pts = [(gx2 + i / (n - 1) * gw, gy2 + gh - h[m] * (gh - 4)) for i, h in enumerate(history)]
            pygame.draw.lines(screen, COLORS[m], False, pts, 2)

    lines = [
        (f"blue surrounds {pair_with}" if pair_with != "none" else "control: blue is independent", (255, 255, 255)),
        (f"time {steps / FPS / 60:5.1f} min", (200, 200, 210)),
    ]
    learned = [innate(m) for m in v.gates[NEUTRAL]]
    lines.append((f"blue now drives: {', '.join(learned) if learned else 'nothing'}", (200, 200, 210)))
    for i, (s, c) in enumerate(lines):
        screen.blit(font.render(s, True, c), (px, 540 + i * 24))
    legend = [("organic: lover", "organic"), ("light: coward", "light"), ("temp: explorer", "temp"),
              ("blue: no built-in meaning", "oxygen")]
    for i, (s, m) in enumerate(legend):
        pygame.draw.circle(screen, COLORS[m], (px + 8, 640 + i * 22 + 7), 6)
        screen.blit(small.render(s, True, (210, 210, 215)), (px + 22, 640 + i * 22))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 7: Concepts (Mnemotrix Wires)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Courier", 15, bold=True)
    small = pygame.font.SysFont("Arial", 13, bold=True)

    pair_with = PAIRINGS[0]
    vehicle = Vehicle()
    sources = generate_world(pair_with)
    glows = {}
    history = []
    steps = 0
    fast = False

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_f:
                    fast = not fast
                if event.key in (pygame.K_p, pygame.K_r):
                    if event.key == pygame.K_p:
                        pair_with = PAIRINGS[(PAIRINGS.index(pair_with) + 1) % len(PAIRINGS)]
                    vehicle = Vehicle(); sources = generate_world(pair_with); history = []; steps = 0

        for _ in range(FAST_STEPS if fast else 1):
            vehicle.update(sources)
            steps += 1
            if steps % 30 == 0:
                history.append({m: vehicle.w[NEUTRAL][m] for m in MODS if m != NEUTRAL})
                if len(history) > 600: history.pop(0)

        screen.fill((10, 10, 15))
        world = screen.subsurface((0, 0, WORLD_W, HEIGHT))
        for s in sources:
            key = (s.radius, s.kind)
            if key not in glows:
                glows[key] = glow(s.radius, COLORS[s.kind])
            world.blit(glows[key], (s.pos.x - s.radius, s.pos.y - s.radius), special_flags=pygame.BLEND_ADD)
        for s in sources:
            if s.kind != NEUTRAL:
                pygame.draw.circle(world, COLORS[s.kind], (int(s.pos.x), int(s.pos.y)), 4)
        pygame.draw.line(screen, (70, 70, 80), (WORLD_W, 0), (WORLD_W, HEIGHT), 1)

        # Vehicle: outlined in the colour of any learned meaning blue is driving
        l_s, r_s = vehicle.sensors()
        pygame.draw.line(world, (200, 200, 200), vehicle.pos, l_s, 1)
        pygame.draw.line(world, (200, 200, 200), vehicle.pos, r_s, 1)
        pygame.draw.circle(world, (210, 210, 210), (int(vehicle.pos.x), int(vehicle.pos.y)), 9)
        for m in vehicle.gates[NEUTRAL]:
            pygame.draw.circle(world, COLORS[m], (int(vehicle.pos.x), int(vehicle.pos.y)), 14, 3)

        title = "Vehicle 7: Concepts" + ("   [fast-forward]" if fast else "")
        screen.blit(font.render(title, True, (255, 255, 255)), (20, 16))
        draw_panel(screen, vehicle, history, pair_with, steps, font, small)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
