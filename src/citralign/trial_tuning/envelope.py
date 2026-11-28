from ..size_profile.derivations import grading_scaled_inputs

# 归一化坐标放大为整数，保证凸包叉积判定不引入浮点误差。
grading_COORD_SCALE = 10 ** 9


def _point(readings):
    _, roller_gap, _, speed_gap = grading_scaled_inputs(readings)
    return round(roller_gap * grading_COORD_SCALE), round(speed_gap * grading_COORD_SCALE)


def _cross(origin, left, right):
    return ((left[0] - origin[0]) * (right[1] - origin[1])
            - (left[1] - origin[1]) * (right[0] - origin[0]))


def _convex_hull(points):
    points = sorted(set(points))
    if len(points) <= 1:
        return tuple(points)
    lower = []
    for point in points:
        while len(lower) >= 2 and _cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper = []
    for point in reversed(points):
        while len(upper) >= 2 and _cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return tuple(lower[:-1] + upper[:-1])


def _bounding_box(points):
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    low_x, high_x, low_y, high_y = min(xs), max(xs), min(ys), max(ys)
    return ((low_x, low_y), (high_x, low_y), (high_x, high_y), (low_x, high_y))


def _on_segment(origin, end, point):
    return (_cross(origin, end, point) == 0
            and min(origin[0], end[0]) <= point[0] <= max(origin[0], end[0])
            and min(origin[1], end[1]) <= point[1] <= max(origin[1], end[1]))


def _inside_polygon(point, polygon):
    if not polygon:
        return False
    if len(polygon) < 3:
        return any(_on_segment(polygon[i], polygon[(i + 1) % len(polygon)], point)
                   for i in range(len(polygon)))
    sign = 0
    for index in range(len(polygon)):
        turn = _cross(polygon[index], polygon[(index + 1) % len(polygon)], point)
        if turn == 0:
            return _on_segment(polygon[index], polygon[(index + 1) % len(polygon)], point)
        direction = 1 if turn > 0 else -1
        if sign == 0:
            sign = direction
        elif sign != direction:
            return False
    return True


class grading_OperatingEnvelope:
    """本工位历史工况：同工位训练样本在（滚筒间距，皮带速度）平面上的凸包。"""

    def __init__(self, points, degraded):
        self.polygon = points
        self.degraded = degraded
        if degraded and points:
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            self._box = (min(xs), max(xs), min(ys), max(ys))
        else:
            self._box = None

    @classmethod
    def from_training(cls, training_rows, area):
        scoped = tuple(row for row in training_rows if row.area == area)
        points = tuple(_point(row.readings) for row in scoped)
        hull = _convex_hull(points)
        if len(hull) >= 3:
            return cls(hull, False)
        # 同工位样本不足或共线时，退化为轴对齐包络并显式标注。
        return cls(_bounding_box(points) if points else (), True)

    def contains_readings(self, readings):
        point = _point(readings)
        if self._box is not None:
            low_x, high_x, low_y, high_y = self._box
            return low_x <= point[0] <= high_x and low_y <= point[1] <= high_y
        if not self.polygon:
            return False
        return _inside_polygon(point, self.polygon)
