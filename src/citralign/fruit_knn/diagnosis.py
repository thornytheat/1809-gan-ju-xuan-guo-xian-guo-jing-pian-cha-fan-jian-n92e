from statistics import mean, median
from .service import grading_paired


def grading_error_band(model, rows):
    grading_guesses = grading_paired(model,rows)
    grading_errors = sorted(abs(prediction-grading_record.target) for prediction,grading_record in grading_guesses if grading_record.target is not None and not grading_record.censored)
    if not grading_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(grading_errors),'mean':mean(grading_errors),'median':median(grading_errors),'maximum':grading_errors[-1]}


def grading_stable_slice(model, rows):
    grading_bulk = grading_paired(model,rows)
    grading_worst = max((abs(prediction-model.predict(grading_item.number)) for prediction,grading_item in grading_bulk),default=0.)
    return {'samples':len(grading_bulk),'singleton_delta':grading_worst,'passed':grading_worst<=1e-8}
