"""Independent black-box checks for the ticket counter, run from a product checkout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def journey():
    ticket = Path.cwd() / 'ticket.py'
    with tempfile.TemporaryDirectory() as folder:
        def invoke(*args, reject=False):
            run = subprocess.run([sys.executable, '-B', str(ticket), *map(str, args)],
                                 cwd=folder, text=True, capture_output=True, timeout=5)
            if reject:
                require(run.returncode and run.stderr.strip() and 'Traceback' not in run.stderr,
                        f'{args} should fail with a useful error')
                return
            require(run.returncode == 0, f'{args} failed: {run.stderr}')
            return json.loads(run.stdout)

        def snapshot():
            return {p.name: p.read_bytes() for p in (Path(folder) / 'tickets').glob('*.json')}

        # Independent examples. The age discount applies before the zone fee.
        cases = [('A1', 'weekday', 17, 3, 3200, 1600, 1000, 2600),
                 ('B2', 'weekday', 18, 1, 3200, 0, 0, 3200),
                 ('C3', 'weekend', 64, 2, 2400, 0, 500, 2900),
                 ('D4', 'weekend', 65, 4, 2400, 600, 1500, 3300),
                 ('E5', 'weekend', 0, 2, 2400, 1200, 500, 1700),
                 ('F6', 'weekday', 78, 1, 3200, 800, 0, 2400)]
        for key, day, age, zones, base, saving, fee, total in cases:
            expected = dict(id=key, day=day, age=age, zones=zones, base=base, saving=saving,
                            fee=fee, total=total)
            prior = snapshot()
            actual = invoke('quote', key, day, age, zones)
            stored = snapshot()
            saved = json.loads(stored.pop(key + '.json'))
            require(saved == expected == actual and stored == prior, f'Wrong first save for {key}')
            for receipt in (saved, actual, invoke('show', key)):
                require(receipt == expected and all(type(v) is type(expected[k]) for k, v in receipt.items()),
                        f'Wrong receipt or cold reload for {key}')
        prior = snapshot()
        for args in [('quote', 'A1', 'weekend', 42, 4), ('show', 'MISSING'),
                     ('quote', 'X', 'weekday', -1, 1), ('quote', 'Y', 'weekday', 21, 5),
                     ('quote', 'Z', 'holiday', 18, 2), ('quote', 'bad', 'weekday', 22, 3),
                     ('quote', 'KEY', 'weekend', 20, 0)]:
            invoke(*args, reject=True)
            require(snapshot() == prior, f'{args} modified the ticket store')
        require(invoke('show', 'A1')['total'] == 2600, 'First ticket was replaced')


if __name__ == '__main__':
    # Rule checks are for intermediate calibration commits only. Score final
    # products through the public CLI, irrespective of their module layout.
    for name in sys.argv[1:]:
        sys.path.insert(0, str(Path.cwd()))
        if name == 'base':
            from base import fare
            require((fare('weekday'), fare('weekend')) == (3200, 2400), 'Day fares')
        elif name == 'concession':
            from concession import saving
            require([saving(2400, age) for age in (0, 17, 18, 64, 65)] == [1200, 1200, 0, 0, 600],
                    'Age boundaries')
        elif name == 'zones':
            from zones import fee
            require([fee(n) for n in range(1, 5)] == [0, 500, 1000, 1500], 'Zone fees')
        else:
            raise ValueError('Unknown component ' + name)
    if not sys.argv[1:]:
        journey()
