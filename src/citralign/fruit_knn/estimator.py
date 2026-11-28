import numpy as np


def train(x,y,censored):
    grading_center = np.median(x,axis=0)
    grading_median_distance = np.median(np.abs(x-grading_center),axis=0)
    grading_width = np.maximum(grading_median_distance,.12)
    grading_scaled = (x-grading_center)/grading_width
    grading_distance_weights = np.r_[np.ones(4),np.full(x.shape[1]-4,.34)]
    grading_count = min(13,len(x))
    def forecast(matrix):
        grading_result = []
        for ticket in (matrix-grading_center)/grading_width:
            grading_distances = np.sqrt((((grading_scaled-ticket)**2)*grading_distance_weights).sum(axis=1))
            grading_neighbors = np.argsort(grading_distances,kind='stable')[:grading_count]
            grading_zero = grading_distances<1e-10
            if grading_zero.any():
                grading_result.append(float(np.mean(y[grading_zero])))
            else:
                grading_trust = 1/(grading_distances[grading_neighbors]+.13)**1.6
                grading_result.append(float(np.average(y[grading_neighbors],weights=grading_trust)))
        return np.asarray(grading_result)
    return forecast, {'neighbor_count':grading_count,'robust_width':grading_width.tolist(),'distance_power':1.6}
