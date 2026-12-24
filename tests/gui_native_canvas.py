from pathlib import Path
from types import SimpleNamespace
import json
import sys
import traceback
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
bpy.context.preferences.view.show_splash = False
import devil_designer
from devil_designer import editor, native
from devil_designer.core import Document


def run():
    report = []

    def check(ok, label):
        if not ok:
            raise AssertionError(label)
        report.append(label)

    try:
        devil_designer.register()
        area = next(item for item in bpy.context.screen.areas if item.type == 'VIEW_3D')
        region = next(item for item in area.regions if item.type == 'WINDOW')
        with bpy.context.temp_override(area=area, region=region):
            result = bpy.ops.devil_designer.native_canvas('INVOKE_DEFAULT')
        check(result == {'FINISHED'}, 'native canvas operator finishes after opening the host')
        views = [item for item in bpy.context.screen.areas if item.type == 'VIEW_3D']
        check(len(views) >= 2, 'screen splits into a pattern area and a 3D view')
        pattern = native.area_by_pointer(bpy.context.window, bpy.context.window_manager.dd_pattern_area)
        scene_area = native.area_by_pointer(bpy.context.window, bpy.context.window_manager.dd_scene_area)
        check(pattern is not None and scene_area is not None, 'pattern and 3D areas are tagged')
        check(native.is_pattern_area(pattern), 'left or tagged area is the pattern canvas')
        check(pattern.spaces.active.show_region_ui, 'pattern area shows the native sidebar')
        check(any(region.type == 'UI' for region in pattern.regions), 'pattern area has a UI region')
        check(any(region.type == 'HEADER' for region in pattern.regions), 'pattern area has a native header')
        op = editor._active
        check(op is not None and op.native and not op._closed, 'existing pattern editor runs in native mode')
        check(op._area == pattern, 'editor draws in the dedicated pattern area')
        pattern_region = next(item for item in pattern.regions if item.type == 'WINDOW')
        canvas = op.canvas_layout.canvas
        start = (pattern_region.x + canvas.x + canvas.w * 0.35, pattern_region.y + canvas.y + canvas.h * 0.35)
        end = (pattern_region.x + canvas.x + canvas.w * 0.55, pattern_region.y + canvas.y + canvas.h * 0.55)

        def event(kind, value='PRESS', point=None, **kw):
            x, y = point or start
            values = dict(type=kind, value=value, mouse_x=x, mouse_y=y, ctrl=False, shift=False, alt=False)
            values.update(kw)
            return SimpleNamespace(**values)

        op.choose_tool('RECTANGLE')
        op.handle_event(bpy.context, event('LEFTMOUSE', point=start))
        op.handle_event(bpy.context, event('MOUSEMOVE', value='NOTHING', point=end))
        op.handle_event(bpy.context, event('LEFTMOUSE', 'RELEASE', point=end))
        check(len(Document.loads(bpy.context.scene.dd_document).patterns) >= 1, 'rectangle drag edits the pattern document')
        scene_region = next(item for item in scene_area.regions if item.type == 'WINDOW')
        outside = event('G', point=(scene_region.x + scene_region.width * 0.5, scene_region.y + scene_region.height * 0.5))
        check(op.handle_event(bpy.context, outside) == {'PASS_THROUGH'},
              'Blender shortcuts pass through while the cursor is over the 3D view')
        check(native.DD_PT_native_garment.poll(SimpleNamespace(area=pattern)), 'N-panel poll accepts the pattern area')
        check(not native.DD_PT_native_garment.poll(SimpleNamespace(area=scene_area)), 'N-panel poll rejects the 3D view')
        bpy.ops.devil_designer.close_native_canvas()
        check(editor._active is None, 'closing the native host ends the editor')
        devil_designer.unregister()
        output = ROOT / 'scratch' / 'native-gui-report.json'
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps({'passed': report}, indent=2), encoding='utf-8')
        print('ALL NATIVE GUI CHECKS PASSED')
        print('\n'.join(report))
        bpy.ops.wm.quit_blender()
    except Exception:
        traceback.print_exc()
        print('GUI TEST FAILED: native canvas')
        bpy.ops.wm.quit_blender()
        raise


if __name__ == '__main__':
    run()
