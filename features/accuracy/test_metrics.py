import pandas as pd

from features.accuracy import nmae, score_table, skill


def test_nmae_simple():
    assert nmae([10, 10], [9, 11]) == 0.1


def test_nmae_ignores_nan():
    assert nmae([10, float("nan"), 10], [9, 5, 11]) == 0.1


def test_skill():
    assert abs(skill(0.08, 0.10) - 0.2) < 1e-12


def test_score_table():
    df = pd.DataFrame({"a": [10, 10], "m": [10, 10], "p": [9, 11]})
    t = score_table(df, "a", ["m", "p"], "p")
    assert t.loc[0, "nmae"] == 0 and t.loc[0, "skill_vs_p"] == 1
