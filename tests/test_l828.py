"""L828: row O4 of the Enemy Offensive Activity Check Hierarchy, columns Assault / Overrun as printed on the chart."""

from fof import enemy


def test_o4_assault_is_automatic_and_overrun_draws_column_4():
    for key in ("O4", "O4_leader"):
        row = enemy.CHART[key]
        assert row.columns == ("Auto", "4")
        assert list(row.results[0]) == ["Auto"]
        assert row.results[1]["1"] == enemy.NA and row.results[1]["4"] == enemy.ADV
