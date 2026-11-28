from collections import defaultdict
from datetime import timedelta
from .contracts import grading_Window


def grading_visible_versions(records, at):
    grading_active = {}
    for grading_record in records:
        if grading_record.happened > at or grading_record.received > at:
            continue
        current = grading_active.get(grading_record.reference)
        if current is None or (grading_record.revision, grading_record.received) > (current.revision, current.received):
            grading_active[grading_record.reference] = grading_record
    return tuple(sorted(grading_active.values(), key=lambda ticket: (ticket.happened, ticket.reference)))


def grading_classify_interval(records, low, high, gap):
    grading_visible = grading_visible_versions(records, high)
    candidates = [grading_record for grading_record in grading_visible if low <= grading_record.happened < high]
    grading_exclusions = []
    grading_available = []
    for grading_item in candidates:
        grading_resolved = grading_item.resolved
        if grading_item.happened >= high - gap:
            grading_exclusions.append((grading_item.reference, 'EMBARGO'))
        elif grading_resolved is None or grading_resolved >= high:
            grading_exclusions.append((grading_item.reference, 'LABEL_NOT_MATURE'))
        else:
            grading_available.append(grading_item)
    grading_seen = {grading_item.reference for grading_item in candidates}
    grading_delayed = defaultdict(list)
    for grading_record in records:
        if grading_record.reference not in grading_seen and low <= grading_record.happened < high and grading_record.received > high:
            grading_delayed[grading_record.reference].append(grading_record)
    grading_exclusions.extend((key, 'LATE_DELIVERY') for key in sorted(grading_delayed))
    return tuple(grading_available), tuple(grading_exclusions)


def grading_make_window(records, name, low, high, gap):
    grading_staged, grading_exclusions = grading_classify_interval(records, low, high, gap)
    return grading_Window(name, (low, high), grading_staged, grading_exclusions)


def grading_drop_overlaps(window, keys):
    grading_flagged = tuple((grading_record.reference, 'ALREADY_SEEN') for grading_record in window.booked if grading_record.reference in keys)
    grading_remaining = tuple(grading_record for grading_record in window.booked if grading_record.reference not in keys)
    return grading_Window(window.position, window.dates, grading_remaining, window.excluded + grading_flagged)


def grading_outstanding(records, at, trained):
    keys = {grading_record.reference for grading_record in records if grading_record.happened <= at}
    grading_visible = grading_visible_versions(records, at)
    live = tuple(ticket for ticket in grading_visible if ticket.reference not in trained
                 and (ticket.resolved is None or ticket.resolved > at))
    grading_carried = tuple(sorted(keys.difference(ticket.reference for ticket in grading_visible)))
    return live, grading_carried
