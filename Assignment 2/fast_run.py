"""Official runner: resumes the running episode and reuses agents already alive."""
import json
import os
import time

from abdullah_unknown_world import Action, OracleClient, OracleError, OracleRequestError
from abdullah_unknown_world.config import load_config
from agents import explorer

AGENTS = 4      # more agents cover more ground per step
STEP = 5.0      # lower to 2.5 if the Oracle rejects moves
MAX_STEPS = 500


def living_agents(oracle):
    alive = []
    for number in range(60):
        try:
            seen = oracle.observe(f"agent_{number:03d}")
        except OracleRequestError:
            break  # no more registered agents
        if not seen.agent_destroyed:
            alive.append(seen)
            if len(alive) == AGENTS:
                break
    return alive


def main():
    config = load_config("config.yaml")
    with OracleClient(config.base_url, config.team_id, config.api_key, config.timeout) as oracle:
        episode = oracle.reset()
        name = f"found-{episode['episode_id']}.json"
        print(f"STAGE {episode.get('stage_number')}/{episode.get('stage_count')} {episode.get('difficulty')}")
        found = []
        if os.path.exists(name):
            with open(name) as file:
                found = json.load(file)
        for point in found:  # do not report these again
            explorer.tracks.append({"rays": [], "point": tuple(point), "done": True, "sent": [point], "seen": 0})

        observations = {o.agent_id: o for o in living_agents(oracle)}
        missing = AGENTS - len(observations)
        if missing:
            ids = [a.agent_id for a in oracle.register_agents(missing)]
            observations.update((o.agent_id, o) for o in oracle.step(observe_agent_ids=ids).observations)

        errors = 0
        while True:
            actions = [Action(i, explorer.choose_position(o, STEP), o.timestamp + 1)
                       for i, o in observations.items() if not o.agent_destroyed]
            if not actions or max(a.timestamp for a in actions) > MAX_STEPS:
                break
            started = time.time()
            try:
                result = oracle.step(actions, observe_agent_ids=[a.agent_id for a in actions])
                errors = 0
            except OracleRequestError as exc:
                errors += 1
                print("Step rejected:", exc)
                if errors > 3:
                    raise
                observations = {i: oracle.observe(i) for i in observations}
                continue
            print(f"  step took {time.time() - started:.1f}s")
            observations.update((o.agent_id, o) for o in result.observations)
            explorer.send_reports(oracle)
            for track in explorer.tracks:
                if track["done"] and list(track["point"]) not in found:
                    found.append(list(track["point"]))
            with open(name, "w") as file:
                json.dump(found, file)

            now = result.observations[0].timestamp
            if now % 5 == 0:
                status = oracle.status()
                got, total = status.get("discovered_count"), status.get("total_beacons")
                print(f"Step {now} | found {got}/{total} | destroyed {status.get('destroyed_agents')}")
                signals = sum(len(o.sensor_readings) for o in result.observations)
                located = sum(1 for t in explorer.tracks if t["point"])
                first = result.observations[0]
                print(f"  CHECK signals={signals} tracks={len(explorer.tracks)} located={located} "
                      f"world={first.world_dimensions} "
                      f"positions={[tuple(round(v) for v in o.own_position) for o in result.observations]}")
                if (total and got >= total) or (status.get("destroyed_agents") or 0) >= 7:
                    break
        print("Run summary:", oracle.finish())


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, OracleError) as exc:
        raise SystemExit(f"Error: {exc}\nRun the same command again to resume.")