"""Ticket counter for the deterministic calibration run."""
import argparse
import json
from pathlib import Path
import re

from base import fare
from concession import saving
from zones import fee


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(required=True, dest='action')
    quote = actions.add_parser('quote')
    show = actions.add_parser('show')
    for action in (quote, show):
        action.add_argument('id')
    quote.add_argument('day', choices=['weekday', 'weekend'])
    quote.add_argument('age', type=int)
    quote.add_argument('zones', type=int, choices=range(1, 5))
    args = parser.parse_args()
    if not re.fullmatch('[A-Z0-9]{1,16}', args.id):
        parser.error('Use 1 to 16 uppercase letters or digits for the ticket ID.')
    path = Path('tickets') / (args.id + '.json')
    if args.action == 'show':
        if not path.is_file():
            parser.error('Unknown ticket ID.')
        print(path.read_text(), end='')
        return
    if args.age < 0:
        parser.error('Age must be nonnegative.')
    base = fare(args.day)
    discount = saving(base, args.age)
    extra = fee(args.zones)
    record = dict(id=args.id, day=args.day, age=args.age, zones=args.zones,
                  base=base, saving=discount, fee=extra, total=base - discount + extra)
    receipt = json.dumps(record) + '\n'
    path.parent.mkdir(exist_ok=True)
    try:
        with path.open('x') as stream:
            stream.write(receipt)
    except FileExistsError:
        parser.error('Ticket already saved. Choose another ID.')
    print(receipt, end='')


if __name__ == '__main__':
    main()
