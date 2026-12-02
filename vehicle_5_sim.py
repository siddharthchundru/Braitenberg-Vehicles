"""
Braitenberg Vehicle 5: Logic.

The Vehicle 2 body plus a small network of threshold units that holds a memory.

Threshold unit (McCulloch-Pitts style): each frame,
    y(t+1) = 1 if sum_i w_i * x_i(t) >= theta, else 0
    y      the unit's output (1 = firing)
    x_i    its inputs at frame t (detectors or other units' outputs)
    w_i    the weight on each input (positive excites, negative inhibits)
    theta  the unit's threshold
All units update together, so each one adds a one-frame delay.

Network:
    Contact  = OR of the two light detectors (fires when touching a light)
    Reset    = OR of the two blue-pad detectors
    Memory   = [ Contact + SELF_LOOP_WEIGHT * Memory - 2 * Reset >= 1 ]
    NotMem   = [ Tonic - Memory >= 1 ]          (Tonic is always 1)

Memory's own output feeds back into it, so once Contact switches it on it
stays on with no further input. A blue pad (weight -2) always switches it off.

Memory and NotMem gate the light pathway to the wheels:
    v_L = BASE + k * ( NotMem * s_R + Memory * s_L )
    v_R = BASE + k * ( NotMem * s_L + Memory * s_R )
    Memory off: crossed wiring (2b, charges lights)
    Memory on:  uncrossed wiring (2a, flees lights)
So the same light gives opposite behaviour depending on what happened earlier.

Controls: R = reset vehicle, L = toggle the self-loop (without it there is no
memory), click = move a light.
"""
import pygame
import math
import random

# --- Simulation ---
WIDTH, HEIGHT = 1200, 900
FPS = 60

# --- Body (same as Vehicle 2) ---
WHEEL_BASE = 20
SENSOR_DIST = 40
SENSOR_ANGLE = 0.6
BASE_SPEED = 2.0
MAX_SPEED = 8.0
GAIN = 1.0               # k: gain on the light signal

# --- World ---
N_LIGHTS = 3
LIGHT_INTENSITY = 5000   # inverse-square field: s = intensity / d^2
N_PADS = 3
PAD_RADIUS = 70
PAD_CLEARANCE = 260      # pads are kept at least this far from any light

# --- Threshold network ---
CONTACT_THRESHOLD = 8.0  # light reading at about 25 px from the light
SELF_LOOP_WEIGHT = 1     # set to 0 to remove the memory

# --- Noise ---
WHEEL_NOISE_SIGMA = 0.5
POS_DRIFT_SIGMA = 0.1


class Unit:
    """Binary threshold unit: fires if the weighted sum of its inputs reaches theta."""
    def __init__(self, name, weights, theta):
        self.name = name
        self.weights = weights   # {input name: weight}
        self.theta = theta
        self.y = 0


class Network:
    """Threshold units updated synchronously, once per frame."""
    def __init__(self):
        self.units = {
            "contact": Unit("contact", {"light_l": 1, "light_r": 1}, 1),
            "reset":   Unit("reset",   {"pad_l": 1, "pad_r": 1}, 1),
            "memory":  Unit("memory",  {"contact": 1, "memory": SELF_LOOP_WEIGHT, "reset": -2}, 1),
            "notmem":  Unit("notmem",  {"tonic": 1, "memory": -1}, 1),
        }

    def set_self_loop(self, w):
        self.units["memory"].weights["memory"] = w

    def step(self, detectors):
        # Everything a unit can read this frame: detector outputs, the
        # always-on tonic input, and every unit's output from last frame.
        signals = dict(detectors)
        signals["tonic"] = 1
        signals.update({name: u.y for name, u in self.units.items()})
        new = {}
        for name, u in self.units.items():
            total = sum(w * signals[src] for src, w in u.weights.items())
            new[name] = 1 if total >= u.theta else 0
        for name, y in new.items():
            self.units[name].y = y

    def __getitem__(self, name):
        return self.units[name].y


class Vehicle:
    def __init__(self):
        self.pos = pygame.Vector2(WIDTH // 2, HEIGHT // 2)
        self.angle = random.uniform(0, math.tau)
        self.v_l = 0
        self.v_r = 0
        self.net = Network()

    def get_sensor_positions(self):
        l_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle - SENSOR_ANGLE)
        r_pos = self.pos + pygame.Vector2(SENSOR_DIST, 0).rotate_rad(self.angle + SENSOR_ANGLE)
        return l_pos, r_pos

    def update(self, lights, pads):
        l_sens, r_sens = self.get_sensor_positions()

        # 1. SENSE: analog light readings (inverse-square, summed over lights)
        s_l = sum(L.intensity / max(l_sens.distance_squared_to(L.pos), 100) for L in lights)
        s_r = sum(L.intensity / max(r_sens.distance_squared_to(L.pos), 100) for L in lights)

        # 2. DETECT: binary detectors feeding the network
        detectors = {
            "light_l": 1 if s_l >= CONTACT_THRESHOLD else 0,
            "light_r": 1 if s_r >= CONTACT_THRESHOLD else 0,
            "pad_l": 1 if any(l_sens.distance_to(p.pos) < p.radius for p in pads) else 0,
            "pad_r": 1 if any(r_sens.distance_to(p.pos) < p.radius for p in pads) else 0,
        }

        # 3. THINK: one synchronous step of the threshold network
        self.net.step(detectors)
        mem, notmem = self.net["memory"], self.net["notmem"]

        # 4. WIRE: memory selects crossed (charge) or uncrossed (flee)
        target_vl = BASE_SPEED + GAIN * (notmem * s_r + mem * s_l)
        target_vr = BASE_SPEED + GAIN * (notmem * s_l + mem * s_r)
        target_vl = max(0, min(target_vl, MAX_SPEED))
        target_vr = max(0, min(target_vr, MAX_SPEED))

        # 5. NOISE on the wheels
        self.v_l = target_vl + random.gauss(0, WHEEL_NOISE_SIGMA)
        self.v_r = target_vr + random.gauss(0, WHEEL_NOISE_SIGMA)

        # 6. GEOMETRIC UPDATE (move each wheel, rebuild the axle)
        fwd = pygame.Vector2(1, 0).rotate_rad(self.angle)
        axle = fwd.rotate(90)
        p_l = self.pos - axle * (WHEEL_BASE / 2) + fwd * self.v_l
        p_r = self.pos + axle * (WHEEL_BASE / 2) + fwd * self.v_r
        self.pos = (p_l + p_r) / 2
        new_axle = p_r - p_l
        self.angle = math.atan2(new_axle.y, new_axle.x) - (math.pi / 2)

        self.pos += pygame.Vector2(random.gauss(0, POS_DRIFT_SIGMA), random.gauss(0, POS_DRIFT_SIGMA))
        self.pos.x %= WIDTH
        self.pos.y %= HEIGHT


class Light:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.intensity = LIGHT_INTENSITY


class Pad:
    def __init__(self, x, y):
        self.pos = pygame.Vector2(x, y)
        self.radius = PAD_RADIUS


def clear_of_panel(p, margin):
    """Keep world objects out from under the network panel (top-right corner)."""
    return not (p.x > WIDTH - 340 - margin and p.y < 170 + margin)


def generate_world():
    lights = []
    while len(lights) < N_LIGHTS:
        p = pygame.Vector2(random.randint(120, WIDTH - 120), random.randint(120, HEIGHT - 120))
        if all(p.distance_to(L.pos) > 300 for L in lights) and clear_of_panel(p, 20):
            lights.append(Light(p.x, p.y))
    pads = []
    while len(pads) < N_PADS:
        p = pygame.Vector2(random.randint(PAD_RADIUS, WIDTH - PAD_RADIUS), random.randint(PAD_RADIUS, HEIGHT - PAD_RADIUS))
        if (all(p.distance_to(L.pos) > PAD_CLEARANCE for L in lights)
                and all(p.distance_to(q.pos) > 3 * PAD_RADIUS for q in pads)
                and clear_of_panel(p, PAD_RADIUS)):
            pads.append(Pad(p.x, p.y))
    return lights, pads


# --- Drawing ---
CHARGE_COLOR = (255, 150, 40)    # memory off: crossed, charges lights
FLEE_COLOR = (90, 190, 255)      # memory on: uncrossed, flees lights

UNIT_LAYOUT = [  # (unit name, label, x, y) inside the network panel
    ("contact", "Contact", 50, 40),
    ("reset",   "Reset",   50, 100),
    ("memory",  "Memory",  150, 70),
    ("notmem",  "Not mem", 250, 70),
]


def draw_network(screen, net, font, x0, y0):
    w, h = 310, 140
    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((20, 20, 26, 255))
    screen.blit(panel, (x0, y0))
    pygame.draw.rect(screen, (90, 90, 100), (x0, y0, w, h), 1)
    pos = {name: (x0 + x, y0 + y) for name, _, x, y in UNIT_LAYOUT}
    edge = (110, 110, 125)
    # connections
    pygame.draw.line(screen, edge, pos["contact"], pos["memory"], 2)
    pygame.draw.line(screen, (200, 80, 80), pos["reset"], pos["memory"], 2)     # inhibitory
    pygame.draw.line(screen, (200, 80, 80), pos["memory"], pos["notmem"], 2)    # inhibitory
    if net.units["memory"].weights["memory"]:
        mx, my = pos["memory"]
        pygame.draw.circle(screen, edge, (mx, my - 19), 9, 2)                    # self-loop (touches the unit)
    for name, label, _, _ in UNIT_LAYOUT:
        cx, cy = pos[name]
        on = net[name]
        pygame.draw.circle(screen, (255, 230, 120) if on else (60, 60, 70), (cx, cy), 13)
        pygame.draw.circle(screen, (200, 200, 210), (cx, cy), 13, 1)
        t = font.render(label, True, (220, 220, 225))
        screen.blit(t, (cx - t.get_width() // 2, cy + 16))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 5: Logic (Threshold Units with a Memory Loop)")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Courier", 16, bold=True)
    small = pygame.font.SysFont("Arial", 13, bold=True)

    vehicle = Vehicle()
    lights, pads = generate_world()
    trail = []  # (x, y, memory state)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    vehicle = Vehicle(); trail = []
                if event.key == pygame.K_l:
                    w = vehicle.net.units["memory"].weights["memory"]
                    vehicle.net.set_self_loop(0 if w else 1)
            if event.type == pygame.MOUSEBUTTONDOWN:
                lights[0].pos = pygame.Vector2(pygame.mouse.get_pos())

        vehicle.update(lights, pads)
        mem = vehicle.net["memory"]
        trail.append((vehicle.pos.x, vehicle.pos.y, mem))
        if len(trail) > 900: trail.pop(0)

        screen.fill((10, 10, 15))
        for p in pads:
            pygame.draw.circle(screen, (25, 45, 90), (int(p.pos.x), int(p.pos.y)), p.radius)
            pygame.draw.circle(screen, (60, 100, 180), (int(p.pos.x), int(p.pos.y)), p.radius, 1)
        for L in lights:
            pygame.draw.circle(screen, (255, 220, 80), (int(L.pos.x), int(L.pos.y)), 12)

        # Trail, coloured by memory state, broken at screen wraps
        for (x1, y1, m1), (x2, y2, _) in zip(trail, trail[1:]):
            if (x2 - x1) ** 2 + (y2 - y1) ** 2 < 2500:
                c = FLEE_COLOR if m1 else CHARGE_COLOR
                pygame.draw.line(screen, tuple(v // 2 for v in c), (x1, y1), (x2, y2), 2)

        body = FLEE_COLOR if mem else CHARGE_COLOR
        pygame.draw.circle(screen, body, (int(vehicle.pos.x), int(vehicle.pos.y)), 12)
        l_s, r_s = vehicle.get_sensor_positions()
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, l_s, 1)
        pygame.draw.line(screen, (200, 200, 200), vehicle.pos, r_s, 1)
        pygame.draw.circle(screen, (230, 230, 230), (int(l_s.x), int(l_s.y)), 4)
        pygame.draw.circle(screen, (230, 230, 230), (int(r_s.x), int(r_s.y)), 4)

        state = "MEMORY ON: flees light" if mem else "MEMORY OFF: charges light"
        screen.blit(font.render(state, True, body), (20, 20))
        if not vehicle.net.units["memory"].weights["memory"]:
            screen.blit(font.render("SELF-LOOP REMOVED", True, (230, 90, 90)), (20, 44))
        draw_network(screen, vehicle.net, small, WIDTH - 330, 20)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
