from return_pipeline.universe import flatten_universe, load_universe


def test_load_universe_mapping(tmp_path):
    path = tmp_path / "universe.json"
    path.write_text('{"credit": ["LQD", "HYG"], "rates": ["IEF", "LQD"]}')

    universe = load_universe(path)

    assert universe == {"credit": ["LQD", "HYG"], "rates": ["IEF", "LQD"]}
    assert flatten_universe(universe) == ["LQD", "HYG", "IEF"]
