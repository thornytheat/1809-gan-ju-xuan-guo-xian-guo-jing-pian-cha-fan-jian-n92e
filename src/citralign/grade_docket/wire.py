import csv
import io
import json
from hashlib import sha256
from .contracts import grading_Export


def grading_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def grading_fingerprint(payload):
    return sha256(grading_canonical_json(payload).encode()).hexdigest()


def grading_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def grading_export_plan(plan, reference):
    grading_buffer = io.StringIO(newline='')
    grading_writer = csv.writer(grading_buffer,lineterminator='\r\n')
    grading_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for grading_entry in plan.queue:
        grading_item = grading_entry.candidate
        grading_writer.writerow([grading_cell(grading_item.reference),grading_cell(grading_item.area),grading_item.prediction,*grading_item.band,grading_item.source_revision,
                         grading_entry.state,grading_entry.units,'|'.join(grading_entry.resolution)])
    grading_contents = grading_buffer.getvalue().encode('utf-8-sig')
    return grading_Export(grading_contents,'citralign-'+reference[:12]+'.csv',sha256(grading_contents).hexdigest(),len(plan.queue))
