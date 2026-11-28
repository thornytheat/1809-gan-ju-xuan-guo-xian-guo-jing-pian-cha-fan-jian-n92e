from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import grading_CLASSIFICATION, grading_BASE_CAPACITY
from .grading_card.service import grading_reconcile_delivery
from .orchards_at_cut.contracts import grading_Clock
from .orchards_at_cut.service import grading_for_decision, grading_revision_chain, grading_embargo_audit, grading_clock_diagnostics, grading_cutoff_comparison
from .size_profile.service import grading_learn_geometry, grading_signal_row, grading_support_check, grading_perturbation_paths, grading_feature_quality, grading_summarize_feature_flags
from .fruit_knn.service import grading_fit, grading_paired, grading_local_sensitivity, grading_measurement_uncertainty, grading_grouped_fit_effects, grading_attribution_breakdown, grading_scored_revisions, grading_low_high_accounts
from .packline_score.service import grading_calibrate, grading_evaluate, grading_benchmark, grading_audit_residuals, grading_reliability_points, grading_choose_operating_threshold
from .harvest_shift.service import grading_watch, grading_conditional_population, grading_isolate_mix, grading_paired_historical_reasons, grading_observable_shift_alerts
from .size_repick.service import grading_build_plan, grading_judge, grading_affected, grading_reserve_sensitivity, grading_availability_impact
from .trial_tuning.service import grading_trial_advice
from .grade_docket.service import grading_fingerprint

grading_DATA = Path(__file__).resolve().parents[2]/'sample_data'
grading_DEFAULT_INPUT = grading_DATA/'citralign-business-export.csv'
grading_DEFAULT_CLOCK = grading_DATA/'decision-window.json'


class Session:
    def __init__(self, source=grading_DEFAULT_INPUT, specification=grading_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = grading_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = grading_reconcile_delivery(payload)
        self.replay = grading_for_decision(self.source.rows,self.clock)
        grading_training = tuple(grading_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(grading_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(grading_signal_row(row) for row in self.replay.audit.booked)
        self.training = grading_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:grading_signal_row(row) for row in self.replay.live}
        self.geometry = grading_learn_geometry(grading_training)
        self.model = grading_fit(grading_training)
        self.calibration = grading_calibrate(grading_paired(self.model,cal_rows),grading_CLASSIFICATION)
        baseline = grading_benchmark([row.target for row in grading_training if not row.censored],grading_CLASSIFICATION)
        self.validation = grading_evaluate(grading_paired(self.model,audit_rows),self.calibration,baseline,grading_CLASSIFICATION)
        self.shift = grading_watch(grading_training,tuple(self.live_signals.values()),self.geometry)
        self.candidates = tuple(grading_judge(ticket,self.live_signals[ticket.reference],self.calibration,
                                      grading_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in grading_training}),self.model)
                                for ticket in self.replay.live)
        self.data_key = grading_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'citralign-1'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':grading_embargo_audit(self.replay),'validation':self.validation.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = grading_paired(self.model,self.audit)
        return {'timeline':grading_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':grading_feature_quality(self.training,self.geometry),
                'training_residuals':grading_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':grading_low_high_accounts(self.model,incoming),
                'shift_alerts':grading_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':grading_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':grading_audit_residuals(evaluation,self.calibration),
                'reliability':grading_reliability_points(evaluation,self.calibration),
                'operating_threshold':grading_choose_operating_threshold(grading_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':grading_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':grading_scored_revisions(self.model,self.audit),
                'conditional_drift':grading_conditional_population(self.shift,self.training,incoming),
                'composition':grading_isolate_mix(self.training,incoming),
                'capacity_sensitivity':grading_reserve_sensitivity(self.candidates,grading_BASE_CAPACITY,()),
                'area_impact':grading_availability_impact(self.candidates,grading_BASE_CAPACITY)}

    def preview(self, capacity=grading_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        plan = grading_build_plan(self.candidates,capacity,scenario['unavailable'])
        key = grading_fingerprint({'source':self.data_key,'scenario':scenario})
        return key, plan, scenario

    def document(self, capacity=grading_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[grading_item.public() for grading_item in plan.queue], 'evidence':self.evidence()}

    def trial_advice(self, reference):
        source = self.by_reference[reference]
        ticket = next(grading_item for grading_item in self.candidates if grading_item.reference == reference)
        return grading_trial_advice(source, self.model, self.calibration, self.replay.fit.booked, ticket.cutoff)

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(grading_item for grading_item in self.candidates if grading_item.reference == reference)
        return {**ticket.public(), 'record': source.public(),
                'revisions': grading_revision_chain(self.source.rows, reference, self.clock.scored),
                'sensitivity': grading_local_sensitivity(self.model, self.live_signals[reference]),
                'measurement_bounds': grading_measurement_uncertainty(self.model, grading_perturbation_paths(source, self.geometry)),
                'importance': grading_attribution_breakdown(self.model, self.live_signals[reference]),
                'cutoff_transition': grading_cutoff_comparison(self.source.rows, reference, self.clock.calibration_end, self.clock.scored),
                'trial_advice': self.trial_advice(reference).public()}

    def rejection_manifest(self):
        return [asdict(grading_item) for grading_item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':grading_affected(before,after)}
