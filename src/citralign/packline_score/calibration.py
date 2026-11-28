import math
import numpy as np
from .contracts import grading_Calibration


def grading_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def grading_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def grading_residual_radius(residuals):
    residuals = sorted(float(abs(grading_error)) for grading_error in residuals)
    if not residuals:
        return 0.0
    grading_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[grading_rank - 1]


def grading_calibrate(pairs, classification):
    grading_known = grading_observed_pairs(pairs)
    if not grading_known:
        return grading_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    grading_estimated, grading_measured = np.asarray(grading_known, dtype=float).T
    if classification and len(set(grading_measured)) < 2:
        return grading_Calibration(0., 1., grading_residual_radius(grading_estimated-grading_measured), len(grading_known), 'SINGLE_CLASS', classification)
    if len(grading_known) < 8:
        return grading_Calibration(0., 1., grading_residual_radius(grading_estimated-grading_measured), len(grading_known), 'LOW_SUPPORT', classification)
    if classification:
        grading_limited = np.clip(grading_estimated, 1e-6, 1.-1e-6)
        logits = np.log(grading_limited / (1-grading_limited))
        grading_alternatives = []
        for grading_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            grading_probabilities = grading_stable_probability(logits / grading_temp)
            grading_alternatives.append((float(np.mean((grading_probabilities-grading_measured)**2)), abs(grading_temp-1.), grading_temp))
        grading_temperature = min(grading_alternatives)[2]
        grading_shaped = grading_stable_probability(logits / grading_temperature)
        grading_spread = float(np.var(grading_shaped))
        grading_slope = float(np.clip(np.mean((grading_shaped-grading_shaped.mean()) * (grading_measured-grading_measured.mean())) / (grading_spread+.022), .50, 1.35))
        grading_bias = float((grading_measured.mean() - grading_slope * grading_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        grading_candidate = np.clip(grading_bias+grading_slope*grading_estimated, 0., 1.)
        if np.mean((grading_candidate-grading_measured)**2) >= np.mean((grading_estimated-grading_measured)**2):
            grading_bias, grading_slope, grading_candidate = 0., 1., grading_estimated
        return grading_Calibration(grading_bias, grading_slope, grading_residual_radius(grading_candidate-grading_measured), len(grading_known), 'AFFINE_VALIDATED', True)
    grading_bias = float(np.median(grading_measured-grading_estimated))
    return grading_Calibration(grading_bias, 1., grading_residual_radius(grading_measured-grading_estimated-grading_bias), len(grading_known), 'RESIDUAL_VALIDATED', False)
