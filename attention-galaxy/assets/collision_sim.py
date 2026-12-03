import os
import numpy as np

FRAMES = 32
PARTICLES_PER_DISK = 6000
CORE_MASS = 1.0
SOFTENING = 0.25
PERICENTER = 2.5
START_DISTANCE = 4.2
ECCENTRICITY = 0.4
DISK_INNER = 0.35
DISK_OUTER = 1.5
TILT_B_DEGREES = 50.0
TIME_SPAN = 46.0
STEP = 0.01
OUTPUT = os.path.expanduser("~/.cache/galaxy-bake/collision/collision.npz")


def relative_orbit():
    total = 2 * CORE_MASS
    semi_latus = PERICENTER * (1 + ECCENTRICITY)
    cos_true = (semi_latus / START_DISTANCE - 1) / ECCENTRICITY
    true_anomaly = -np.arccos(np.clip(cos_true, -1, 1))
    speed_scale = np.sqrt(total / semi_latus)
    radial = speed_scale * ECCENTRICITY * np.sin(true_anomaly)
    tangential = speed_scale * (1 + ECCENTRICITY * np.cos(true_anomaly))
    c, s = np.cos(true_anomaly), np.sin(true_anomaly)
    position = START_DISTANCE * np.array([c, s, 0.0])
    velocity = np.array([radial * c - tangential * s, radial * s + tangential * c, 0.0])
    return position, velocity


def rotation_about_x(degrees):
    a = np.radians(degrees)
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def make_disk(rng, count, tilt_degrees, core_position, core_velocity):
    radius = np.sqrt(rng.uniform(DISK_INNER**2, DISK_OUTER**2, count))
    angle = rng.uniform(0, 2 * np.pi, count)
    flat = np.stack([radius * np.cos(angle), radius * np.sin(angle), np.zeros(count)], axis=1)
    speed = np.sqrt(CORE_MASS * radius**2 / (radius**2 + SOFTENING**2) ** 1.5)
    circular = np.stack([-np.sin(angle), np.cos(angle), np.zeros(count)], axis=1) * speed[:, None]
    rot = rotation_about_x(tilt_degrees)
    return flat @ rot.T + core_position, circular @ rot.T + core_velocity


def acceleration(points, cores):
    total = np.zeros_like(points)
    for core in cores:
        delta = core - points
        dist2 = (delta**2).sum(axis=1) + SOFTENING**2
        total += CORE_MASS * delta / dist2[:, None] ** 1.5
    return total


def core_acceleration(a, b):
    delta = b - a
    dist2 = (delta**2).sum() + SOFTENING**2
    return CORE_MASS * delta / dist2**1.5


def main():
    rng = np.random.default_rng(7)
    rel_pos, rel_vel = relative_orbit()
    core_a, core_b = rel_pos / 2, -rel_pos / 2
    vel_a, vel_b = rel_vel / 2, -rel_vel / 2
    pos_a, ve_a = make_disk(rng, PARTICLES_PER_DISK, 0.0, core_a, vel_a)
    pos_b, ve_b = make_disk(rng, PARTICLES_PER_DISK, TILT_B_DEGREES, core_b, vel_b)
    points = np.concatenate([pos_a, pos_b])
    velocity = np.concatenate([ve_a, ve_b])
    labels = np.concatenate([np.zeros(PARTICLES_PER_DISK), np.ones(PARTICLES_PER_DISK)]).astype(np.uint8)

    steps = int(TIME_SPAN / STEP)
    save_at = set(np.linspace(0, steps, FRAMES).astype(int).tolist())
    saved_points, saved_cores = [], []
    acc = acceleration(points, (core_a, core_b))
    acc_a = core_acceleration(core_a, core_b)
    acc_b = -acc_a
    for step in range(steps + 1):
        if step in save_at:
            saved_points.append(points.astype(np.float32).copy())
            saved_cores.append(np.stack([core_a, core_b]).astype(np.float32))
        velocity += 0.5 * STEP * acc
        vel_a += 0.5 * STEP * acc_a
        vel_b += 0.5 * STEP * acc_b
        points += STEP * velocity
        core_a += STEP * vel_a
        core_b += STEP * vel_b
        acc = acceleration(points, (core_a, core_b))
        acc_a = core_acceleration(core_a, core_b)
        acc_b = -acc_a
        velocity += 0.5 * STEP * acc
        vel_a += 0.5 * STEP * acc_a
        vel_b += 0.5 * STEP * acc_b

    frames = np.stack(saved_points[:FRAMES])
    cores = np.stack(saved_cores[:FRAMES])
    centre = (cores.mean(axis=1, keepdims=True))
    frames = frames - centre
    cores = cores - centre
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    np.savez_compressed(OUTPUT, positions=frames, labels=labels, cores=cores)
    reach = np.percentile(np.abs(frames[..., :2]), 99.5, axis=(1, 2))
    print(OUTPUT, frames.shape, "reach", np.round(reach, 1))


if __name__ == "__main__":
    main()
