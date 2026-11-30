"""Measure headless controller decisions, including observation encoding."""

from contextlib import ExitStack
import os
from pathlib import Path
import platform
from time import perf_counter

from .simulation import Action, ChainClimb, TICKS_PER_STEP


def machine_details():
    cpu = platform.processor() or platform.machine()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "system": platform.platform(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
    }


def benchmark(level, environments, steps):
    if environments < 1 or steps < 1:
        raise ValueError("environments and steps must be positive")
    idle = (Action(), Action())
    with ExitStack() as stack:
        worlds = [stack.enter_context(ChainClimb(level)) for _ in range(environments)]
        for seed, world in enumerate(worlds):
            world.reset(seed=seed)
        start = perf_counter()
        for _ in range(steps):
            for seed, world in enumerate(worlds):
                _, _, terminated, truncated, _ = world.step(idle)
                if terminated or truncated:
                    world.reset(seed=seed)
        elapsed = perf_counter() - start
    decisions = environments * steps
    return {
        "level": level,
        "environments": environments,
        "controller_steps": decisions,
        "physics_ticks": decisions * TICKS_PER_STEP,
        "seconds": elapsed,
        "steps_per_second": decisions / elapsed,
        "machine": machine_details(),
    }
