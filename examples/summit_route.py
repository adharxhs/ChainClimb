"""Action-only routes through the towers, starting from reset."""

from chainclimb import Action


WAIT = Action()
RUN = Action(1)
JUMP = Action(1, True)


def play_phases(phases):
    for steps, left, right in phases:
        yield from ((left, right),) * steps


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
    yield from play_phases((
        (28, RUN, RUN), (3, WAIT, RUN), (9, WAIT, JUMP),
        (12, WAIT, RUN), (6, RUN, WAIT), (9, JUMP, WAIT),
        (23, RUN, WAIT), (14, RUN, RUN), (12, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (9, RUN, WAIT),
        (3, WAIT, RUN), (9, WAIT, JUMP), (18, WAIT, RUN),
        (17, RUN, RUN), (6, RUN, WAIT), (3, WAIT, WAIT),
        (9, WAIT, JUMP), (10, WAIT, RUN), (5, RUN, WAIT),
        (9, JUMP, WAIT), (18, RUN, WAIT), (25, RUN, RUN),
        (7, WAIT, RUN), (3, WAIT, WAIT), (9, JUMP, WAIT),
        (7, RUN, WAIT), (5, WAIT, RUN), (1, WAIT, WAIT),
        (9, WAIT, JUMP), (18, WAIT, RUN), (15, RUN, RUN),
        (9, RUN, WAIT), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (9, WAIT, RUN), (4, RUN, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (27, RUN, RUN), (7, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (9, RUN, WAIT),
        (2, WAIT, RUN), (1, WAIT, WAIT), (9, WAIT, JUMP),
        (18, WAIT, RUN), (17, RUN, RUN), (5, RUN, WAIT),
        (3, WAIT, WAIT), (9, WAIT, JUMP), (9, WAIT, RUN),
        (4, RUN, WAIT), (1, WAIT, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (24, RUN, RUN), (8, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (6, RUN, WAIT),
        (3, WAIT, RUN), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (18, WAIT, RUN), (10, RUN, RUN),
    ))


def tower_02_actions():
    yield from play_phases((
        (20, RUN, RUN), (3, WAIT, RUN), (9, WAIT, JUMP),
        (12, WAIT, RUN), (6, RUN, WAIT), (9, JUMP, WAIT),
        (23, RUN, WAIT), (14, RUN, RUN), (12, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (16, RUN, WAIT),
        (9, WAIT, JUMP), (18, WAIT, RUN), (21, RUN, RUN),
        (1, RUN, WAIT), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (13, WAIT, RUN), (4, RUN, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (22, RUN, RUN), (9, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (7, RUN, WAIT),
        (3, WAIT, RUN), (9, WAIT, JUMP), (18, WAIT, RUN),
        (20, RUN, RUN), (8, RUN, WAIT), (3, WAIT, WAIT),
        (9, WAIT, JUMP), (13, WAIT, RUN), (4, RUN, WAIT),
        (9, JUMP, WAIT), (18, RUN, WAIT), (26, RUN, RUN),
        (8, WAIT, RUN), (3, WAIT, WAIT), (9, JUMP, WAIT),
        (9, RUN, WAIT), (2, WAIT, RUN), (3, WAIT, WAIT),
        (9, WAIT, JUMP), (18, WAIT, RUN), (21, RUN, RUN),
        (3, WAIT, RUN), (9, WAIT, JUMP), (12, WAIT, RUN),
        (6, RUN, WAIT), (9, JUMP, WAIT), (23, RUN, WAIT),
        (16, RUN, RUN), (13, WAIT, RUN), (3, WAIT, WAIT),
        (9, JUMP, WAIT), (8, RUN, WAIT), (3, WAIT, RUN),
        (9, WAIT, JUMP), (18, WAIT, RUN), (21, RUN, RUN),
        (8, RUN, WAIT), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (8, WAIT, RUN), (5, RUN, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (25, RUN, RUN), (8, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (8, RUN, WAIT),
        (2, WAIT, RUN), (1, WAIT, WAIT), (9, WAIT, JUMP),
        (18, WAIT, RUN), (13, RUN, RUN),
    ))


def tower_03_actions():
    # Close the gap between climbers before the first synchronized takeoff.
    yield from ((RUN, WAIT),) * 12
    for run_up, landing in ((10, 28), (10, 29), (0, 29), (12, 29), (3, 27)):
        yield from ((RUN, RUN),) * run_up
        yield from ((JUMP, JUMP),) * 9
        yield from ((RUN, RUN),) * (landing - 9)

    yield from play_phases((
        (10, RUN, RUN), (9, WAIT, RUN), (9, WAIT, JUMP),
        (12, WAIT, RUN), (6, RUN, WAIT), (9, JUMP, WAIT),
        (23, RUN, WAIT), (16, RUN, RUN), (10, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (9, RUN, WAIT),
        (2, WAIT, RUN), (9, WAIT, JUMP), (18, WAIT, RUN),
        (16, RUN, RUN), (7, RUN, WAIT), (3, WAIT, WAIT),
        (9, WAIT, JUMP), (8, WAIT, RUN), (5, RUN, WAIT),
        (2, WAIT, WAIT), (9, JUMP, WAIT), (18, RUN, WAIT),
        (17, RUN, RUN), (8, WAIT, RUN), (3, WAIT, WAIT),
        (9, JUMP, WAIT), (9, RUN, WAIT), (4, WAIT, RUN),
        (9, WAIT, JUMP), (18, WAIT, RUN), (23, RUN, RUN),
        (8, RUN, WAIT), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (6, WAIT, RUN), (3, RUN, WAIT), (1, WAIT, WAIT),
        (9, JUMP, WAIT), (18, RUN, WAIT), (21, RUN, RUN),
        (7, WAIT, RUN), (3, WAIT, WAIT), (9, JUMP, WAIT),
        (9, RUN, WAIT), (3, WAIT, RUN), (9, WAIT, JUMP),
        (18, WAIT, RUN), (28, RUN, RUN), (3, WAIT, RUN),
        (9, WAIT, JUMP), (12, WAIT, RUN), (6, RUN, WAIT),
        (9, JUMP, WAIT), (23, RUN, WAIT), (16, RUN, RUN),
        (12, WAIT, RUN), (3, WAIT, WAIT), (9, JUMP, WAIT),
        (7, RUN, WAIT), (5, WAIT, RUN), (9, WAIT, JUMP),
        (18, WAIT, RUN), (23, RUN, RUN), (8, RUN, WAIT),
        (3, WAIT, WAIT), (9, WAIT, JUMP), (5, WAIT, RUN),
        (3, RUN, WAIT), (5, WAIT, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (23, RUN, RUN), (9, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (7, RUN, WAIT),
        (3, WAIT, RUN), (4, WAIT, WAIT), (9, WAIT, JUMP),
        (18, WAIT, RUN), (18, RUN, RUN), (8, RUN, WAIT),
        (3, WAIT, WAIT), (9, WAIT, JUMP), (7, WAIT, RUN),
        (5, RUN, WAIT), (3, WAIT, WAIT), (9, JUMP, WAIT),
        (18, RUN, WAIT), (20, RUN, RUN), (10, WAIT, RUN),
        (3, WAIT, WAIT), (9, JUMP, WAIT), (4, RUN, WAIT),
        (4, WAIT, RUN), (3, WAIT, WAIT), (9, WAIT, JUMP),
        (18, WAIT, RUN), (18, RUN, RUN),
    ))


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
