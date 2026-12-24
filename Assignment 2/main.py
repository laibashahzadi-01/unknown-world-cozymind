import argparse
import time

from abdullah_unknown_world import Action, DemoOracle, OracleClient, OracleError
from abdullah_unknown_world.config import load_config
from agents.explorer import choose_position, send_reports


def run_demo(steps, no_browser):
    with DemoOracle(max_steps=steps) as oracle:
        episode = oracle.reset()
        viewer_url = oracle.start_viewer(open_browser=not no_browser)
        print("LOCAL PRACTICE MODE — no Oracle server or credentials used.")
        print(f"Practice episode: {episode['episode_id']} · {episode['difficulty']}")
        print(f"Interactive 3D view: {viewer_url}")
        agents = oracle.register_agents(3)
        agent_ids = [agent.agent_id for agent in agents]
        observations = {
            observation.agent_id: observation
            for observation in oracle.step(observe_agent_ids=agent_ids).observations
        }

        for _ in range(steps):
            actions = []
            for agent in agents:
                observation = observations.get(agent.agent_id)
                if observation is None or observation.agent_destroyed:
                    continue
                actions.append(
                    Action(
                        agent.agent_id,
                        choose_position(observation, step_size=2.5),
                        observation.timestamp + 1,
                    )
                )
            if not actions:
                break

            result = oracle.step(
                actions,
                observe_agent_ids=[action.agent_id for action in actions],
            )
            observations.update(
                (observation.agent_id, observation)
                for observation in result.observations
            )
            status = oracle.status()
            print(
                f"Step {status['timestamp']:02d} | "
                f"agents active {status['active_agents']} | "
                f"destroyed {status['destroyed_agents']} | "
                f"sensor signals {sum(len(item.sensor_readings) for item in result.observations)}"
            )
            if not no_browser:
                time.sleep(0.45)

        print("Practice summary:", oracle.finish())
        print("Use --mode oracle when you are ready for the official campaign.")
        if not no_browser:
            print("Close the 3D browser tab to end this demo.")
            oracle.wait_for_viewer_close()


def run_oracle(steps):
    config = load_config("config.yaml")
    if any(
        not value or value.startswith("replace-with")
        for value in (config.base_url, config.team_id, config.api_key)
    ):
        raise ValueError(
            "Fill in config.yaml with the Oracle URL, team ID, and API key from your instructor."
        )

    with OracleClient(config.base_url, config.team_id, config.api_key, config.timeout) as oracle:
        while True:
            episode = oracle.reset()
            print(
                f"OFFICIAL RUN {episode['stage_number']}/{episode['stage_count']} "
                f"· {episode['difficulty']} · {episode['episode_id']}"
            )
            agents = oracle.register_agents(3)
            agent_ids = [agent.agent_id for agent in agents]
            observations = {
                observation.agent_id: observation
                for observation in oracle.step(observe_agent_ids=agent_ids).observations
            }

            for _ in range(steps):
                actions = []
                for agent in agents:
                    observation = observations.get(agent.agent_id)
                    if observation is None or observation.agent_destroyed:
                        continue
                    actions.append(
                        Action(
                            agent.agent_id,
                            choose_position(observation),
                            observation.timestamp + 1,
                        )
                    )
                if not actions:
                    break
                result = oracle.step(
                    actions,
                    observe_agent_ids=[action.agent_id for action in actions],
                )
                observations.update(
                    (observation.agent_id, observation)
                    for observation in result.observations
                )
                send_reports(oracle)
                print(
                    f"Step {result.observations[0].timestamp:02d} | "
                    f"destroyed {sum(item.agent_destroyed for item in result.observations)}"
                )

            summary = oracle.finish()
            print("Run summary:", summary)
            if summary["campaign_complete"]:
                break


def main():
    parser = argparse.ArgumentParser(description="Unknown World student team runner")
    parser.add_argument(
        "--mode",
        choices=("demo", "oracle"),
        default="demo",
        help="Run the offline 3D practice demo (default) or official Oracle campaign.",
    )
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--no-browser", action="store_true", help="Do not open the local 3D view.")
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps must be positive.")
    try:
        if args.mode == "demo":
            run_demo(args.steps, args.no_browser)
        else:
            run_oracle(args.steps)
    except (OSError, ValueError, OracleError) as exc:
        parser.exit(1, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
