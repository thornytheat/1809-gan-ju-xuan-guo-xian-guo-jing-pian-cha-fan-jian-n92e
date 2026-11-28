from functools import lru_cache
from pathlib import Path
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .workflow import Session,grading_DEFAULT_INPUT,grading_DEFAULT_CLOCK
from .profile import grading_TITLE,grading_ROLE,grading_DOCUMENT,grading_OUTCOME,grading_UNIT,grading_ACTION,grading_HOLD,grading_BASE_CAPACITY,grading_CAPACITY_LABEL,grading_AREA_NAMES,grading_BRIEF
from .grade_docket.service import grading_ReceiptStore, grading_export_plan, grading_verify_receipt_chain, grading_signed_batch_totals, grading_signed_review_queue
from .grade_docket.contracts import grading_ReplayConflict, grading_StalePlan

app = FastAPI(title=grading_TITLE,description=grading_BRIEF,version='1.0.0')
grading_WEB = Path(__file__).with_name('web')
app.mount('/assets',StaticFiles(directory=grading_WEB),name='assets')

class grading_Scenario(BaseModel):
    capacity: int = Field(default=grading_BASE_CAPACITY, strict=True, ge=0, le=5000)
    unavailable: list[str] = Field(default_factory=list, max_length=3)

class grading_Issue(grading_Scenario):
    fingerprint: str = Field(min_length=64,max_length=64)
    key: str = Field(min_length=4,max_length=96)
    operator: str = Field(min_length=1,max_length=64)
    expected_revision: int = Field(ge=0)

@lru_cache(maxsize=3)
def grading_from_disk(source,clock,source_mtime,clock_mtime):
    return Session(source,clock)


def current():
    try:
        source = Path(os.environ.get('BATCH_SOURCE',grading_DEFAULT_INPUT))
        clock = Path(os.environ.get('BATCH_CLOCK',grading_DEFAULT_CLOCK))
        return grading_from_disk(source,clock,source.stat().st_mtime_ns,clock.stat().st_mtime_ns)
    except (OSError,ValueError) as grading_error:
        raise HTTPException(status_code=422,detail=str(grading_error)) from grading_error


def grading_storage():
    grading_destination = Path(os.environ.get('DECISION_LOG','state/receipts.db'))
    grading_destination.parent.mkdir(parents=True,exist_ok=True)
    return grading_ReceiptStore(grading_destination)


def grading_preview(session,scenario):
    try:
        return session.document(scenario.capacity,scenario.unavailable)
    except ValueError as grading_error:
        raise HTTPException(status_code=422,detail=str(grading_error)) from grading_error

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def grading_workbench():
    return (grading_WEB/'index.html').read_text(encoding='utf-8')

@app.get('/health')
def grading_health():
    return {'status':'ok','project':'citralign'}

@app.get('/api/catalog')
def grading_catalog():
    return {'title':grading_TITLE,'role':grading_ROLE,'document':grading_DOCUMENT,'outcome':grading_OUTCOME,'unit':grading_UNIT,'action':grading_ACTION,
            'hold':grading_HOLD,'capacity':grading_BASE_CAPACITY,'capacity_label':grading_CAPACITY_LABEL,'areas':grading_AREA_NAMES,'brief':grading_BRIEF}

@app.get('/api/plan')
def grading_active_plan():
    report = current().document()
    grading_latest = grading_storage().latest()
    return {'report':report,'revision':grading_latest.revision if grading_latest else 0}

@app.post('/api/preview')
def scenario(request:grading_Scenario):
    session = current()
    return {'report':grading_preview(session,request),'comparison':session.difference(request.capacity,request.unavailable)}

@app.get('/api/records/{reference}')
def grading_record(reference:str):
    try:
        return current().explain(reference)
    except KeyError as grading_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from grading_error

@app.get('/api/records/{reference}/trial')
def grading_trial(reference:str):
    try:
        return current().trial_advice(reference).public()
    except KeyError as grading_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from grading_error
    except ValueError as grading_error:
        raise HTTPException(status_code=422,detail=str(grading_error)) from grading_error

@app.get('/api/evidence')
def grading_evidence():
    return current().evidence()

@app.get('/api/diagnostics')
def grading_diagnostics():
    return current().diagnostics()

@app.get('/api/rejections')
def grading_rejections():
    return {'rows':current().rejection_manifest()}

@app.get('/api/export')
def grading_file_export(capacity:Annotated[int,Query(ge=0,le=5000)]=grading_BASE_CAPACITY,
                unavailable:Annotated[list[str] | None,Query()]=None):
    try:
        key,plan,_ = current().preview(capacity,unavailable or ())
    except ValueError as grading_error:
        raise HTTPException(status_code=422,detail=str(grading_error)) from grading_error
    grading_file = grading_export_plan(plan,key)
    return Response(grading_file.contents,media_type='text/csv; charset=utf-8',headers={
        'Content-Disposition':f'attachment; filename="{grading_file.filename}"','X-Content-SHA256':grading_file.sha256})

@app.post('/api/issue')
def grading_issue(request:grading_Issue):
    report = grading_preview(current(),request)
    if report['fingerprint']!=request.fingerprint:
        raise HTTPException(status_code=409,detail='预览已变更，请重算后签发')
    try:
        grading_entry,grading_created = grading_storage().publish(request.key,request.operator,request.expected_revision,report)
    except (grading_StalePlan,grading_ReplayConflict) as grading_error:
        raise HTTPException(status_code=409,detail=str(grading_error)) from grading_error
    except ValueError as grading_error:
        raise HTTPException(status_code=422,detail=str(grading_error)) from grading_error
    return JSONResponse(grading_entry.public(),status_code=201 if grading_created else 200)

@app.get('/api/issued')
def grading_signed_index():
    grading_book = grading_storage()
    return {'history':grading_book.timeline(),'integrity':grading_verify_receipt_chain(grading_book)}

@app.get('/api/issued/{revision}/review')
def grading_signed_review(revision:int):
    grading_tasks=grading_signed_review_queue(grading_storage(),revision)
    if grading_tasks is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return {'review':grading_tasks}

@app.get('/api/issued/{revision}/totals')
def grading_signed_totals(revision:int):
    grading_result=grading_signed_batch_totals(grading_storage(),revision)
    if grading_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return grading_result

@app.get('/api/issued/{revision}')
def grading_signed_revision(revision:int):
    grading_result=grading_storage().revision(revision)
    if grading_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return grading_result.public()
