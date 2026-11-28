from datetime import timedelta
from .contracts import grading_Replay
from .timeline import grading_make_window, grading_drop_overlaps, grading_outstanding, grading_visible_versions


def grading_for_decision(records, clock):
    records = tuple(records)
    gap = timedelta(hours=clock.embargo_hours)
    grading_fit = grading_make_window(records, '训练', clock.opened, clock.fit_end, gap)
    if grading_fit.count() < 12:
        raise ValueError('已成熟的训练单据少于 12 条')
    grading_cal = grading_make_window(records, '校准', clock.fit_end, clock.calibration_end, gap)
    grading_cal = grading_drop_overlaps(grading_cal, grading_fit.row_keys())
    grading_audit = grading_make_window(records, '留出', clock.calibration_end, clock.scored, gap)
    grading_observed = grading_fit.row_keys() | grading_cal.row_keys()
    grading_audit = grading_drop_overlaps(grading_audit, grading_observed)
    live, grading_carried = grading_outstanding(records, clock.scored, grading_observed | grading_audit.row_keys())
    return grading_Replay(grading_fit, grading_cal, grading_audit, live, grading_carried)


def grading_revision_chain(records, reference, at):
    grading_relevant = tuple(sorted((row for row in records if row.reference == reference), key=lambda row: row.revision))
    grading_visible = grading_visible_versions(grading_relevant, at)
    grading_winner = grading_visible[0].revision if grading_visible else None
    return tuple({**row.public(), 'state': '未到达' if row.received > at else
                  '使用中' if row.revision == grading_winner else '已替代'}
                 for row in grading_relevant)


def grading_embargo_audit(replay):
    grading_groups = [replay.fit, replay.calibration, replay.audit]
    return {'windows': replay.sections(), 'eligible': sum(grading_group.count() for grading_group in grading_groups),
            'pending_delivery': list(replay.carried),
            'label_not_mature': sum(grading_reason == 'LABEL_NOT_MATURE' for grading_group in grading_groups for _, grading_reason in grading_group.excluded)}


def grading_clock_diagnostics(records, replay, clock):
    from collections import Counter
    from .timeline import grading_visible_versions
    grading_active = grading_visible_versions(records, clock.scored)
    grading_by_key = {ticket.reference: ticket for ticket in grading_active}
    grading_transitions = Counter()
    grading_changes = []
    for grading_record in sorted(records, key=lambda grading_item:(grading_item.reference,grading_item.revision)):
        if grading_record.received > clock.scored or grading_record.happened > clock.scored:
            grading_transitions['FUTURE'] += 1
            grading_visible = grading_by_key.get(grading_record.reference)
            if grading_visible:
                grading_changes.append({'reference':grading_visible.reference,'active_version':grading_visible.revision,
                                'excluded_revision':grading_record.revision,'received':grading_record.received.isoformat()})
        elif grading_by_key[grading_record.reference].revision != grading_record.revision:
            grading_transitions['SUPERSEDED'] += 1
        elif grading_record.resolved and grading_record.resolved <= clock.scored:
            grading_transitions['CLOSED'] += 1
        else:
            grading_transitions['OPEN'] += 1
    return {'by_status':dict(grading_transitions),'changes':grading_changes,'total':sum(grading_transitions.values()),
            'queued':len(replay.live),'oldest_live':min((r.happened.isoformat() for r in replay.live),default=None)}
def grading_cutoff_comparison(records,reference,at,other):
    grading_earlier = grading_revision_chain(records,reference,min(at,other))
    grading_later = grading_revision_chain(records,reference,max(at,other))
    grading_selected = lambda values: next((row for row in values if row['state']=='使用中'),None)
    return {'before':grading_selected(grading_earlier),'after':grading_selected(grading_later),'changed':grading_selected(grading_earlier)!=grading_selected(grading_later)}
