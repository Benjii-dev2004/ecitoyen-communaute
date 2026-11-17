"""Verify stage-0 artifacts without dependencies or database access."""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
SPEC_SHA256 = '0e306f357266a95b554c7cdbb6e62f61ca6cbcfaface08edac3cac01fbea395a'


def verify() -> None:
    report = json.loads((ROOT / 'docs/legacy/mysql-audit.json').read_text(encoding='utf-8'))
    expected = {}
    for column in report['columns']:
        expected.setdefault(column['table_name'], set()).add(column['column_name'])
    ddl = (ROOT / 'docs/legacy/mysql-schema.sql').read_text(encoding='utf-8')
    observed = {}
    for table, body in re.findall(r'CREATE TABLE `([^`]+)` \((.*?)\) ENGINE=', ddl, re.S):
        observed[table] = set(re.findall(r'^\s+`([^`]+)`\s+', body, re.M))
    if observed != expected:
        raise ValueError('DDL and metadata columns differ.')
    if re.search(r'^\s*(INSERT|UPDATE|DELETE|REPLACE|LOAD DATA)\b', ddl, re.M | re.I):
        raise ValueError('Unexpected data statement in schema export.')

    mapping = (ROOT / 'docs/migration-mapping.md').read_text(encoding='utf-8')
    coverage = {}
    current = None
    for line in mapping.splitlines():
        heading = re.match(r'^### `([^`]+)`', line)
        if heading:
            current = heading.group(1)
            if current in coverage:
                raise ValueError('Duplicate table section: ' + current)
            coverage[current] = set()
            continue
        if line.startswith('## '):
            current = None
        row = re.match(r'^\| `([^`]+)` \| ([^|]+) \| (.+) \|$', line)
        if current and row:
            if row.group(1) in coverage[current]:
                raise ValueError('Duplicate column: ' + current + '.' + row.group(1))
            coverage[current].add(row.group(1))
    if coverage != expected:
        raise ValueError('Mapping does not cover every source column exactly once.')

    counts = {row['table_name']: row['row_count'] for row in report['counts']}
    if counts.keys() != expected.keys() or any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError('Invalid row counts.')
    for key in report['foreign_keys']:
        if key['column_name'] not in expected[key['table_name']] or key['target_column'] not in expected[key['target_table']]:
            raise ValueError('Foreign key references an unknown column.')

    spec_bytes = (ROOT / 'docs/SPEC.md').read_bytes()
    if hashlib.sha256(spec_bytes).hexdigest() != SPEC_SHA256:
        raise ValueError('SPEC differs from the original copied at initialization.')
    spec = spec_bytes.decode('utf-8-sig').replace('\r\n', '\n')
    rules = spec.split('## B23. Règles impératives (à recopier dans `AGENTS.md`)', 1)[1].split('\n---', 1)[0].strip()
    agents = (ROOT / 'AGENTS.md').read_text(encoding='utf-8')
    if rules not in agents:
        raise ValueError('AGENTS.md does not include the complete B23 rules.')
    for relative in ('README.md', 'docs/audit-existant.md', 'docs/decisions.md', 'docs/revue-etape-0.md'):
        if not (ROOT / relative).is_file():
            raise ValueError('Missing document: ' + relative)
    print(f'OK: {len(expected)} tables, {sum(map(len, expected.values()))} columns, {sum(counts.values())} source rows.')
    print('OK: mapping coverage, schema, foreign-key metadata, original SPEC and B23 rules.')


if __name__ == '__main__':
    try:
        verify()
    except (ValueError, KeyError, IndexError, OSError) as error:
        print('Audit verification failed: ' + str(error), file=sys.stderr)
        sys.exit(1)
