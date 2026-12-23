"""Measure saved totals using the experiment's actual receipt entry point."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def observe(prices):
    totals = {}
    app = Path.cwd() / 'fare.py'
    for key, price in prices.items():
        with tempfile.TemporaryDirectory() as store:
            command = [sys.executable, '-B', str(app)]
            subprocess.run([*command, str(price)], cwd=store, capture_output=True, check=True, timeout=10)
            totals[key] = int(subprocess.check_output(command, cwd=store, timeout=10))
    return totals


if __name__ == '__main__':
    print(json.dumps(observe(json.loads(sys.argv[1]))))
