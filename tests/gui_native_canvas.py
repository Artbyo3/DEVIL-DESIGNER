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


def tool_ids(items):
    found = []
    for item in items:
        if item is None:
            continue
        if isinstance(item, tuple) and not hasattr(item, 'idname'):
            found.extend(tool_ids(item))
        else:
            identity = getattr(item, 'idname', '')
            if identity:
                found.append(identity)
    return found


def write_report(payload):
    output = ROOT / 'scratch' / 'native-gui-report.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    runner = ROOT / 'scratch' / 'native_canvas-report.json'
    runner.write_text(json.dumps(payload, indent=2), encoding='utf-8')


def run():
    report = []
    state = {'phase': 'open', 'waits': 0}

    def check(ok, label):
        if not ok:
            raise AssertionError(label)
        report.append(label)

    def fail(exc):
        traceback.print_exc()
        write_report({'error': str(exc), 'passed': report})
        print('GUI TEST FAILED: native canvas')
        bpy.ops.wm.quit_blender()

    def finish_ok():
        write_report({'passed': report})
        print('ALL NATIVE GUI CHECKS PASSED')
        print('\n'.join(report))
        bpy.ops.wm.quit_blender()

    def host_ready():
        window = bpy.context.window
        if not native.workspace_screen_ready(window):
            return False
        if editor._active is None or not getattr(editor._active, 'native', False):
            return False
        views = [item for item in window.screen.areas if item.type == 'VIEW_3D']
        if len(views) < 2:
            return False
        pattern = native.area_by_pointer(window, bpy.context.window_manager.dd_pattern_area)
        if pattern is None:
            return False
        ui_region = next((region for region in pattern.regions if region.type == 'UI'), None)
        return ui_region is not None and ui_region.active_panel_category == 'Devil Designer'

    def classic_ready():
        previous = bpy.context.window_manager.dd_previous_workspace
        return bpy.context.window.workspace.name == previous and bpy.context.screen is not None

    def exercise():
        pattern = native.area_by_pointer(bpy.context.window, bpy.context.window_manager.dd_pattern_area)
        scene_area = native.area_by_pointer(bpy.context.window, bpy.context.window_manager.dd_scene_area)
        check(bpy.data.workspaces.get('Layout') is not None, 'opening the workspace leaves Layout named Layout')
        check(bpy.context.workspace.name == native.WORKSPACE_NAME, 'Devil Designer workspace is active')
        views = [item for item in bpy.context.screen.areas if item.type == 'VIEW_3D']
        check(len(views) >= 2, 'workspace splits into a pattern area and a 3D view')
        check(pattern is not None and scene_area is not None, 'pattern and 3D areas are tagged')
        check(pattern.x < scene_area.x, 'pattern area opens on the left of the 3D view')
        check(native.is_pattern_area(pattern), 'left tagged area is the pattern canvas')
        check(not native.is_pattern_area(scene_area), 'right 3D view is not the pattern canvas')
        check(pattern.spaces.active.show_region_ui, 'pattern area shows the native sidebar')
        check(pattern.spaces.active.show_region_toolbar, 'pattern area shows the native toolbar')
        check(any(region.type == 'UI' for region in pattern.regions), 'pattern area has a UI region')
        check(any(region.type == 'HEADER' for region in pattern.regions), 'pattern area has a native header')
        ui_region = next(region for region in pattern.regions if region.type == 'UI')
        check(ui_region.active_panel_category == 'Devil Designer', 'pattern sidebar opens on the Devil Designer tab')
        from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active
        with bpy.context.temp_override(area=pattern, workspace=bpy.context.workspace):
            pattern_tools = tool_ids(VIEW3D_PT_tools_active.tools_from_context(bpy.context))
        with bpy.context.temp_override(area=scene_area, workspace=bpy.context.workspace):
            scene_tools = tool_ids(VIEW3D_PT_tools_active.tools_from_context(bpy.context))
        check(pattern_tools and all(name.startswith('devil_designer.') for name in pattern_tools),
              'pattern toolbar shows only Devil Designer tools')
        check(scene_tools and not any(name.startswith('devil_designer.') for name in scene_tools),
              'drape toolbar keeps Blender tools and hides pattern tools')
        check(not any(name.startswith('builtin.') for name in pattern_tools),
              'pattern toolbar hides Object Mode tools')
        op = editor._active
        check(op is not None and op.native and not op._closed, 'existing pattern editor runs in native mode')
        check(op._area == pattern, 'editor draws in the dedicated pattern area')
        check(op.canvas_layout.buttons == {}, 'native layout has no custom GPU dock buttons')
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
        check(native.DD_PT_native_garment.poll(SimpleNamespace(area=pattern, workspace=bpy.context.workspace)),
              'N-panel poll accepts the pattern area')
        check(not native.DD_PT_native_garment.poll(SimpleNamespace(area=scene_area, workspace=bpy.context.workspace)),
              'N-panel poll rejects the 3D view')
        with bpy.context.temp_override(area=pattern, region=pattern_region, workspace=bpy.context.workspace):
            bpy.ops.devil_designer.close_native_canvas()
        check(editor._active is None, 'closing the native host ends the editor')
        previous = bpy.context.window_manager.dd_previous_workspace
        layout = bpy.data.workspaces.get(previous) or bpy.data.workspaces.get('Layout')
        bpy.context.window.workspace = layout
        state['phase'] = 'classic'

    def open_classic():
        classic_area = next(item for item in bpy.context.screen.areas if item.type == 'VIEW_3D')
        classic_region = next(item for item in classic_area.regions if item.type == 'WINDOW')
        with bpy.context.temp_override(area=classic_area, region=classic_region):
            classic = bpy.ops.devil_designer.pattern_editor('INVOKE_DEFAULT')
        check('RUNNING_MODAL' in classic, 'classic overlay editor still opens')
        check(editor._active is not None and not editor._active.native, 'classic overlay is not the native host')
        check(not native.DD_PT_native_garment.poll(bpy.context), 'native N-panel stays hidden in the normal workspace')
        editor.close_active()
        devil_designer.unregister()
        finish_ok()

    def later():
        try:
            state['waits'] += 1
            if state['phase'] == 'open':
                if not host_ready():
                    if state['waits'] > 80:
                        raise AssertionError('native pattern host did not open')
                    return 0.05
                exercise()
                state['waits'] = 0
                return 0.05
            if state['phase'] == 'classic':
                if not classic_ready():
                    if state['waits'] > 80:
                        raise AssertionError('previous workspace did not return')
                    return 0.05
                open_classic()
                return None
        except Exception as exc:
            fail(exc)
            return None
        return None

    try:
        devil_designer.register()
        area = next(item for item in bpy.context.screen.areas if item.type == 'VIEW_3D')
        region = next(item for item in area.regions if item.type == 'WINDOW')
        with bpy.context.temp_override(area=area, region=region):
            result = bpy.ops.devil_designer.native_canvas('INVOKE_DEFAULT')
        check(result == {'FINISHED'}, 'native canvas operator finishes after opening the host')
        bpy.app.timers.register(later, first_interval=0.05)
    except Exception as exc:
        fail(exc)


if __name__ == '__main__':
    run()
