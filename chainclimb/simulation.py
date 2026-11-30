"""Fixed-timestep Pymunk simulation. World coordinates are x-right and y-up."""

from dataclasses import dataclass
from hashlib import sha256
from importlib.resources import files
import json
import math
import re

import pymunk

from .endless import EndlessTower


PHYSICS_DT = 1 / 120
TICKS_PER_STEP = 4
PLAYER_RADIUS = 14
RUN_SPEED = 150
JUMP_SPEED = 285
JUMP_HOLD_TICKS = 28
JUMP_HOLD_ACCELERATION = 900
GROUND_ACCELERATION = 1600
AIR_ACCELERATION = 680
PULL_ASSIST_ACCELERATION = 1200
PULL_ASSIST_TENSION = 750
TERRAIN = 1
OBSERVATION_VERSION = 3
GRID_RADIUS = 3
GRID_CELL = 24
GATE_HOLD_STEPS = 10


@dataclass(frozen=True, slots=True)
class Action:
    move: int = 0
    jump: bool = False

    def __post_init__(self):
        if type(self.move) is not int or self.move not in (-1, 0, 1):
            raise ValueError("move must be -1, 0, or 1")
        if type(self.jump) is not bool:
            raise ValueError("jump must be a bool")


@dataclass(frozen=True, slots=True)
class Event:
    kind: str
    player: int | None = None


@dataclass(frozen=True, slots=True)
class Observation:
    velocity: tuple[float, float]
    grounded: bool
    previous_jump: bool
    partner_position: tuple[float, float]
    partner_velocity: tuple[float, float]
    partner_grounded: bool
    chain_direction: tuple[float, float]
    chain_pull: float
    terrain: tuple[tuple[int, ...], ...]
    progress: float


def contains(rect, point):
    left, bottom, right, top = rect
    x, y = point
    return left <= x <= right and bottom <= y <= top


class ChainClimb:
    def __init__(self, level="lab", render_mode=None, *, max_steps=None, practice=False):
        if render_mode is not None:
            raise ValueError("The simulation currently supports render_mode=None")
        if max_steps is not None and (type(max_steps) is not int or max_steps < 1):
            raise ValueError("max_steps must be a positive integer")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", level):
            raise ValueError("invalid level ID")
        resource = files("chainclimb").joinpath("levels", level + ".json")
        try:
            raw = resource.read_bytes()
        except FileNotFoundError as error:
            raise ValueError(f"unknown level {level!r}") from error
        data = json.loads(raw)
        self.level = level
        self.level_hash = sha256(raw).hexdigest()
        self.endless = data.get("endless", False)
        self.max_steps = max_steps if self.endless or max_steps is not None else 3600
        self._base_terrain = tuple(map(tuple, data["terrain"]))
        self.spawns = tuple(map(tuple, data["spawn"]))
        self.fall_y = data["fall_y"]
        self.checkpoints = tuple(map(tuple, data.get("checkpoints", ())))
        self.practice = practice
        self.practice_spawns = tuple(data.get("practice_spawns", ()))
        self.summit = data.get("summit")
        self.gates = tuple(data.get("cooperative_gates", ()))
        self.reset()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self._space = None

    def reset(self, seed=None):
        self._seed = seed
        self._checkpoint = -1
        self._checkpoint_gates = 0
        return self._start_attempt(self.spawns)

    def restart_checkpoint(self):
        """Start a fresh practice attempt at the last qualified checkpoint."""
        if not self.practice:
            raise RuntimeError("checkpoint restart requires practice mode")
        spawn = self.practice_spawns[self._checkpoint] if self._checkpoint >= 0 else self.spawns
        return self._start_attempt(spawn, self._checkpoint_gates)

    def _start_attempt(self, spawn, cleared_gates=0):
        self._steps = 0
        self._finished = False
        self._last_jump = (False, False)
        self._jump_hold = [0, 0]
        self._gate_jump = [False, False]
        self._grounded = (False, False)
        self._pull = (0.0, 0.0)
        self._progress = -1.0 if self.summit is None else 0.0
        self._space = pymunk.Space()
        self._space.gravity = (0, -650)
        self._space.iterations = 40
        self._course = None
        self.terrain = self._base_terrain
        self._gate_progress = 0
        self._cleared_gates = cleared_gates
        self.closed_gates = self.gates[cleared_gates:]
        self._gate_shapes = ()
        if self.endless:
            self._course = EndlessTower(self._seed, self._base_terrain[0], min(x for x, _ in spawn))
            self._course_shapes = {}
            self._stream_terrain(*sorted(x for x, _ in spawn))
        else:
            for rect in self.terrain:
                self._add_terrain(rect)
            self._gate_shapes = tuple(self._add_terrain(gate["barrier"]) for gate in self.closed_gates)
        self._players = tuple(self._make_player(position) for position in spawn)
        self._links, self._joints = self._make_chain()
        self._update_progress()
        return self._observations(), self._info()

    def _stream_terrain(self, trailing_x, leading_x):
        added, retired, gates, sections = self._course.advance(trailing_x, leading_x)
        for rect in retired:
            self._space.remove(self._course_shapes.pop(rect))
        for rect in added:
            self._course_shapes[rect] = self._add_terrain(rect)
        if added or retired:
            self.terrain = tuple(self._course_shapes)
        if gates:
            self.closed_gates += tuple(gates)
            self._gate_shapes += tuple(self._add_terrain(gate["barrier"]) for gate in gates)
        return sections

    def _add_terrain(self, rect):
        left, bottom, right, top = rect
        shape = pymunk.Poly(self._space.static_body, (
            (left, bottom), (right, bottom), (right, top), (left, top),
        ))
        shape.collision_type = TERRAIN
        shape.friction = 0.8
        self._space.add(shape)
        return shape

    def _make_player(self, position):
        body = pymunk.Body(1, math.inf)
        body.position = position
        shape = pymunk.Circle(body, PLAYER_RADIUS)
        shape.friction = 0.15
        shape.filter = pymunk.ShapeFilter(group=1)
        self._space.add(body, shape)
        return body

    def _make_chain(self):
        # An initial arch provides slack while keeping the links above the floor.
        start, end = (body.position for body in self._players)
        middle = (start + end) / 2 + pymunk.Vec2d(0, 32)
        halves = ((start, middle), (middle, end))
        links = []
        joints = []
        previous = self._players[0]
        for first, last in halves:
            delta = (last - first) / 4
            for index in range(4):
                left = first + index * delta
                radius = delta.length / 2
                body = pymunk.Body(0.12, pymunk.moment_for_segment(
                    0.12, (-radius, 0), (radius, 0), 2.5,
                ))
                body.position = left + delta / 2
                body.angle = delta.angle
                shape = pymunk.Segment(body, (-radius, 0), (radius, 0), 2.5)
                shape.friction = 0.45
                shape.filter = pymunk.ShapeFilter(group=1)
                joint = pymunk.PivotJoint(previous, body, left)
                self._space.add(body, shape, joint)
                links.append(body)
                joints.append(joint)
                previous = body
        joint = pymunk.PivotJoint(previous, self._players[1], end)
        self._space.add(joint)
        joints.append(joint)
        return tuple(links), tuple(joints)

    def step(self, actions):
        if self._space is None or self._finished:
            raise RuntimeError("reset the environment before stepping")
        actions = tuple(actions)
        if len(actions) != 2 or any(not isinstance(action, Action) for action in actions):
            raise ValueError("provide one Action per player")
        events = []
        launched = [False, False]
        for slot, (player, action) in enumerate(zip(self._players, actions)):
            if action.jump and not self._last_jump[slot] and self._grounded[slot]:
                player.velocity = (player.velocity.x, JUMP_SPEED)
                self._jump_hold[slot] = JUMP_HOLD_TICKS
                self._gate_jump[slot] = actions[1 - slot] == Action()
                launched[slot] = True
                events.append(Event("jump", slot))
            elif not action.jump:
                self._jump_hold[slot] = 0
        self._last_jump = tuple(action.jump for action in actions)
        for _ in range(TICKS_PER_STEP):
            for slot, (player, action) in enumerate(zip(self._players, actions)):
                self._drive_player(slot, player, action, launched[slot])
            self._space.step(PHYSICS_DT)
            self._grounded = tuple(self._on_ground(player) for player in self._players)
            for slot, grounded in enumerate(self._grounded):
                if grounded and self._players[slot].velocity.y <= 0:
                    self._gate_jump[slot] = False
            if self.closed_gates and self.closed_gates[0].get("jump"):
                self._update_gate(actions, events)
        self._pull = tuple(self._joints[index].impulse / PHYSICS_DT for index in (0, -1))
        self._steps += 1
        if self.closed_gates and not self.closed_gates[0].get("jump"):
            self._update_gate(actions, events)
        for index, region in enumerate(self.checkpoints):
            if index > self._checkpoint and self._both_inside(region):
                self._checkpoint = index
                self._checkpoint_gates = self._cleared_gates
                events.append(Event("checkpoint"))
        if self._course is None:
            fell = any(player.position.y < self.fall_y for player in self._players)
        else:
            sections = self._stream_terrain(*sorted(player.position.x for player in self._players))
            events.extend(Event("section") for _ in range(sections))
            fell = any(self._course.fell(*player.position) for player in self._players)
        summit = self.summit is not None and not self.closed_gates and self._both_inside(self.summit)
        self._update_progress(summit)
        if fell:
            events.append(Event("fall"))
        if summit:
            events.append(Event("summit"))
        terminated = fell or summit
        truncated = self.max_steps is not None and self._steps >= self.max_steps and not terminated
        if truncated:
            events.append(Event("time_limit"))
        self._finished = terminated or truncated
        return self._observations(), tuple(events), terminated, truncated, self._info()

    def _update_progress(self, summit=False):
        if self.summit is not None:
            start = min(x for x, _ in self.spawns)
            trailing = min(player.position.x for player in self._players)
            fraction = (trailing - start) / (self.summit[0] - start)
            self._progress = 1.0 if summit else max(self._progress, min(0.99, fraction))

    def _update_gate(self, actions, events):
        gate = self.closed_gates[0]
        requires_jump = gate.get("jump", False)
        for holder, player in enumerate(self._players):
            partner = 1 - holder
            partner_ready = (
                self._gate_jump[partner] and not self._grounded[partner]
                if requires_jump else actions[partner] == Action(1) and self._grounded[partner]
            )
            if (actions[holder] == Action() and partner_ready and self._grounded[holder]
                    and abs(player.velocity.x) < (30 if requires_jump else 20)
                    and contains(gate["plate"], player.position)
                    and contains(gate["approach"], self._players[partner].position)):
                self._gate_progress += 1
                if self._gate_progress == (1 if requires_jump else GATE_HOLD_STEPS):
                    self._space.remove(self._gate_shapes[0])
                    self._gate_shapes = self._gate_shapes[1:]
                    self.closed_gates = self.closed_gates[1:]
                    self._cleared_gates += 1
                    if self._gate_shapes:
                        self._gate_progress = 0
                    events.append(Event("gate_open", holder))
                return
        self._gate_progress = 0

    def _drive_player(self, slot, player, action, launched):
        grounded = self._grounded[slot]
        acceleration = GROUND_ACCELERATION if grounded else AIR_ACCELERATION
        if grounded and not launched and action.move and not self._grounded[1 - slot]:
            link = self._links[0 if slot == 0 else -1]
            direction = (link.position - player.position).normalized()
            joint = self._joints[0 if slot == 0 else -1]
            opposing_pull = -action.move * direction.x * joint.impulse / PHYSICS_DT
            if opposing_pull > PULL_ASSIST_TENSION:
                acceleration += min(PULL_ASSIST_ACCELERATION, opposing_pull - PULL_ASSIST_TENSION)

        lift = 0
        if self._jump_hold[slot] and not launched:
            if grounded or player.velocity.y <= 0:
                self._jump_hold[slot] = 0
            else:
                lift = JUMP_HOLD_ACCELERATION * PHYSICS_DT
                self._jump_hold[slot] -= 1

        delta = action.move * RUN_SPEED - player.velocity.x
        limit = acceleration * PHYSICS_DT
        player.velocity += (max(-limit, min(delta, limit)), lift)

    def _both_inside(self, rect):
        return all(contains(rect, body.position) for body in self._players)

    @staticmethod
    def _on_ground(player):
        grounded = False

        def check(arbiter):
            nonlocal grounded
            first, second = arbiter.shapes
            other, normal_y = (
                (second, -arbiter.normal.y) if first.body == player
                else (first, arbiter.normal.y)
            )
            grounded |= other.collision_type == TERRAIN and normal_y > 0.55

        player.each_arbiter(check)
        return grounded

    def _observations(self):
        return tuple(self._observation(slot) for slot in range(2))

    def _observation(self, slot):
        player, partner = self._players[slot], self._players[1 - slot]
        link = self._links[0 if slot == 0 else -1]
        direction = (link.position - player.position).normalized()
        center = player.position
        terrain = tuple(
            tuple(self._terrain_at((center.x + x * GRID_CELL, center.y + y * GRID_CELL))
                  for x in range(-GRID_RADIUS, GRID_RADIUS + 1))
            for y in range(GRID_RADIUS, -GRID_RADIUS - 1, -1)
        )
        return Observation(
            tuple(player.velocity), self._grounded[slot], self._last_jump[slot],
            tuple(partner.position - center), tuple(partner.velocity - player.velocity),
            self._grounded[1 - slot], tuple(direction), self._pull[slot], terrain, self._progress,
        )

    def _terrain_at(self, point):
        for gate in self.closed_gates:
            if contains(gate["barrier"], point):
                return 6
            if contains(gate["plate"], point):
                return 4
            if contains(gate["approach"], point):
                return 5
        if any(contains(rect, point) for rect in self.terrain):
            return 1
        if any(contains(rect, point) for rect in self.checkpoints):
            return 2
        if self.summit is not None and contains(self.summit, point):
            return 3
        return 0

    def _info(self):
        info = {
            "seed": self._seed,
            "steps": self._steps,
            "physics_ticks": self._steps * TICKS_PER_STEP,
            "checkpoint": self._checkpoint,
            "practice": self.practice,
            "observation_version": OBSERVATION_VERSION,
            "gate_open": self._cleared_gates > 0 and not self.closed_gates,
            "gates_cleared": self._cleared_gates,
            "gate_progress": self._gate_progress,
            "progress": self._progress,
        }
        if self._course is not None:
            info["distance"] = self._course.distance
            info["sections_cleared"] = self._course.sections_cleared
        return info

    def debug_state(self):
        """Return world-space player and link transforms for replay and rendering."""
        def snapshot(body):
            return (*body.position, *body.velocity, body.angle, body.angular_velocity)

        segments = []
        contacts = []
        for link in self._links:
            segment = next(iter(link.shapes))
            segments.append(tuple(tuple(link.local_to_world(end)) for end in (segment.a, segment.b)))

            def record(arbiter):
                terrain_first = arbiter.shapes[0].collision_type == TERRAIN
                contacts.extend(tuple(point.point_a if terrain_first else point.point_b)
                                for point in arbiter.contact_point_set.points)

            link.each_arbiter(record)

        return {
            "players": tuple(map(snapshot, self._players)),
            "links": tuple(map(snapshot, self._links)),
            "link_segments": tuple(segments),
            "grounded": self._grounded,
            "previous_jump": self._last_jump,
            "jump_hold_ticks": tuple(self._jump_hold),
            "gate_jump": tuple(self._gate_jump),
            "chain_pull": self._pull,
            "chain_contacts": tuple(sorted(contacts)),
            "finished": self._finished,
            **({"active_terrain": self.terrain, "closed_gates": self.closed_gates} if self.endless else {}),
            **self._info(),
        }
