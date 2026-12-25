#!/usr/bin/env python3
"""mdjoin [-p N] [-d DELIM] KEY LIST.csv < DATA.json

Список из CSV таблицей Markdown, рядом — свежие данные из JSON.
CSV читает и таблицу верстает csvtomd; JSON читает и лишние записи печатает jtbl.
"""
import argparse
import csv
import sys

import csvtomd
import jtbl.cli


def text(value):
    """Текст значения JSON: то, что `jtbl --csv` пишет до кавычек CSV."""
    return '' if value is None else str(value)


def read_list(path, delimiter):
    """Шапка и строки списка; короткие строки дополнены пустыми ячейками."""
    try:
        # csvtomd открывает файл в режиме 'rU', которого нет с Python 3.11;
        # обычный текстовый режим переводит концы строк так же.
        with open(path) as file:
            table = csvtomd.csv_to_table(file, delimiter)
    except (OSError, UnicodeError, csv.Error) as error:
        sys.exit(f'mdjoin: {path}: {error}')
    if not table:
        sys.exit(f'mdjoin: {path} is empty')
    header, *rows = csvtomd.normalize_cols(table)
    return header, rows


def read_records():
    """Записи со стандартного ввода так, как их читает jtbl."""
    read, records = jtbl.cli.get_json(jtbl.cli.get_stdin(), columns=80)
    if not read:
        sys.exit(records)
    # Сам jtbl проверяет только первую запись.
    if not all(isinstance(record, dict) for record in records):
        sys.exit('mdjoin: a record is not an object')
    return records


def join(header, rows, records, key):
    """Правила 1–5: таблица, записи без строки и признак, что всё сошлось."""
    place = header.index(key)  # имя дважды в шапке: значит первый столбец
    listed = {row[place] for row in rows} - {''}
    known, strange = [], []
    for record in records:
        belongs = text(record.get(key)) in listed
        (known if belongs else strange).append(record)
    added = list(dict.fromkeys(
        name for record in known for name in record if name not in header))

    table, agree = [header + added], not strange
    for row in rows:
        own = [record for record in known if text(record.get(key)) == row[place]]
        agree = agree and bool(own)
        for record in own or [{}]:  # строка без записей печатается один раз
            cells = list(row)
            for name, value in record.items():
                fresh = text(value)
                if name == key or name not in header or not fresh:
                    continue
                at = header.index(name)
                if not cells[at]:
                    cells[at] = fresh
                elif cells[at] != fresh:
                    cells[at] = f'{cells[at]} ({fresh})'
                    agree = False
            table.append(cells + [text(record.get(name)) for name in added])
    return table, strange, agree


def main():
    parser = argparse.ArgumentParser(prog='mdjoin')
    parser.add_argument('-p', '--padding', type=csvtomd.check_negative,
                        default=csvtomd.DEFAULT_PADDING)
    parser.add_argument('-d', '--delimiter', default=',')
    parser.add_argument('key', metavar='KEY')
    parser.add_argument('list', metavar='LIST.csv')
    args = parser.parse_args()

    header, rows = read_list(args.list, args.delimiter)
    if args.key not in header:
        sys.exit(f'mdjoin: no column {args.key!r} in {args.list}')
    table, strange, agree = join(header, rows, read_records(), args.key)

    output = csvtomd.md_table(table, padding=args.padding) + '\n'
    if strange:
        # Тот же вызов, что в jtbl при --markdown.
        _, listing = jtbl.cli.make_table(
            data=strange, nowrap=True, table_format='github')
        output += f'\nNot in {args.list}:\n\n{listing}\n'
    sys.stdout.buffer.write(output.encode('utf-8', 'surrogateescape'))
    return 0 if agree else 3


if __name__ == '__main__':
    sys.exit(main())
