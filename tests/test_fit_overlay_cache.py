import unittest
from devil_designer.fit_map import OverlayCache, vertex_ratios, world_points


class OverlayCacheTests(unittest.TestCase):
    def test_static_builder_runs_once_for_the_same_key(self):
        cache = OverlayCache()
        calls = []
        def build():
            calls.append(1)
            return 'rest'
        self.assertEqual(cache.remember_static('a', build), 'rest')
        self.assertEqual(cache.remember_static('a', build), 'rest')
        self.assertEqual(calls, [1])
        self.assertEqual(cache.remember_static('b', build), 'rest')
        self.assertEqual(calls, [1, 1])

    def test_frame_builder_rebuilds_when_the_pose_key_changes(self):
        cache = OverlayCache()
        calls = []
        def build():
            calls.append(len(calls) + 1)
            return calls[-1]
        self.assertEqual(cache.remember_frame(('frame', 1), build), 1)
        self.assertEqual(cache.remember_frame(('frame', 1), build), 1)
        self.assertEqual(cache.remember_frame(('frame', 2), build), 2)
        self.assertEqual(calls, [1, 2])

    def test_clear_drops_cached_overlay_data(self):
        cache = OverlayCache()
        cache.remember_static('a', lambda: 1)
        cache.remember_frame('b', lambda: 2)
        cache.clear()
        self.assertEqual(cache.static, {})
        self.assertEqual(cache.frames, {})

    def test_world_points_applies_matrix_and_unit_scale(self):
        local = [(1, 0, 0), (0, 2, 0)]
        matrix = ((0, -1, 0, 4), (1, 0, 0, 5), (0, 0, 1, 6), (0, 0, 0, 1))
        world = world_points(local, matrix, unit=2)
        self.assertEqual([tuple(point) for point in world], [(8.0, 12.0, 12.0), (4.0, 10.0, 12.0)])

    def test_numpy_ratios_match_known_stretch(self):
        rest = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
        current = [tuple(value * 1.2 for value in point) for point in rest]
        edges = [(0, 1), (1, 2), (2, 3), (0, 3), (0, 2)]
        for ratio in vertex_ratios(rest, current, edges):
            self.assertAlmostEqual(ratio, 1.2)
