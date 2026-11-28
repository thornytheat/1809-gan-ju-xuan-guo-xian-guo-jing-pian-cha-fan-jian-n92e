from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class grading_Receipt:
    revision: int
    fingerprint: str
    operator: str
    issued_at: str
    payload: dict
    supersedes: str | None

    def public(self):
        return {'revision': self.revision, 'fingerprint': self.fingerprint, 'operator': self.operator,
                'issued_at': self.issued_at, 'report': self.payload, 'supersedes': self.supersedes}

@dataclass(frozen=True, slots=True)
class grading_Export:
    contents: bytes
    filename: str
    sha256: str
    row_count: int


class grading_StalePlan(ValueError):
    pass


class grading_ReplayConflict(ValueError):
    pass
