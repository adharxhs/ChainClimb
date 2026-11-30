"""An action-only route through tower_01, starting from reset."""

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
    # Run-ups for the upper terraces, in traversal order. Each is followed
    # by a synchronized jump and a landing on the next terrace.
    run_ups = (20, 4, 8, 11, 0, 6, 0, 10, 5, 0, 10, 10, 5, 5, 5, 16, 4, 6)
    for run_up in run_ups:
        if run_up:
            phases += ((run_up, 1, 1, ()),)
        phases += ((25, 1, 1, (0, 1)),)
    phases += ((2, 1, 1, ()),)

    for count, left, right, jump in phases:
        for index in range(count):
            yield Action(left, index == 0 and 0 in jump), Action(right, index == 0 and 1 in jump)


def main():
    import argparse

    from chainclimb import ChainClimb
    from chainclimb.replay import Recorder, verify_replay

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="path for the new recording")
    args = parser.parse_args()
    with ChainClimb("tower_01") as env:
        env.reset(seed=42)
        recorder = Recorder(env)
        for actions in summit_actions():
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
