#!/usr/bin/env python3
"""Append a process-mining audit event using POSIX file locking."""
import argparse
import csv
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sys

FIELDS = ['case_id', 'activity_name', 'start_timestamp', 'end_timestamp',
          'resource_id', 'resource_role', 'timestamp_utc', 'run_id', 'event',
          'action_id', 'target', 'summary', 'data_json']
EVENTS = ['run_started', 'run_resumed', 'run_completed', 'run_failed',
          'run_blocked', 'action_started', 'action_completed', 'action_failed',
          'action_blocked', 'note']


def safe_cell(value):
    if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')):
        return "'" + value
    return value


def build_row(args, encoded, rows):
    now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
    row = dict(case_id=args.case_id, activity_name=args.activity_name or args.event,
               start_timestamp=now, end_timestamp=now,
               resource_id=args.resource_id, resource_role=args.resource_role or '',
               timestamp_utc=now, run_id=args.run_id, event=args.event,
               action_id=args.action_id, target=args.target,
               summary=args.summary, data_json=encoded)
    # Compare stored (spreadsheet-safe) identifiers while holding the file lock.
    if args.event.startswith('action_'):
        related = [previous for previous in rows
                   if previous['run_id'] == safe_cell(args.run_id)
                   and previous['action_id'] == safe_cell(args.action_id)
                   and previous['event'].startswith('action_')]
        if args.event == 'action_started':
            if related:
                raise ValueError('action ID already exists in this run')
            row['end_timestamp'] = ''
        else:
            if len(related) != 1 or related[0]['event'] != 'action_started':
                raise ValueError('result requires exactly one unmatched action_started')
            started = related[0]
            for field in ('case_id', 'activity_name', 'resource_id', 'target'):
                if started[field] != safe_cell(row[field]):
                    raise ValueError(f'{field} differs from action_started')
            if args.resource_role is not None and started['resource_role'] != safe_cell(args.resource_role):
                raise ValueError('resource_role differs from action_started')
            row['start_timestamp'] = started['start_timestamp']
            if datetime.fromisoformat(now) < datetime.fromisoformat(row['start_timestamp']):
                raise ValueError('end timestamp precedes start timestamp; check system clock')
            # Role is already escaped in the stored row; do not escape it twice.
            row['resource_role'] = ''
    result = {field: safe_cell(value) for field, value in row.items()}
    if args.event.startswith('action_') and args.event != 'action_started':
        result['resource_role'] = started['resource_role']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file', required=True, type=Path)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--case-id', help='Process instance ID; defaults to --run-id')
    parser.add_argument('--resource-id', '--agent-id', dest='resource_id', required=True)
    parser.add_argument('--resource-role', help='Known role of the executing resource')
    parser.add_argument('--event', required=True, choices=EVENTS)
    parser.add_argument('--action-id', default='')
    parser.add_argument('--activity-name', '--action', dest='activity_name', default='')
    parser.add_argument('--target', default='')
    parser.add_argument('--summary', required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--data', default='{}')
    group.add_argument('--data-file', type=Path)
    args = parser.parse_args()
    if args.case_id is None:
        args.case_id = args.run_id
    for field in ('case_id', 'run_id', 'resource_id'):
        if not getattr(args, field).strip():
            parser.error(f'--{field.replace("_", "-")} must not be blank')
    if args.event.startswith('action_') and (not args.action_id.strip() or not args.activity_name.strip()):
        parser.error('action events require --action-id and --activity-name (or --action)')
    try:
        raw = args.data_file.read_text(encoding='utf-8') if args.data_file else args.data
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError('data must be a JSON object')
        encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open('a+', encoding='utf-8', newline='') as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            stream.seek(0)
            reader = csv.DictReader(stream)
            header = reader.fieldnames
            if header is not None and header != FIELDS:
                raise ValueError('incompatible CSV header')
            row = build_row(args, encoded, reader)
            stream.seek(0, os.SEEK_END)
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            if header is None:
                writer.writeheader()
            writer.writerow(row)
            stream.flush()
            os.fsync(stream.fileno())
        return 0
    except (OSError, ValueError, csv.Error, KeyError, TypeError) as error:
        if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError):
            print(f'Audit append failed: {error}', file=sys.stderr)
        else:
            print('Audit append failed: check permissions, CSV rows, and JSON object data.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
