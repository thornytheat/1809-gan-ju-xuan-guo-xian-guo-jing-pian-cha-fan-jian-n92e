import numpy as np
from .contracts import grading_FeatureShift


def grading_hist_counts(values, cuts):
    grading_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(grading_assignments, minlength=len(cuts)+1)


def grading_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        grading_center = float(source[0])
        return (grading_center-max(1e-8, abs(grading_center)*1e-7), grading_center+max(1e-8, abs(grading_center)*1e-7))
    return tuple(float(grading_bound) for grading_bound in np.unique(raw) if source.min() < grading_bound < source.max())


def grading_stabilized_distribution(counts):
    grading_padded = np.asarray(counts, dtype=float) + .5
    return grading_padded / grading_padded.sum()


def grading_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    grading_ref = grading_stabilized_distribution(reference_counts)
    grading_new = grading_stabilized_distribution(live_counts)
    return float(np.sum((grading_new-grading_ref)*np.log(grading_new/grading_ref)))


def grading_column_shift(name, train, live):
    cuts = grading_fit_breaks(train)
    grading_old = grading_hist_counts(train, cuts)
    grading_new = grading_hist_counts(live, cuts)
    return grading_FeatureShift(name, grading_psi(grading_old,grading_new), len(train), len(live),
                        tuple(int(v) for v in grading_old), tuple(int(v) for v in grading_new), cuts)
