import importlib.util
import sys
from pathlib import Path


def load_module_from_path(path):
    spec = importlib.util.spec_from_file_location('fetch_returns', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules['fetch_returns'] = mod
    spec.loader.exec_module(mod)
    return mod


def test_should_fetch_with_and_without_cache(tmp_path):
    # Find scripts/fetch_returns.py by walking parents from the test file location
    def find_repo_script():
        p = Path(__file__).resolve()
        for parent in p.parents:
            candidate = parent / 'scripts' / 'fetch_returns.py'
            if candidate.exists():
                return candidate
        raise FileNotFoundError('Could not find scripts/fetch_returns.py in parents')

    repo_script = find_repo_script()
    mod = load_module_from_path(str(repo_script))

    fallback = tmp_path / 'data' / 'raw' / 'fallback_cache_test'
    fallback.mkdir(parents=True)

    # create a fake cache file for ticker 'FOO'
    (fallback / 'FOO_20250101_cache.pkl').write_text('x')

    assert mod.should_fetch('FOO', fallback) is False
    assert mod.should_fetch('BAR', fallback) is True
    assert mod.should_fetch('ANY', None) is True
