import math
import random
import time

import httpx
from abdullah_unknown_world import OracleClient, OracleConnectionError, OracleError, OracleTimeoutError

visited, targets, ages, last_time, trail = set(), {}, {}, {}, {}
tracks, reports, cache = [], [], {}   # shared by all agents: one track per suspected beacon
_request = OracleClient._request


def _retry_request(self, method, path, **kwargs):
    for attempt in range(5):
        try:
            return _request(self, method, path, **kwargs)
        except (OracleConnectionError, OracleTimeoutError) as exc:
            # resend only if repeating is harmless, or the request never left this computer
            harmless = method == "GET" or path.endswith("/step")
            if attempt == 4 or not (harmless or isinstance(exc.__cause__, httpx.ConnectError)):
                raise
            print(f"Connection lost, retrying in {2 ** attempt}s...")
            time.sleep(2 ** attempt)


OracleClient._request = _retry_request


def toward(a, b):
    v = [q - p for p, q in zip(a, b)]
    n = math.hypot(*v) or 1.0
    return [c / n for c in v]


def angle(u, v):
    n = math.hypot(*u) * math.hypot(*v) or 1.0
    return math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(u, v)) / n)))


def det(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def triangulate(rays):
    """Least-squares meeting point of the direction lines, or None if unclear."""
    if len(rays) < 3:
        return None
    a, b = [[0.0] * 3 for _ in range(3)], [0.0] * 3
    for p, d in rays:
        for i in range(3):
            for j in range(3):
                w = (i == j) - d[i] * d[j]
                a[i][j] += w
                b[i] += w * p[j]
    base = det(a)
    if base < 0.02 * len(rays) ** 3:  # lines nearly parallel
        return None
    point = [det([[b[r] if c == k else a[r][c] for c in range(3)] for r in range(3)]) / base
             for k in range(3)]
    if sum(angle(d, toward(p, point)) for p, d in rays) / len(rays) > 0.3:
        return None
    return tuple(point)


rays = []      # (time, position, direction) from all agents
rejected = []  # estimates the Oracle refused


def miss(point, ray):
    """Angle between a sensor direction and the direction to a point."""
    return angle(ray[2], toward(ray[1], point))


def meeting(a, b):
    """Point halfway between two direction lines, if they nearly cross."""
    w = [p - q for p, q in zip(a[1], b[1])]
    k = sum(x * y for x, y in zip(a[2], b[2]))
    den = 1 - k * k
    if den < 0.03:
        return None
    d = sum(x * y for x, y in zip(a[2], w))
    e = sum(x * y for x, y in zip(b[2], w))
    s, t = (k * e - d) / den, (e - k * d) / den
    if not (0 < s < 45 and 0 < t < 45):
        return None
    p = [o + s * v for o, v in zip(a[1], a[2])]
    q = [o + t * v for o, v in zip(b[1], b[2])]
    return tuple((i + j) / 2 for i, j in zip(p, q)) if math.dist(p, q) < 5 else None


def estimates(now, limits):
    """Find the points that many recent lines agree on (RANSAC), best first."""
    pool = [r for r in rays if now - r[0] <= 80]
    found = []
    rng = random.Random(now)
    while len(pool) >= 4 and len(found) < 6:
        best, support = None, []
        newest = pool[-60:]
        for _ in range(120):
            point = meeting(rng.choice(newest), rng.choice(pool))
            if not point or not all(0 <= v <= m for v, m in zip(point, limits)):
                continue
            near = [r for r in pool if math.dist(point, r[1]) < 45 and miss(point, r) < 0.17]
            if len(near) > len(support):
                best, support = point, near
        if len(support) < 4:
            break
        refined = triangulate([(r[1], r[2]) for r in support])
        if refined and all(0 <= v <= m for v, m in zip(refined, limits)):
            best = refined
        found.append((best, support))
        pool = [r for r in pool if r not in support]
    return found


def choose_position(observation, step_size=2.5):
    """Follow beacon signals, explore new areas, avoid threats and obstacles."""
    agent, now = observation.agent_id, observation.timestamp
    if now < last_time.get(agent, 0):  # new episode
        for memory in (visited, targets, ages, last_time, trail, tracks, reports, rays, rejected, cache):
            memory.clear()
    last_time[agent] = now

    pos = tuple(observation.own_position)
    limits = observation.world_dimensions
    trail.setdefault(agent, []).append(pos)

    def along(signal, reach):  # signal -> rough 3D point
        d = reach * (1 - signal.signal_strength)
        return tuple(min(max(p + d * v, 0), m)
                     for p, v, m in zip(pos, signal.estimated_direction, limits))

    mine = []
    for reading in observation.sensor_readings:
        ray = (now, pos, tuple(reading.estimated_direction))
        if any(miss(t["point"], ray) < 0.25 and math.dist(pos, t["point"]) < 45
               for t in tracks if t["done"]):
            continue  # already found
        rays.append(ray)
        mine.append((reading.signal_strength, ray[2]))

    if cache.get("time") != now:  # solve once per step
        cache.update(time=now, list=estimates(now, limits))
    for point, support in cache["list"]:
        close = min(math.dist(point, r[1]) for r in support)
        spread = max(angle(support[0][2], r[2]) for r in support)
        if (len(support) >= 6 and close < 16 and spread > 0.35
                and all(math.dist(point, t["point"]) > 8 for t in tracks if t["done"])
                and all(math.dist(point, p) > 5 for p in rejected)
                and now - cache.get("sent", -9) >= 3):
            cache["sent"] = now
            track = {"rays": [], "point": point, "done": True, "sent": [point], "seen": 0}
            tracks.append(track)
            reports.append((agent, point, track))

    size = max(limits[0], limits[2]) / 6
    heights = (0.2, 0.5, 0.8)  # search low, middle and high
    cells = [(i, j, k) for i in range(6) for j in range(6) for k in range(3)
             if (i + 0.5) * size <= limits[0] and (j + 0.5) * size <= limits[2]]
    visited.add((int(pos[0] // size), int(pos[2] // size),
                 min(2, int(3 * pos[1] / limits[1]))))

    others = [t for a, t in targets.items() if a != agent]

    def goal(point):
        return point

    free_beacons = [p for p, _ in cache["list"]
                    if all(math.dist(p, o) >= 8 for o in others)
                    and all(math.dist(p, t["point"]) > 8 for t in tracks if t["done"])
                    and all(math.dist(p, q) > 5 for q in rejected) and math.dist(pos, p) > 3]
    if not free_beacons and mine:  # home in on the strongest signal, slightly sideways
        d = max(mine)[1]
        side = 4 if now // 4 % 2 else -4
        point = tuple(min(max(pos[i] + 9 * d[i] + side * (d[2], 0, -d[0])[i], 0), limits[i])
                      for i in range(3))
        if all(math.dist(point, o) >= 8 for o in others):
            free_beacons = [point]
    target = targets.get(agent)
    ages[agent] = ages.get(agent, 0) + 1

    if free_beacons:
        target = min(free_beacons, key=lambda b: math.dist(pos, b))
        ages[agent] = 0
    else:
        reached = target is None or math.dist(pos, target) < size / 2
        if reached or ages[agent] > 20:
            def centre(c):
                return ((c[0] + 0.5) * size, limits[1] * heights[c[2]], (c[1] + 0.5) * size)
            free = [c for c in cells if c not in visited and centre(c) not in others]
            if not free:
                visited.clear()
                free = cells

            def score(c):
                spread = min((math.dist(centre(c), o) for o in others), default=0)
                return math.dist(pos, centre(c)) - 0.5 * spread

            best = min(free, key=score)
            visited.add(best)
            target = centre(best)
            ages[agent] = 0
    targets[agent] = target

    threats = [(along(t, 22), t.signal_strength) for t in observation.threat_signals]

    def safe(point, margin):
        if any(v < 0 or v > m for v, m in zip(point, limits)):
            return False
        for k in (0.25, 0.5, 0.75, 1.0):
            p = [a + (b - a) * k for a, b in zip(pos, point)]
            for o in observation.nearby_obstacles:
                if all(abs(p[i] - o["center"][i]) <= o["size"][i] / 2 + margin for i in range(3)):
                    return False
        return True

    moves = []
    for dy in (-1, 0, 1):
        for k in range(16):
            v = (math.cos(k * math.pi / 8), dy * 0.8, math.sin(k * math.pi / 8))
            n = math.hypot(*v)
            moves.append(tuple(p + step_size * c / n for p, c in zip(pos, v)))
    moves += [(pos[0], pos[1] + step_size, pos[2]), (pos[0], pos[1] - step_size, pos[2])]

    def cost(point):
        danger = sum(max(0, 9 - math.dist(point, t)) for t, _ in threats)
        repeats = sum(math.dist(point, p) < step_size * 0.75 for p in trail[agent][-8:])
        return math.dist(point, target) + 4 * danger + 2 * repeats

    for margin in (0.75, 0.0):
        options = [m for m in moves if safe(m, margin)]
        if options:
            return min(options, key=cost)
    return pos


def send_reports(oracle):
    """Report estimated beacons to the Oracle and tell the other agents."""
    while reports:
        agent, point, track = reports.pop(0)
        print(f"{agent} estimates a beacon near {tuple(round(v) for v in point)}")
        if not hasattr(oracle, "report_discovery"):  # demo has no reporting
            continue
        try:
            reply = oracle.report_discovery(agent, point)
            print("Discovery reply:", reply)
            if not reply.get("accepted"):
                rejected.append(point)
                tracks.remove(track)
            oracle.communicate(agent, {"estimate": list(point)})
        except OracleError as exc:
            print("Report failed, will try again:", exc)
            tracks.remove(track)