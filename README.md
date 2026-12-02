# Braitenberg Vehicles

Simulations of the first seven vehicles from Valentino Braitenberg's
*Vehicles: Experiments in Synthetic Psychology* (MIT Press, 1984), written in
Python with pygame.

Each vehicle is a body with sensors and motors connected by simple wires. Nothing
in the code represents fear, love or curiosity, but the behaviour reads that way
to an observer. That gap between mechanism and apparent psychology is the
book's point.

| Script | Vehicle | Wiring |
|---|---|---|
| `vehicle_1_sim.py` | 1: Getting Around | one sensor, one motor |
| `vehicle_2_sim.py` | 2a / 2b: Fear and Aggression | excitatory, uncrossed / crossed |
| `vehicle_3_sim.py` | 3a / 3b: Love | inhibitory, uncrossed / crossed |
| `vehicle_3c_sim.py` | 3c: four sensor pairs | all four wirings at once, one per modality |
| `vehicle_4a_sim.py` | 4a: Values and Special Tastes | smooth, peaked connections |
| `vehicle_4_sim.py` | 4b: Values and Special Tastes | non-monotonic threshold connections |
| `vehicle_5_sim.py` | 5: Logic | threshold units with a memory loop |
| `vehicle_6_sim.py` | 6: Selection | wiring evolves by copying survivors with errors |
| `vehicle_7_sim.py` | 7: Concepts | Mnemotrix wires learn which stimuli go together |

---

## Vehicle 1: Getting Around

![Vehicle 1](media/vehicle_1.gif)

One sensor drives one motor. Thrust is proportional to the summed "temperature"
from the red sources (falling off as 1/distance), so the vehicle speeds through
warm regions and slows in cool ones. Random torque knocks it off course. Unlike
the other scripts, this one uses a pymunk rigid body with damping instead of
wheel kinematics.

*GIF at 2× speed.*

## Vehicle 2: Fear and Aggression

![Vehicle 2](media/vehicle_2.gif)

Two sensors, two wheels, excitatory connections (more stimulus = faster wheel).

- **2a, coward (uncrossed):** the sensor nearer the source speeds up the wheel on
  the same side, turning the vehicle away.
- **2b, aggressor (crossed):** the nearer sensor speeds up the opposite wheel,
  turning the vehicle toward the source and accelerating into it.

The GIF shows 2a, then switches to 2b.

## Vehicle 3: Love

![Vehicle 3](media/vehicle_3.gif)

Same body, inhibitory connections (more stimulus = slower wheel).

- **3a, lover (uncrossed):** turns toward the source and slows to a stop facing it.
- **3b, explorer (crossed):** slows near the source but turns away, then wanders
  off toward something else.

The GIF shows 3a, then switches to 3b.

## Vehicle 3c: four sensor pairs

![Vehicle 3c](media/vehicle_3c.gif)

Four sensor pairs, one per modality, each wired differently to the same two wheels:

| Modality | Colour | Wiring | Behaviour |
|---|---|---|---|
| Organic matter | green | uncrossed inhibition (3a) | approaches and lingers |
| Oxygen | blue | crossed excitation (2b) | rams the source |
| Light | red | uncrossed excitation (2a) | flees |
| Temperature | yellow | crossed inhibition (3b) | slows, then turns away |

The motor command is the sum of all four, so what you see is their interaction.
Modelling choices that go beyond the book:

- **Inhibition divides instead of subtracting.** Motor speed is
  `speed / (1 + k * input)`, so it falls smoothly toward zero instead of clipping.
- **Friction threshold.** A fixed amount is subtracted from each motor command,
  so weak commands produce no motion.
- **Sensor placement differs by modality.** The four pairs fan out from 0.6 to
  1.8 radians off the heading; temperature sensors point slightly backward. Part
  of the difference between modalities therefore comes from where each one senses
  from, not only from its wiring.
- **Finite-radius fields.** Each source has a radius, and intensity falls off as
  `(1 - d/r)^2` inside it, reaching zero at the edge.

## Vehicle 4a: smooth, peaked connections

![Vehicle 4a](media/vehicle_4a.gif)

Same body as Vehicles 2 and 3, but each connection rises and then falls:

```
f(s) = M · (s/p) · e^(1 − s/p)
```

where `s` is the stimulus at a sensor, `p` (`PEAK_STIMULUS`) is the stimulus
that drives the wheel hardest, and `M` (`PEAK_SPEED`) is the speed added at that
peak. Because the field falls with distance, `p` picks out a preferred distance
from each source, drawn as the faint ring.

- **Crossed:** outside the ring the vehicle turns toward the source, inside it
  turns away, so it circles. With one source it orbits steadily (15–18
  revolutions a minute in 30 out of 30 runs). The orbit sits just outside the
  ring, about 143 px versus 120: at the peak the curve is flat, the two wheels
  get the same drive, and the vehicle can't turn. With two sources it orbits
  one, gets pulled off by the other, and traces figure-eights.
- **Uncrossed:** the mirror image. It avoids the rings, but once inside one it
  is drawn in toward the source.

The GIF shows crossed wiring, then switches to uncrossed.

## Vehicle 4b: threshold connections

![Vehicle 4b](media/vehicle_4.gif)

Same body and world as 3c, but each connection passes its input through a
non-monotonic step function:

| Sensor value | Effect on motor |
|---|---|
| below 0.2 | none |
| 0.2 – 0.6 | +4 (excite) |
| 0.6 – 0.85 | −3 (inhibit) |
| 0.85 and above | +12 (overdrive) |

The abrupt switches between bands produce loops, sharp turns and sudden dashes.
All four
modalities share the same response function, so only crossed versus uncrossed
wiring separates them.

## Vehicle 5: Logic

![Vehicle 5](media/vehicle_5.gif)

The Vehicle 2 body with a small network of threshold units between the light
sensors and the wheels. Each unit is binary and updates once per frame:

```
y(t+1) = 1 if Σ wᵢ·xᵢ(t) ≥ θ, else 0
```

where `y` is the unit's output, `xᵢ` its inputs, `wᵢ` their weights (negative
weights inhibit) and `θ` its threshold.

| Unit | Rule | Role |
|---|---|---|
| Contact | either light sensor reads ≥ 8 (about 25 px from a light) | OR gate |
| Reset | either sensor is over a blue pad | OR gate |
| Memory | Contact + Memory − 2·Reset ≥ 1 | latch: its own output keeps it on |
| Not memory | 1 − Memory ≥ 1 | NOT gate |

Memory and Not memory route the light signal to the wheels:

```
v_L = BASE + k·(NotMemory·s_R + Memory·s_L)
v_R = BASE + k·(NotMemory·s_L + Memory·s_R)
```

With memory off the wiring is crossed and the vehicle charges lights (orange).
Touching one switches memory on: the wiring becomes uncrossed and it flees
lights (blue) until it crosses a blue pad, which resets it.

Checked over 40 one-minute runs per condition:

- **Memory changes the response to the same stimulus.** When the vehicle comes
  within 150 px of a light, 87% of approaches end in contact with memory off,
  and 3% with memory on.
- **The loop is what holds the memory.** With the self-loop removed (press `L`),
  memory is on 0.6% of the time, only while touching a light, versus 57% with it.
  The vehicle then behaves like a plain aggressor and hits lights twice as often.

Braitenberg describes threshold devices and what networks of them can do, but
gives no circuit for this vehicle; the network here is one way to build it.

## Vehicle 6: Selection, the Impersonal Engineer

![Vehicle 6](media/vehicle_6.gif)

Thirty vehicles drive around a table lit by a lamp above its centre. A vehicle
that crosses the edge falls off. Each time one falls, a random survivor is
copied with small errors and the copy is put back on the table. Nothing in the
code scores the vehicles; staying on the table is the only selection.

Each vehicle is mirror-symmetric and carries two numbers:

```
v_L = b + w_same·s_L + w_cross·s_R
v_R = b + w_same·s_R + w_cross·s_L
```

`w_same` connects each sensor to the wheel on its own side and `w_cross` to the
opposite wheel; `b` is a fixed base speed, and `s = 1 / (1 + (d/R₀)²)` is the
light reading at distance `d` from the lamp. Subtracting the two equations,
`v_R − v_L = (w_same − w_cross)·(s_R − s_L)`, so a vehicle turns toward the
light exactly when **D = w_cross − w_same > 0**. Vehicles are coloured by D
(orange toward, blue away), and the panel plots the population in the
(`w_same`, `w_cross`) plane with the D = 0 diagonal. The GIF runs four
simulated minutes on fast-forward.

Ten runs of ten simulated minutes, against a control in which fallen vehicles
are replaced by brand-new random ones (no inheritance):

| | Selection: falls/min | Selection: turn toward light | Control: falls/min | Control: turn toward light |
|---|---|---|---|---|
| minute 1 | 237 | 92% | 398 | 69% |
| minute 3 | 83 | 100% | 348 | 69% |
| minute 10 | 19 | 100% | 303 | 69% |

What evolves is mostly strong negative `w_same` (about −3) with a smaller
positive `w_cross`: uncrossed inhibition, which is Vehicle 3a's lover. The
control's falls also drift down a little, because a random vehicle that happens
to circle the lamp simply stays; without inheritance, that can't accumulate.

Two constraints keep selection on the sensors. The genome is mirror-symmetric,
because with independent left and right weights a vehicle could survive by
spinning in a tight circle and ignoring the lamp. And wheel speed has a floor,
because otherwise standing still would be the easiest way never to fall. Only
weights mutate; Braitenberg also imagines copying errors that change the wiring
diagram itself.

## Vehicle 7: Concepts

![Vehicle 7](media/vehicle_7.gif)

The 3c world with one change: one stimulus, blue, starts with no built-in
meaning. The others keep their 3c wiring: organic → lover (uncrossed
inhibition), light → coward (uncrossed excitation), temperature → explorer
(crossed inhibition). All four share one sensor pair.

Each stimulus `j` has a Mnemotrix wire to every other stimulus `m`, with
strength `w_jm` starting at 0. Learning happens once per encounter (an
encounter with `j` starts when its intensity rises above a threshold and ends
once it has stayed below a lower one for a third of a second):

```
w_jm ← w_jm + η·c − λ·w_jm        c = min(1, peak(a_j·a_m) / C_SAT)
```

where `a` is a stimulus's intensity (0 to 1), `c` is how strongly `m` came
together with `j` during that encounter, and `η = λ`, so `w` is a running
average over roughly the last seven encounters: slow, bounded, and stable.
When an encounter with `j` starts, the vehicle flips one coin per built-in
meaning `m`, with probability `w_jm`; each coin that comes up heads routes
`j`'s signals into `m`'s pathway until the encounter ends.

Blue halos surround every source of one kind (`P` cycles which), and two
extra blue patches contain nothing else, so the learned response to blue can
be seen on its own. The GIF pairs blue with organic: once the wire has grown,
the vehicle lingers in an empty blue patch the way it lingers at food.

From 10–16 runs per pairing (20–30 simulated minutes each), learning on versus off:

| Blue paired with | Settled weight | Speed inside empty blue patches (off → on) |
|---|---|---|
| organic (lover) | ≈ 0.85 | 2.6 → 0.4, drifting inward in 5 of 5 runs that visited |
| light (coward) | ≈ 0.45 | 2.6 → 2.9–3.3 |
| temperature (explorer) | ≈ 0.3–0.4 | 2.6 → 1.7–2.5 |
| nothing (blue placed at random) | organic ≈ 0.4 | n/a |

The organic pairing gives a clear transferred response. The light and
temperature pairings change speed in the expected direction, but weakly, and
the difference in steering between crossed and uncrossed meanings is not
established: few runs revisit an empty patch after learning. The control isn't
a null result: randomly placed blue overlaps organic sources by chance, and the
wire learns that too.

Choices that depart from or go beyond the book:

- **Learning per encounter, not per frame.** Per frame, anything the vehicle
  lingers at gets learned far faster than anything it flees; in testing, the
  blue–organic wire saturated within a second.
- **One-way wires.** Braitenberg's Mnemotrix wire is symmetric; here each
  stimulus has its own switch, so `w_jm` and `w_mj` differ.
- **One pathway per meaning.** A stimulus routed into the lover pathway joins
  organic's input (the stronger signal wins) rather than applying the lover
  response a second time; stacking them stopped the vehicle for good.
- **Weaker lover than 3c and linear fields.** At 3c's gain the lover parks
  permanently, and a vehicle that stops exploring stops learning. Linear
  falloff leaves a usable blue signal in the outer ring of each halo.

*The 3c and 4b GIFs have a trail drawn on top to make the path easier to follow;
the scripts themselves don't draw one.*

---

## Running

```bash
pip install -r requirements.txt
python vehicle_2_sim.py
```

| Key | Action |
|---|---|
| `T` | toggle uncrossed / crossed (vehicles 2, 3 and 4a) |
| `R` | reset (vehicle 1: new random world) |
| click | move a source (vehicles 2, 3 and 4a) or light (vehicle 5) |
| `L` | remove / restore the memory self-loop (vehicle 5) |
| `F` | fast-forward on / off (vehicles 6 and 7) |
| `C` | switch between selection and the no-inheritance control (vehicle 6) |
| `P` | cycle what blue is paired with: organic, light, temperature, nothing (vehicle 7) |

Tested with Python 3.13, pygame 2.6 and pymunk 7.4.

## How the wheels work (vehicles 2–4b)

Each frame, both wheels are moved forward along the current heading by their
own speed. The new body position is the midpoint of the two wheels, and the new
heading is perpendicular to the line between them. Turning falls out of the
speed difference; no angular velocity is computed directly. Noise is added to
the wheel speeds (not the heading), so random turning also comes from the
kinematics.

## Not implemented

- **Vehicles 8–14:** space and movement, shapes, ideas, rules (Ergotrix wires,
  which learn sequences instead of co-occurrence), trains of thought,
  foresight, egotism and optimism.
