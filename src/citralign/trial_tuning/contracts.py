from dataclasses import dataclass

# 可调两项设定：滚筒间距与皮带速度偏差。
grading_TUNABLE_FIELDS = ('roller_gap', 'speed_gap')
# 小幅试调网格：4% 量程为一档，最多两档，符号为试调方向。
grading_TRIAL_STEPS = (-2, -1, 0, 1, 2)
# 推荐组合必须保留的跨线安全余量（果径偏离度，毫米）。
grading_SAFETY_MARGIN = 0.5


@dataclass(frozen=True, slots=True)
class grading_TrialOption:
    roller_step: int
    speed_step: int
    roller_gap: float
    speed_gap: float
    expected: float
    worst_case: float
    margin: float
    within_envelope: bool
    reasons: tuple[str, ...]

    @property
    def adjustment(self):
        return abs(self.roller_step) + abs(self.speed_step)

    @property
    def recommended(self):
        return not self.reasons

    def public(self):
        return {'roller_step': self.roller_step, 'speed_step': self.speed_step,
                'roller_gap': round(self.roller_gap, 6), 'speed_gap': round(self.speed_gap, 6),
                'expected': round(self.expected, 6), 'worst_case': round(self.worst_case, 6),
                'margin': round(self.margin, 6), 'recommended': self.recommended,
                'within_envelope': self.within_envelope, 'reasons': list(self.reasons)}


@dataclass(frozen=True, slots=True)
class grading_TrialAdvice:
    reference: str
    cutoff: float
    current: grading_TrialOption
    options: tuple[grading_TrialOption, ...]
    recommendation: grading_TrialOption | None
    note: str

    def public(self):
        return {'reference': self.reference, 'cutoff': round(self.cutoff, 6),
                'current': self.current.public(),
                'options': [option.public() for option in self.options],
                'recommendation': self.recommendation.public() if self.recommendation else None,
                'note': self.note}
