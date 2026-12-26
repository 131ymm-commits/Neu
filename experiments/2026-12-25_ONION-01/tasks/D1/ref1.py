"""mdjoin: reference solution of task D1 (csvtomd x jtbl)."""
import argparse
import sys

from csvtomd import check_negative, csv_to_table, md_table, normalize_cols
from jtbl.cli import check_data, get_headers, get_json, make_table


def text(value):
    """What `jtbl --csv` writes for a value, before CSV quoting."""
    return '' if value is None else str(value)


def read_list(name, delimiter):
    """All rows of the CSV file, filled up to the same length."""
    with open(name, 'r') as f:
        return normalize_cols(csv_to_table(f, delimiter))


def read_records(data):
    """The records as `jtbl` loads them, or None if it rejects the input."""
    ok, records = get_json(data, columns=80)
    if ok:
        ok, _ = check_data(records, columns=80)
    if not ok or not all(isinstance(record, dict) for record in records):
        return None
    return records


def main():
    parser = argparse.ArgumentParser(prog='mdjoin')
    parser.add_argument('-p', type=check_negative, default=2)
    parser.add_argument('-d', default=',')
    parser.add_argument('key')
    parser.add_argument('list')
    args = parser.parse_args()

    try:
        rows = read_list(args.list, args.d)
        key_column = rows[0].index(args.key)
    except (OSError, ValueError) as error:
        print(f'mdjoin: {error}', file=sys.stderr)
        return 1
    records = read_records(sys.stdin.read())
    if records is None:
        print('mdjoin: standard input is not a list of JSON objects', file=sys.stderr)
        return 1
    header, body = rows[0], rows[1:]

    # which records belong to a row
    keys = {row[key_column] for row in body}
    by_key, belonging, strays = {}, [], []
    for record in records:
        key = text(record.get(args.key))
        if key and key in keys:
            by_key.setdefault(key, []).append(record)
            belonging.append(record)
        else:
            strays.append(record)

    new = [name for name in get_headers(belonging) if name not in header]
    clean = not strays
    table = [header + new]
    for row in body:
        found = by_key.get(row[key_column], [])
        clean = clean and bool(found)
        for record in found or [{}]:
            cells = list(row)
            for i, name in enumerate(header):
                if i == key_column or header.index(name) != i:
                    continue
                value = text(record.get(name))
                if value and not cells[i]:
                    cells[i] = value
                elif value and value != cells[i]:
                    cells[i] = f'{cells[i]} ({value})'
                    clean = False
            table.append(cells + [text(record.get(name)) for name in new])

    print(md_table(table, padding=args.p))
    if strays:
        print(f'\nNot in {args.list}:\n')
        print(make_table(data=strays, nowrap=True, columns=80, table_format='github')[1])
    return 0 if clean else 3


if __name__ == '__main__':
    sys.exit(main())
