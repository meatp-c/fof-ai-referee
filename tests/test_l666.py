"""L666: --route (random tie of the enemy vehicle exit route, Naktong M4 MSR 1/2) is a known option."""

from fof import options


def test_route_option_accepted():
    assert options.parse_opts(["--unit=X", "--route=11"])["--route"] == "11"
