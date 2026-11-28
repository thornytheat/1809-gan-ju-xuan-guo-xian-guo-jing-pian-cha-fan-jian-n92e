from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from .contracts import grading_Receipt, grading_ReplayConflict, grading_StalePlan
from .wire import grading_canonical_json, grading_fingerprint, grading_export_plan


class grading_ReceiptStore:
    def __init__(self,path):
        self.path = str(path)
        with closing(self.connect()) as connection:
            connection.execute('''CREATE TABLE IF NOT EXISTS runbook(
                revision INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                operator TEXT NOT NULL, issued_at TEXT NOT NULL, document TEXT NOT NULL, supersedes TEXT)''')

    def connect(self):
        connection = sqlite3.connect(self.path,timeout=12,isolation_level=None)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def hydrate(row):
        if row is None:
            return None
        return grading_Receipt(row['revision'],row['fingerprint'],row['operator'],row['issued_at'],
                       json.loads(row['document']),row['supersedes'])

    def latest(self):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())

    def revision(self, number):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook WHERE revision=?',(number,)).fetchone())

    def timeline(self):
        with closing(self.connect()) as connection:
            return [dict(row) for row in connection.execute(
                'SELECT revision, fingerprint,operator,issued_at,supersedes FROM runbook ORDER BY revision DESC')]

    def publish(self,key,operator,expected,content):
        operator = operator.strip()
        if not 4 <= len(key) <= 96 or not 1 <= len(operator) <= 64:
            raise ValueError('签发人或重放标识格式错误')
        identity = grading_fingerprint(content)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self.hydrate(connection.execute('SELECT * FROM runbook WHERE key=?',(key,)).fetchone())
            if existing:
                if existing.fingerprint != identity or existing.operator != operator:
                    raise grading_ReplayConflict('重放标识已绑定其他内容')
                return existing, False
            current = self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())
            version = current.revision if current else 0
            if expected != version:
                raise grading_StalePlan(f'当前签发版本为 {version}')
            issued = datetime.now(timezone.utc).isoformat()
            supersedes = current.fingerprint if current else None
            receipt = grading_Receipt(version+1,identity,operator,issued,content,supersedes)
            connection.execute('INSERT INTO runbook VALUES (?,?,?,?,?,?,?)',
                               (receipt.revision,key,identity,operator,issued,grading_canonical_json(content),supersedes))
            return receipt, True


def grading_verify_receipt_chain(store):
    grading_index = list(reversed(store.timeline()))
    grading_previous = None
    grading_issues = []
    for grading_counter, grading_descriptor in enumerate(grading_index,1):
        row = store.revision(grading_descriptor['revision'])
        if row.revision!=grading_counter:
            grading_issues.append(f'REVISION_GAP:{row.revision}')
        if row.supersedes!=grading_previous:
            grading_issues.append(f'SUPERSEDES_MISMATCH:{row.revision}')
        if row.fingerprint!=grading_fingerprint(row.payload):
            grading_issues.append(f'PAYLOAD_MISMATCH:{row.revision}')
        grading_previous = row.fingerprint
    return {'healthy':len(grading_issues)==0,'versions':len(grading_index),'last':grading_previous,'violations':grading_issues}


def grading_signed_batch_totals(store,revision):
    from collections import defaultdict
    row = store.revision(revision)
    if row is None:
        return None
    if not {'queue','summary'} <= row.payload.keys():
        raise ValueError('签发回执没有方案清单')
    grading_numbers = defaultdict(int)
    grading_state_count = defaultdict(int)
    grading_references = set()
    for grading_item in row.payload['queue']:
        if grading_item['reference'] in grading_references:
            raise ValueError('签发快照含同号单据')
        grading_references.add(grading_item['reference'])
        grading_numbers[grading_item['area']] += grading_item['units']
        grading_state_count[grading_item['state']] += 1
    source = row.payload['summary']
    grading_cons = source['used']==sum(grading_numbers.values()) and len(grading_references)==source['total']
    return {'revision':revision,'fingerprint':row.fingerprint,'cleared':grading_cons,
            'by_area':dict(grading_numbers),'states':dict(grading_state_count),'total':len(grading_references),
            'capacity':source['capacity'],'remaining':source['remaining']}


def grading_signed_review_queue(store,revision):
    grading_signed = store.revision(revision)
    if grading_signed is None:
        return None
    return sorted((grading_entry for grading_entry in grading_signed.payload['queue'] if grading_entry['state']=='manual'),
                  key=lambda grading_item:(grading_item['deadline'],grading_item['area'],grading_item['reference']))
