from layers.state_capacity import capacity_mw, load


def test_capacity_table_valid():
    df = load()
    assert set(df.state_code) == {"IN-RJ", "IN-GJ", "IN-TN"}
    assert capacity_mw("IN-RJ", "solar") > 40000
