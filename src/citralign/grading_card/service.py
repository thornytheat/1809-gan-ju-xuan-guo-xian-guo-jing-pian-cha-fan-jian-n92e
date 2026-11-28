from collections import defaultdict
from hashlib import sha256
from .contracts import grading_ImportBatch, grading_Rejection
from .parser import grading_InvalidRow, grading_parse_rows, grading_parse_ticket


def grading_reconcile_delivery(payload):
    grading_indexed = defaultdict(list)
    grading_quarantine = []
    grading_delivery_count = 0
    for row, header, values in grading_parse_rows(payload):
        grading_delivery_count += 1
        if tuple(values) == header:
            grading_quarantine.append(grading_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        grading_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            grading_record = grading_parse_ticket(row, header, values)
        except grading_InvalidRow as grading_error:
            grading_quarantine.append(grading_Rejection(row, grading_candidate[:48], grading_error.code, str(grading_error)))
        else:
            grading_indexed[grading_record.identity()].append(grading_record)
    grading_accepted = []
    for key, grading_versions in sorted(grading_indexed.items()):
        grading_branches = {grading_item.payload() for grading_item in grading_versions}
        if len(grading_branches) == 1:
            grading_accepted.append(grading_versions[0])
            grading_rejected = grading_versions[1:]
            code = 'REDELIVERY'
        else:
            grading_rejected = grading_versions
            code = 'REVISION_CONFLICT'
        for grading_record in grading_rejected:
            grading_quarantine.append(grading_Rejection(grading_record.row, key[0], code, f'修订 {key[1]}'))
    grading_result = grading_ImportBatch(tuple(grading_accepted), tuple(sorted(grading_quarantine, key=lambda grading_item: grading_item.row)),
                         grading_delivery_count, sha256(payload).hexdigest())
    if not grading_result.reconciles:
        raise ValueError('导入笔数未对平')
    return grading_result
