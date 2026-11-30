"""Seeded platform generator and bounded terrain window for the endless tower."""

from collections import deque
from dataclasses import dataclass
from random import Random


LOOK_AHEAD = 620
KEEP_BEHIND = 600
FALL_DEPTH = 150
GATE_SPACING = 2000


@dataclass(frozen=True, slots=True)
class Section:
    index: int
    platform: tuple[int, int, int, int]
    recovery: tuple[int, int, int, int] | None = None
    gate: dict | None = None

    def terrain(self):
        yield self.platform
        if self.recovery is not None:
            yield self.recovery


class EndlessTower:
    def __init__(self, seed, launch_platform, start_x):
        self._random = Random(0 if seed is None else seed)
        self._sections = deque()
        self._frontier = Section(0, launch_platform)
        self._start_x = start_x
        self._furthest = start_x
        self.sections_cleared = 0
        self._next_gate_x = start_x + GATE_SPACING

    @property
    def distance(self):
        return self._furthest - self._start_x

    def _next_section(self):
        previous = self._frontier
        index = previous.index + 1
        tier = min(index // 4, 4)
        _, _, edge, altitude = previous.platform
        gap = self._random.randint(43 + tier * 3, 51 + tier * 4)
        width = self._random.randint(146, 198)
        rise = self._random.randint(22 + tier * 3, 30 + tier * 3)
        if previous.gate is not None:
            gap = self._random.randint(17, 22)
            rise = self._random.randint(35, 42)
        elif index % 5 == 0:
            rise = self._random.randint(-24, -12)
        left, top = edge + gap, altitude + rise
        platform = (left, top - 44, left + width, top)
        recovery = None
        if index % 3 == 0:
            recovery_top = min(top, altitude) - 55
            recovery = (edge + 4, recovery_top - 18, left - 4, recovery_top)
        gate = None
        if platform[2] >= self._next_gate_x:
            gate_x = platform[2]
            gate = {
                "barrier": (gate_x, top - 190, gate_x + 25, top + 250),
                "plate": (gate_x - 69, top + 1, gate_x - 28, top + 33),
                "approach": (gate_x - 38, top + 19, gate_x - 2, top + 102),
                "jump": True,
            }
            self._next_gate_x += GATE_SPACING
        return Section(index, platform, recovery, gate)

    def advance(self, trailing_x, leading_x):
        """Return terrain changes, new gates, and the number of sections reached."""
        added = []
        retired = []
        gates = []
        if not self._sections:
            self._sections.append(self._frontier)
            added.extend(self._frontier.terrain())
        while self._frontier.platform[2] < leading_x + LOOK_AHEAD:
            self._frontier = self._next_section()
            self._sections.append(self._frontier)
            added.extend(self._frontier.terrain())
            if self._frontier.gate is not None:
                gates.append(self._frontier.gate)

        self._furthest = max(self._furthest, trailing_x)
        previous = self.sections_cleared
        for section in self._sections:
            if section.platform[0] > self._furthest:
                break
            self.sections_cleared = max(self.sections_cleared, section.index)

        while self._sections[0].platform[2] < self._furthest - KEEP_BEHIND:
            retired.extend(self._sections.popleft().terrain())
        return added, retired, gates, self.sections_cleared - previous

    def fell(self, x, y):
        floor = self._sections[0].platform
        if x < floor[0] - 30:
            return True
        for section in self._sections:
            if section.platform[0] > x:
                break
            floor = section.platform
        return y < floor[3] - FALL_DEPTH
