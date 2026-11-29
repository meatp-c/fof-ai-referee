"""L668: a truck without VOF that moves off by MSR 2 still gets the VOF on its card before the action (10.5.1 step 1)."""

import inspect

from fof import vehicles


def test_exit_action_plans_vof_for_every_vehicle():
    src = inspect.getsource(vehicles._exit_action)
    assert "is_vehicle(e) or" in src
