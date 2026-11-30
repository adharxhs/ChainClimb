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
        (23, 1, 1, (0, 1)), (25, 1, 1, (0, 1)), (21, 1, 1, (0, 1)),
    )
    for count, left, right, jump in phases:
        for index in range(count):
            yield Action(left, index == 0 and 0 in jump), Action(right, index == 0 and 1 in jump)
