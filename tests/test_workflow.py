import csv
from io import StringIO
from fastapi.testclient import TestClient
from citralign.api import app
from citralign.profile import grading_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    grading_client=TestClient(app)
    assert grading_client.get('/health').json()['status']=='ok'
    before=grading_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    grading_response=grading_client.post('/api/preview',json={'capacity':0})
    assert grading_response.status_code==200
    after=grading_response.json()['report']
    assert after['summary']['used']==0
    assert grading_response.json()['comparison']['changed']
    grading_first=before['queue'][0]['reference']
    assert grading_client.get('/api/records/'+grading_first).json()['reference']==grading_first
    assert grading_client.get('/api/records/not-found').status_code==404
    grading_rejected=grading_client.get('/api/rejections').json()['rows']
    assert len(grading_rejected)==before['evidence']['source']['rejected']
    grading_csv_result=grading_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(grading_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    grading_issue=grading_client.post('/api/issue',json=payload)
    assert grading_issue.status_code==201 and grading_issue.json()['revision']==1
    assert grading_client.post('/api/issue',json=payload).status_code==200
    assert grading_client.post('/api/issue',json={**payload,'capacity':grading_BASE_CAPACITY}).status_code==409
    assert grading_client.get('/api/issued/1').json()==grading_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    grading_client=TestClient(app)
    reference=grading_client.get('/api/plan').json()['report']['queue'][0]['reference']
    grading_detail=grading_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in grading_detail['measurement_bounds']}=={row['field'] for row in grading_detail['signals']}
    grading_horizon=grading_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in grading_horizon['residuals']['bands'])>25
    assert len(grading_horizon['area_impact'])==3
    assert grading_horizon['capacity_sensitivity'][0]['capacity']==0
    assert grading_horizon['timeline']['queued']==grading_horizon['outlier_reasons']['items']
