from dataclasses import dataclass
from datetime import datetime
from ..grading_card.contracts import grading_Record

@dataclass(frozen=True, slots=True)
class grading_Window:
    position: str
    dates: tuple[datetime, datetime]
    booked: tuple[grading_Record, ...]
    excluded: tuple[tuple[str, str], ...]

    def count(self):
        return len(self.booked)

    def row_keys(self):
        return {grading_item.reference for grading_item in self.booked}

    def report(self):
        return {'name': self.position, 'from': self.dates[0].isoformat(),
                'through': self.dates[1].isoformat(), 'eligible': len(self.booked),
                'excluded': [{'reference': code, 'reason': grading_reason} for code, grading_reason in self.excluded]}

@dataclass(frozen=True, slots=True)
class grading_Clock:
    opened: datetime
    fit_end: datetime
    calibration_end: datetime
    scored: datetime
    embargo_hours: int

    def __post_init__(self):
        if any(t.utcoffset() is None for t in (self.opened, self.fit_end, self.calibration_end, self.scored)):
            raise ValueError('回放时间须带时区')
        if not self.opened < self.fit_end < self.calibration_end < self.scored:
            raise ValueError('回放时间必须递增')
        if not 0 <= self.embargo_hours <= 48:
            raise ValueError('隔离期间超限')

@dataclass(frozen=True, slots=True)
class grading_Replay:
    fit: grading_Window
    calibration: grading_Window
    audit: grading_Window
    live: tuple[grading_Record, ...]
    carried: tuple[str, ...]

    def sections(self):
        return [self.fit.report(), self.calibration.report(), self.audit.report()]
