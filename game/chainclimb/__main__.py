"""Command-line entry points for play, replay and benchmarking."""

import argparse
import json

from .benchmark import benchmark
from .controllers import RecordedController, import_controller
from .replay import Replay, verify_replay
from .simulation import ChainClimb


def positive_integer(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def parser():
    cli = argparse.ArgumentParser(prog="chainclimb")
    commands = cli.add_subparsers(dest="command", required=True)
    play = commands.add_parser("play", help="launch local co-op")
    play.add_argument("--level", default="tower_01")
    play.add_argument("--seed", type=int, default=42)
    play.add_argument("--max-steps", type=positive_integer,
                      help="decision limit (default: 3600 for fixed towers, unlimited for tower_04)")
    mode = play.add_mutually_exclusive_group()
    mode.add_argument("--practice", action="store_true")
    mode.add_argument("--record", metavar="PATH")
    for player in ("p1", "p2"):
        source = play.add_mutually_exclusive_group()
        source.add_argument(f"--{player}", metavar="MODULE:CALLABLE")
        source.add_argument(f"--{player}-replay", metavar="PATH",
                            help="take this slot's actions from a recording")

    rollouts = commands.add_parser("rollouts", help="watch many training environments live")
    rollouts.add_argument("--level", default="tower_01")
    rollouts.add_argument("--seed", type=int, default=42)
    rollouts.add_argument("--environments", type=positive_integer, default=32)
    rollouts.add_argument("--tiles", type=positive_integer, choices=range(1, 25),
                          metavar="1–24", default=12, help="visible environments per page")
    rollouts.add_argument("--fps", type=positive_integer, default=30)
    rollouts.add_argument("--max-steps", type=positive_integer, default=3600)
    rollouts.add_argument("--policy", metavar="MODULE:CALLABLE", help="batched action policy")
    rollouts.add_argument("--on-step", metavar="MODULE:CALLABLE", help="training transition callback")

    replay = commands.add_parser("replay", help="verify and optionally watch a recording")
    replay.add_argument("path")
    replay.add_argument("--watch", action="store_true")
    bench = commands.add_parser("benchmark", help="measure headless decision throughput")
    bench.add_argument("--level", default="tower_01")
    bench.add_argument("--environments", type=positive_integer, default=8)
    bench.add_argument("--steps", type=positive_integer, default=1000,
                       help="controller decisions per environment")
    return cli


def run(args):
    if args.command == "benchmark":
        print(json.dumps(benchmark(args.level, args.environments, args.steps), indent=2))
    elif args.command == "rollouts":
        from .rollout_view import run_rollouts

        run_rollouts(args.level, args.environments, seed=args.seed, max_steps=args.max_steps,
                     tiles=min(args.tiles, args.environments), fps=args.fps,
                     policy=import_controller(args.policy) if args.policy else None,
                     on_step=import_controller(args.on_step) if args.on_step else None)
    elif args.command == "replay":
        replay = Replay.load(args.path)
        report = verify_replay(replay)
        print(f"Verified {report.steps} decisions and {report.checks} checks. Outcome: {report.outcome}.")
        if args.watch:
            from .local import run_local

            config = replay.config
            with ChainClimb(config["level"], max_steps=config["max_steps"]) as env:
                run_local(env, seed=config["seed"], replay=replay)
    else:
        from .local import run_local

        sources = []
        for slot, (spec, path) in enumerate(((args.p1, args.p1_replay), (args.p2, args.p2_replay))):
            source = None
            if spec:
                source = import_controller(spec)
            elif path:
                source = RecordedController(Replay.load(path), slot)
            sources.append(source)
        with ChainClimb(args.level, max_steps=args.max_steps, practice=args.practice) as env:
            run_local(env, tuple(sources), seed=args.seed, record_path=args.record)


def main(argv=None):
    cli = parser()
    try:
        run(cli.parse_args(argv))
    except (ValueError, OSError, ImportError, AttributeError) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
