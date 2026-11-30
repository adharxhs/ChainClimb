"""Action-only routes through the towers, starting from reset."""

from chainclimb import Action


def summit_actions():
    phases = (
        (11, 1, 1, ()), (13, 1, 1, (1,)), (15, 1, 1, (0,)),
        (12, 1, 1, ()), (12, 1, 1, (1,)), (16, 1, 1, (0,)),
        (1, 1, 1, ()), (12, 1, 1, (1,)), (16, 1, 1, (0,)),
        (1, 1, 1, ()), (12, 1, 1, (1,)), (17, 1, 1, (0,)),
        (21, 1, 1, ()), (13, 0, 1, ()), (28, 0, 0, ()),
        (36, -1, -1, (0, 1)), (24, 1, 1, (0, 1)),
        (10, 1, 1, ()), (22, 1, 1, (0, 1)), (20, 1, 1, (0, 1)),
        (23, 1, 1, (0, 1)), (25, 1, 1, (0, 1)), (20, 0, 1, (1,)),
        (10, 1, 1, ()), (15, 1, 1, (0, 1)),
    )
    for count, left, right, jump in phases:
        for index in range(count):
            yield Action(left, index == 0 and 0 in jump), Action(right, index == 0 and 1 in jump)
    yield from gate_exchanges(((28, 3), (68, 3), (74, 3), (76, 3)), finish=45)


def tower_02_actions():
    yield from gate_exchanges(((20, 3), (66, 3), (73, 3), (75, 3), (73, 3)), finish=51)


def tower_03_actions():
    # Close the gap between climbers before the first synchronized takeoff.
    yield from ((Action(1), Action()),) * 12
    moves = (Action(1), Action(1))
    held_jump = (Action(1, True), Action(1, True))
    for run_up, landing in ((10, 28), (10, 29), (0, 29), (12, 29), (3, 29)):
        yield from (moves,) * run_up
        yield from (held_jump,) * 9
        yield from (moves,) * (landing - 9)
    yield from gate_exchanges(
        ((8, 9), (67, 3), (73, 3), (75, 3), (79, 3), (80, 3)), finish=52,
    )


def gate_exchanges(timings, *, finish):
    wait, right, jump = Action(), Action(1), Action(1, True)
    for holder, (run_up, settle) in enumerate(timings):
        yield from ((right, right),) * run_up
        # The leader jumps while the trailing climber holds the plate.
        # Then the leader waits at the landing while the holder follows.
        for length, hold_action, lead_action in (
            (settle, wait, right), (9, wait, jump), (12, wait, right),
            (6, right, wait), (9, jump, wait), (23, right, wait),
        ):
            actions = (lead_action, hold_action) if holder % 2 else (hold_action, lead_action)
            yield from (actions,) * length
    yield from ((right, right),) * finish


ROUTES = {"tower_01": summit_actions, "tower_02": tower_02_actions, "tower_03": tower_03_actions}


def main():
    import argparse

    from chainclimb import ChainClimb
    from chainclimb.replay import Recorder, verify_replay

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="path for the new recording")
    parser.add_argument("--level", choices=ROUTES, default="tower_01")
    args = parser.parse_args()
    with ChainClimb(args.level) as env:
        env.reset(seed=42)
        recorder = Recorder(env)
        for actions in ROUTES[args.level]():
            result = env.step(actions)
            recorder.append(actions, result)
            if result[2] or result[3]:
                break
        replay = recorder.finish()
    report = verify_replay(replay)
    if report.outcome != "summit":
        parser.exit(1, f"Route ended with {report.outcome}, expected summit.\n")
    replay.save(args.output)
    print(f"Saved {report.steps} decisions and {report.checks} state checks to {args.output}.")


if __name__ == "__main__":
    main()
