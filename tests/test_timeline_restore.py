import unittest
from pathlib import Path
from types import SimpleNamespace
from devil_designer import timeline
from devil_designer.timeline import (LIVE_FRAMES, lock_timeline, prepare_timelines_for_save,
                                     relock_timelines_after_save, restore_locked_timelines, restore_timeline)


class FakeScene(dict):
    def __init__(self, frame_end=250, fps=24, fps_base=1.0, sync_mode='AUDIO_SYNC', frame_start=1):
        super().__init__()
        self.frame_end = frame_end
        self.frame_start = frame_start
        self.render = SimpleNamespace(fps=fps, fps_base=fps_base)
        self.sync_mode = sync_mode


def clock(scene):
    return (scene.frame_end, scene.render.fps, scene.render.fps_base, scene.sync_mode)


class TimelineRestoreTests(unittest.TestCase):
    def setUp(self):
        timeline._SAVE_RELOCK.clear()

    def test_lock_stores_originals_and_extends_the_clock(self):
        scene = FakeScene()
        original = clock(scene)
        lock_timeline(scene)
        self.assertEqual(scene['dd_timeline'], [original[0], original[1], original[2]])
        self.assertEqual(scene['dd_timeline_sync'], original[3])
        self.assertEqual(scene.frame_end, scene.frame_start + LIVE_FRAMES)
        self.assertEqual(scene.render.fps, 30)
        self.assertEqual(scene.sync_mode, 'NONE')

    def test_restore_returns_the_saved_clock(self):
        scene = FakeScene()
        original = clock(scene)
        lock_timeline(scene)
        restore_timeline(scene)
        self.assertEqual(clock(scene), original)
        self.assertNotIn('dd_timeline', scene)
        self.assertNotIn('dd_timeline_sync', scene)

    def test_save_writes_the_original_clock_then_relocks_for_the_live_drape(self):
        scene = FakeScene()
        original = clock(scene)
        lock_timeline(scene)
        prepare_timelines_for_save([scene])
        self.assertEqual(clock(scene), original)
        self.assertNotIn('dd_timeline', scene)
        relock_timelines_after_save()
        self.assertEqual(scene.frame_end, scene.frame_start + LIVE_FRAMES)
        self.assertIn('dd_timeline', scene)
        restore_timeline(scene)
        self.assertEqual(clock(scene), original)

    def test_load_restores_a_file_saved_while_the_clock_was_locked(self):
        scene = FakeScene()
        original = clock(scene)
        lock_timeline(scene)
        locked = clock(scene)
        restore_locked_timelines([scene])
        self.assertNotEqual(locked, original)
        self.assertEqual(clock(scene), original)
        self.assertNotIn('dd_timeline', scene)

    def test_sim_fps_matches_the_solver_clock(self):
        source = Path(__file__).resolve().parents[1].joinpath('devil_designer', 'xpbd.py').read_text(encoding='utf-8')
        self.assertIn('SIM_FPS = 30', source)
        self.assertEqual(timeline.SIM_FPS, 30)

    def test_unlocked_scenes_are_left_alone_on_save_and_load(self):
        scene = FakeScene()
        original = clock(scene)
        prepare_timelines_for_save([scene])
        relock_timelines_after_save()
        restore_locked_timelines([scene])
        self.assertEqual(clock(scene), original)
        self.assertNotIn('dd_timeline', scene)
