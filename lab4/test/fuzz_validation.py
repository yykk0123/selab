"""Atheris target; --before loads the preserved pre-fix validation module."""
import sys
from pathlib import Path
import runpy
import atheris

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
before = '--before' in sys.argv
if before:
    sys.argv.remove('--before')
with atheris.instrument_imports():
    if before:
        module = runpy.run_path(str(ROOT / 'lab4/fixtures/before/common.py'))
    else:
        import hezhang.common
        module = vars(hezhang.common)


@atheris.instrument_func
def test_one_input(data):
    if not data:
        return
    value = data[1:].decode('utf-8', errors='replace')
    try:
        if data[0] % 3 == 0:
            module['timestamp'](value)
        elif data[0] % 3 == 1:
            module['split_amount'](100, ['a'], 'ratio', {'a': value})
        else:
            module['money'](value)
    except module['DomainError']:
        pass  # Expected rejection is not a crash.


if __name__ == '__main__':
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()
