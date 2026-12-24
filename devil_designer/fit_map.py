import numpy as np


NEUTRAL = .03
SATURATION = .15


def vertex_ratios(rest, current, edges):
    if len(rest) != len(current):
        raise ValueError('Fit map needs matching flat and simulated vertices.')
    count = len(rest)
    if count == 0:
        return []
    rest_points = np.asarray(rest, dtype=float)
    current_points = np.asarray(current, dtype=float)
    rest_totals = np.zeros(count, dtype=float)
    current_totals = np.zeros(count, dtype=float)
    if edges:
        pairs = np.asarray(tuple(edges), dtype=int)
        if pairs.size:
            starts = pairs[:, 0]
            ends = pairs[:, 1]
            rest_length = np.linalg.norm(rest_points[starts] - rest_points[ends], axis=1)
            current_length = np.linalg.norm(current_points[starts] - current_points[ends], axis=1)
            valid = rest_length > 1e-12
            np.add.at(rest_totals, starts[valid], rest_length[valid])
            np.add.at(rest_totals, ends[valid], rest_length[valid])
            np.add.at(current_totals, starts[valid], current_length[valid])
            np.add.at(current_totals, ends[valid], current_length[valid])
    ratios = np.ones(count, dtype=float)
    usable = rest_totals > 0
    ratios[usable] = current_totals[usable] / rest_totals[usable]
    return [float(value) for value in ratios]


def ratio_color(ratio):
    deformation = abs(ratio - 1.0)
    strength = 0.0 if deformation <= NEUTRAL + 1e-12 else 1.0 if deformation >= SATURATION - 1e-12 else (deformation - NEUTRAL) / (SATURATION - NEUTRAL)
    return (1.0, 1.0 - strength, 1.0 - strength, 1.0) if ratio > 1.0 else (1.0 - strength, 1.0 - strength, 1.0, 1.0)


def ratio_colors(ratios):
    return [ratio_color(ratio) for ratio in ratios]


def surface_edges(faces):
    return sorted({tuple(sorted((start, face[(index + 1) % len(face)])))
                   for face in faces for index, start in enumerate(face)})


def mesh_local_positions(mesh):
    count = len(mesh.vertices)
    values = np.empty(count * 3, dtype=np.float32)
    getter = getattr(mesh.vertices, 'foreach_get', None)
    if getter is not None:
        getter('co', values)
        return values.reshape(count, 3).astype(float)
    return np.array([tuple(vertex.co) for vertex in mesh.vertices], dtype=float).reshape(count, 3)


def attribute_vectors(attribute):
    count = len(attribute.data)
    values = np.empty(count * 3, dtype=np.float32)
    getter = getattr(attribute.data, 'foreach_get', None)
    if getter is not None:
        getter('vector', values)
        return values.reshape(count, 3).astype(float)
    return np.array([tuple(item.vector) for item in attribute.data], dtype=float).reshape(count, 3)


def world_points(local, matrix, unit=1.0):
    points = np.asarray(local, dtype=float).reshape(-1, 3)
    transform = np.asarray(matrix, dtype=float)
    world = points @ transform[:3, :3].T + transform[:3, 3]
    if unit != 1.0:
        world = world * unit
    return world


def mesh_faces(mesh):
    return [tuple(face.vertices) for face in mesh.polygons]


class OverlayCache:
    def __init__(self):
        self.static = {}
        self.frames = {}

    def remember_static(self, key, builder):
        cached = self.static.get(key)
        if cached is None:
            cached = builder()
            self.static[key] = cached
        return cached

    def remember_frame(self, key, builder):
        cached = self.frames.get(key)
        if cached is None:
            cached = builder()
            self.frames[key] = cached
            if len(self.frames) > 8:
                self.frames = {key: cached}
        return cached

    def clear(self):
        self.static.clear()
        self.frames.clear()
