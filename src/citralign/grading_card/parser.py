import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import grading_Record
from ..profile import grading_FIELDS, grading_AREA_NAMES, grading_CLASSIFICATION

grading_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
grading_SCHEMA = grading_BASE_COLUMNS + tuple(field[0] for field in grading_FIELDS)

class grading_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def grading_timestamp(value, field):
    try:
        grading_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if grading_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as grading_error:
        raise grading_InvalidRow('BAD_TIMESTAMP', field) from grading_error
    return grading_result.astimezone(timezone.utc)


def number(value, field):
    grading_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in grading_normalized:
        grading_groups = grading_normalized.partition('.')[0].split(',')
        if not (1 <= len(grading_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in grading_groups[1:])):
            raise grading_InvalidRow('BAD_NUMBER', field)
    try:
        grading_result = float(grading_normalized.replace(',', ''))
    except ValueError as grading_error:
        raise grading_InvalidRow('BAD_NUMBER', field) from grading_error
    if not math.isfinite(grading_result):
        raise grading_InvalidRow('NONFINITE_READING', field)
    return grading_result


def grading_decode(payload):
    for grading_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(grading_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def grading_parse_rows(payload):
    rows = csv.reader(io.StringIO(grading_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(grading_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as grading_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from grading_error


def grading_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise grading_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise grading_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in grading_AREA_NAMES:
        raise grading_InvalidRow('UNKNOWN_AREA', area)
    grading_happened = grading_timestamp(raw['happened'], 'happened')
    grading_received = grading_timestamp(raw['received'], 'received')
    if grading_received < grading_happened:
        raise grading_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    grading_rev = raw['revision'].strip()
    if not grading_rev.isascii() or not grading_rev.isdecimal() or not 1 <= int(grading_rev) <= 9999:
        raise grading_InvalidRow('BAD_REVISION', reference)
    grading_resolved = grading_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    grading_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if grading_resolved is not None and grading_resolved < grading_happened:
        raise grading_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (grading_resolved is None) != (grading_outcome is None):
        raise grading_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (grading_CLASSIFICATION or grading_outcome is None)):
        raise grading_InvalidRow('BAD_CENSORING', reference)
    if grading_outcome is not None and (grading_outcome < 0 or (grading_CLASSIFICATION and grading_outcome not in (0., 1.))):
        raise grading_InvalidRow('OUTCOME_RANGE', reference)
    readings = grading_parse_readings(raw)
    return grading_Record(reference, area, grading_happened, grading_received, int(grading_rev), grading_resolved, grading_outcome, readings, row, raw['censored']=='1')


def grading_parse_readings(raw):
    grading_diameter = number(raw['diameter'], 'diameter')
    if not 0 <= grading_diameter <= 135:
        raise grading_InvalidRow("READING_RANGE", '抽测果径偏差')
    grading_roller_gap = number(raw['roller_gap'], 'roller_gap')
    if not 0 <= grading_roller_gap <= 256:
        raise grading_InvalidRow("READING_RANGE", '滚筒间距')
    grading_feed_rate = number(raw['feed_rate'], 'feed_rate')
    if not 0 <= grading_feed_rate <= 360:
        raise grading_InvalidRow("READING_RANGE", '分钟进果量')
    grading_speed_gap = number(raw['speed_gap'], 'speed_gap')
    if not 0 <= grading_speed_gap <= 160:
        raise grading_InvalidRow("READING_RANGE", '皮带速度偏差')
    return grading_diameter, grading_roller_gap, grading_feed_rate, grading_speed_gap
