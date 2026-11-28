from io import StringIO
import csv
import pytest
from citralign.workflow import grading_DEFAULT_INPUT
from citralign.grading_card.service import grading_reconcile_delivery
from citralign.grading_card.parser import number,grading_timestamp,grading_InvalidRow


def test_delivery_conservation():
    grading_result = grading_reconcile_delivery(grading_DEFAULT_INPUT.read_bytes())
    assert grading_result.reconciles
    assert grading_result.delivery_count > 220
    assert len(grading_result.digest) == 64
    assert len({grading_entry.identity() for grading_entry in grading_result.rows}) == len(grading_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    grading_batch = grading_reconcile_delivery(grading_DEFAULT_INPUT.read_bytes())
    grading_conflicts = [row for row in grading_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(grading_conflicts)==2
    assert grading_conflicts[0].reference==grading_conflicts[1].reference
    assert all(grading_entry.reference!=grading_conflicts[0].reference for grading_entry in grading_batch.rows)


def test_duplicate_is_not_a_conflict():
    grading_batch = grading_reconcile_delivery(grading_DEFAULT_INPUT.read_bytes())
    grading_duplicate = next(row for row in grading_batch.rejected if row.reason=='REDELIVERY')
    grading_winning = [row for row in grading_batch.rows if row.reference==grading_duplicate.reference]
    assert len(grading_winning)==1 and grading_winning[0].row<grading_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(grading_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(grading_InvalidRow) as grading_error:
        number('NaN','outcome')
    assert grading_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert grading_timestamp('2025-04-08T08:00+08:00','received')==grading_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(grading_InvalidRow) as grading_error:
        grading_timestamp('2025-04-08T08:00','received')
    assert grading_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        grading_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(grading_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    grading_stream=StringIO(newline='')
    csv.writer(grading_stream).writerows([grading_entry[::-1] for grading_entry in source])
    grading_reversed_batch=grading_reconcile_delivery(grading_stream.getvalue().encode())
    grading_compare=StringIO(newline='')
    csv.writer(grading_compare).writerows(source)
    grading_original=grading_reconcile_delivery(grading_compare.getvalue().encode())
    assert [grading_entry.payload() for grading_entry in grading_reversed_batch.rows]==[grading_entry.payload() for grading_entry in grading_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    grading_delivery = grading_reconcile_delivery(grading_DEFAULT_INPUT.read_bytes())
    grading_repeated = [grading_entry for grading_entry in grading_delivery.rejected if grading_entry.reason=='REPEATED_HEADER']
    assert len(grading_repeated)==1
    assert grading_repeated[0].row==grading_delivery.delivery_count+1
    assert grading_repeated[0].reference==''


def test_legacy_export_is_readable():
    grading_original = grading_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = grading_reconcile_delivery(grading_original.encode('utf-8'))
    grading_legacy = grading_reconcile_delivery(grading_original.encode('gb18030'))
    assert grading_legacy.rows==expected.rows
    assert grading_legacy.rejected==expected.rejected
    assert grading_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with grading_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        grading_cols,grading_entry = [next(grading_feed) for grading_feed in [csv.reader(source),csv.reader(source)]]
    grading_entry[3]='2020-04-08T00:00Z'
    grading_output=StringIO(newline='')
    csv.writer(grading_output).writerows([grading_cols,grading_entry])
    grading_result=grading_reconcile_delivery(grading_output.getvalue().encode())
    assert grading_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert grading_result.reconciles and not grading_result.rows
