from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from citralign.grade_docket.service import grading_ReceiptStore,grading_export_plan,grading_fingerprint
from citralign.grade_docket.contracts import grading_StalePlan,grading_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    grading_result=grading_export_plan(plan,key)
    rows=list(DictReader(StringIO(grading_result.contents.decode('utf-8-sig'))))
    assert len(rows)==grading_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(grading_result.contents).hexdigest()==grading_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=grading_ReceiptStore(tmp_path/'book.db')
    grading_first,grading_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    grading_again,grading_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert grading_first==grading_again and grading_fresh and not grading_replayed
    grading_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert grading_next_row.revision==2 and grading_next_row.supersedes==grading_first.fingerprint
    assert store.revision(1)==grading_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    grading_different,_,_=session.preview(0)
    assert before!=grading_different
    assert before==session.preview()[0]
    assert grading_fingerprint({'b':2,'a':1})==grading_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=grading_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(grading_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=grading_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except grading_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as grading_workers:
        grading_results=list(grading_workers.map(perform,range(3)))
    assert grading_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=grading_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    grading_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert grading_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from citralign.grade_docket.service import grading_verify_receipt_chain
    store=grading_ReceiptStore(tmp_path/'book.db')
    grading_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert grading_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as grading_conn:
        grading_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',grading_original.revision))
    grading_audit=grading_verify_receipt_chain(store)
    assert not grading_audit['healthy']
    assert grading_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from citralign.grade_docket.service import grading_signed_batch_totals,grading_signed_review_queue
    store=grading_ReceiptStore(tmp_path/'book.db')
    grading_signed=session.document()
    grading_entry,_=store.publish('docket-check','测试复核员',0,grading_signed)
    report=grading_signed_batch_totals(store,grading_entry.revision)
    assert report['cleared'] and report['total']==grading_signed['summary']['total']
    assert sum(report['by_area'].values())==grading_signed['summary']['used']
    grading_jobs=grading_signed_review_queue(store,grading_entry.revision)
    assert all(row['state']=='manual' for row in grading_jobs)
    assert len(grading_jobs)==grading_signed['summary']['states']['manual']
    assert grading_signed_batch_totals(store,77) is None
    assert grading_signed_review_queue(store,77) is None
