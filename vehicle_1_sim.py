"""
Braitenberg Vehicle 1: Getting Around.

One sensor, one motor. The motor's thrust is proportional to the summed
"temperature" from all sources, so the vehicle speeds up in warm regions and
slows down in cool ones. Random torque stands in for friction and
imperfections in the world, which is what makes it wander.

Physics: pymunk rigid body with linear damping (acts like fluid resistance).
Controls: R = new random world.
"""
import pygame
import pymunk
import pymunk.pygame_util
import math
import random

# --- Simulation ---
WIDTH, HEIGHT = 1200, 900
FPS = 30
# Fraction of velocity kept per second (applies to linear and angular velocity)
DAMPING = 0.5

# --- Motor ---
# Gain is set so thrust varies across the arena instead of always hitting the cap.
# Summed stimulus ranges from about 0.3 (cool regions) to about 1.7 (near
# sources), which maps to roughly 15-85 force units; only the hottest spots saturate.
MOTOR_GAIN = 50
MAX_MOTOR_FORCE = 100

# --- World generation ---
MIN_SOURCES, MAX_SOURCES = 4, 10
MIN_INTENSITY, MAX_INTENSITY = 20, 60
MIN_DIST = 40.0  # floor on distance so stimulus doesn't blow up at a source

class StimulusSource:
    def __init__(self, x, y, intensity):
        self.pos = pygame.Vector2(x, y)
        self.intensity = intensity

def create_world(space):
    for shape in list(space.shapes): space.remove(shape)
    for body in list(space.bodies): space.remove(body)

    sources = []
    for _ in range(random.randint(MIN_SOURCES, MAX_SOURCES)):
        sources.append(StimulusSource(
            x=random.randint(100, WIDTH - 100),
            y=random.randint(100, HEIGHT - 100),
            intensity=random.uniform(MIN_INTENSITY, MAX_INTENSITY)
        ))

    # Vehicle body
    mass, radius = 0.5, 8
    inertia = pymunk.moment_for_circle(mass, 0, radius)
    body = pymunk.Body(mass, inertia)
    body.position = (WIDTH//2, HEIGHT//2)
    body.angle = random.uniform(0, math.tau)

    shape = pymunk.Circle(body, radius)
    shape.color = (0, 255, 0, 255)
    space.add(body, shape)

    return sources, body

def run_simulation():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Vehicle 1: Getting Around")
    clock = pygame.time.Clock()
    draw_options = pymunk.pygame_util.DrawOptions(screen)

    space = pymunk.Space()
    space.gravity = (0, 0)
    space.damping = DAMPING

    sources, body = create_world(space)
    trail_points = []

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                sources, body = create_world(space)
                trail_points = []

        # --- Sense: summed stimulus, falling off as 1/distance ---
        total_temperature = 0
        for source in sources:
            dist = max(body.position.get_distance(source.pos), MIN_DIST)
            total_temperature += source.intensity / dist

        # --- Motor: thrust proportional to stimulus, capped ---
        motor_force = min(total_temperature * MOTOR_GAIN, MAX_MOTOR_FORCE)
        body.apply_force_at_local_point(body.rotation_vector * motor_force, (0, 0))

        # --- Turbulence: occasional random torque ---
        if random.random() < 0.2:
            body.torque = random.uniform(-500, 500)
        else:
            body.torque = 0

        space.step(1/FPS)

        # --- Boundary: bounce off the walls ---
        x, y = body.position
        vx, vy = body.velocity
        padding = 15

        # Horizontal
        if x < padding:
            body.position = (padding, y)
            body.velocity = (-vx, vy)
        elif x > WIDTH - padding:
            body.position = (WIDTH - padding, y)
            body.velocity = (-vx, vy)

        # Vertical
        if y < padding:
            body.position = (x, padding)
            body.velocity = (vx, -vy)
        elif y > HEIGHT - padding:
            body.position = (x, HEIGHT - padding)
            body.velocity = (vx, -vy)

        # --- Drawing ---
        trail_points.append(tuple(body.position))
        if len(trail_points) > 1500: trail_points.pop(0)

        screen.fill((10, 10, 15))
        if len(trail_points) > 2:
            pygame.draw.lines(screen, (60, 60, 120), False, trail_points, 1)

        for source in sources:
            pygame.draw.circle(screen, (220, 60, 60), (int(source.pos.x), int(source.pos.y)), 3)
        
        space.debug_draw(draw_options)
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    run_simulation()