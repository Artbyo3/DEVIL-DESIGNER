LIVE_FRAMES = 1000000
SIM_FPS = 30

_SAVE_RELOCK = []


def lock_timeline(scene, sim_fps=SIM_FPS):
    if 'dd_timeline' not in scene:
        scene['dd_timeline'] = [scene.frame_end,scene.render.fps,scene.render.fps_base]
        scene['dd_timeline_sync'] = scene.sync_mode
    settings = ((scene,'frame_end',max(scene.frame_end,scene.frame_start+LIVE_FRAMES)),(scene.render,'fps',sim_fps),
                (scene.render,'fps_base',1),(scene,'sync_mode','NONE'))
    for owner,name,value in settings:
        if getattr(owner,name) != value:
            setattr(owner,name,value)


def restore_timeline(scene):
    if 'dd_timeline' in scene:
        end,fps,base = scene.pop('dd_timeline')
        scene.frame_end,scene.render.fps,scene.render.fps_base = int(end),int(fps),base
        scene.sync_mode = scene.pop('dd_timeline_sync',scene.sync_mode)


def restore_locked_timelines(scenes):
    for scene in scenes:
        restore_timeline(scene)


def prepare_timelines_for_save(scenes):
    _SAVE_RELOCK.clear()
    for scene in scenes:
        if 'dd_timeline' in scene:
            restore_timeline(scene)
            _SAVE_RELOCK.append(scene)


def relock_timelines_after_save(sim_fps=SIM_FPS):
    scenes = list(_SAVE_RELOCK)
    _SAVE_RELOCK.clear()
    for scene in scenes:
        try:
            lock_timeline(scene, sim_fps)
        except (ReferenceError, KeyError, AttributeError, TypeError):
            pass
