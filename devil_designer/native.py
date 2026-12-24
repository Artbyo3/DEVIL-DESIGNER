import bpy
from bpy.types import Menu, Operator, Panel, WorkSpaceTool
from .canvas import pointer_in_region
from .minimal import DENSITY, FABRICS

WORKSPACE_NAME = 'Devil Designer'
PATTERN_TOOLS = (
    ('devil_designer.select', 'SELECT'),
    ('devil_designer.rectangle', 'RECTANGLE'),
    ('devil_designer.polygon', 'POLYGON'),
    ('devil_designer.ellipse', 'ELLIPSE'),
    ('devil_designer.internal', 'INTERNAL'),
    ('devil_designer.sew', 'SEW'),
    ('devil_designer.pin', 'PIN'),
    ('devil_designer.grab', 'SHAPE'),
)
TOOL_MAP = dict(PATTERN_TOOLS)
KEYMAPS = []
_tools_registered = False
_space_restore = {}
_header_draw = None
_tools_from_context = None
_open_attempts = 0
_open_token = 0


def window_region(area):
    if area is None:
        return None
    return next((region for region in area.regions if region.type == 'WINDOW'), None)


def area_by_pointer(window, pointer_text):
    if window is None or not pointer_text:
        return None
    try:
        pointer = int(pointer_text)
    except ValueError:
        return None
    screen = window.screen
    if screen is None:
        return None
    return next((area for area in screen.areas if area.as_pointer() == pointer), None)


def tagged_pattern_area(area):
    if area is None or area.type != 'VIEW_3D':
        return False
    wm = getattr(bpy.context, 'window_manager', None)
    if wm is None or not getattr(wm, 'dd_native_canvas', False):
        return False
    return str(area.as_pointer()) == getattr(wm, 'dd_pattern_area', '')


def is_pattern_area(area):
    if not tagged_pattern_area(area):
        return False
    workspace = getattr(bpy.context, 'workspace', None)
    if workspace is not None and workspace.name != WORKSPACE_NAME:
        return False
    return True


def pattern_context(context):
    return is_pattern_area(getattr(context, 'area', None))


def native_active():
    wm = getattr(bpy.context, 'window_manager', None)
    return bool(wm is not None and getattr(wm, 'dd_native_canvas', False))


def tag_areas(pattern, scene_area):
    wm = bpy.context.window_manager
    wm.dd_native_canvas = True
    wm.dd_pattern_area = str(pattern.as_pointer())
    wm.dd_scene_area = str(scene_area.as_pointer()) if scene_area is not None else ''


def clear_tags():
    wm = getattr(bpy.context, 'window_manager', None)
    if wm is None:
        return
    if hasattr(wm, 'dd_native_canvas'):
        wm.dd_native_canvas = False
        wm.dd_pattern_area = ''
        wm.dd_scene_area = ''


def remember_space(area):
    if area.as_pointer() in _space_restore:
        return
    space = area.spaces.active
    _space_restore[area.as_pointer()] = dict(
        show_region_ui=space.show_region_ui,
        show_region_toolbar=space.show_region_toolbar,
        show_region_tool_header=space.show_region_tool_header,
        show_gizmo=space.show_gizmo,
        show_overlays=space.overlay.show_overlays,
        show_region_header=space.show_region_header,
    )


def show_pattern_sidebar(area):
    for region in area.regions:
        if region.type == 'UI':
            try:
                region.active_panel_category = 'Devil Designer'
            except Exception:
                pass


def configure_pattern_space(area):
    remember_space(area)
    space = area.spaces.active
    space.show_region_header = True
    space.show_region_ui = True
    space.show_region_toolbar = True
    space.show_region_tool_header = False
    space.show_gizmo = False
    space.overlay.show_overlays = False
    show_pattern_sidebar(area)


def configure_scene_space(area):
    remember_space(area)
    space = area.spaces.active
    space.show_region_header = True
    space.show_gizmo = True
    space.overlay.show_overlays = True


def restore_spaces(window):
    if window is None or window.screen is None:
        _space_restore.clear()
        return
    for area in window.screen.areas:
        saved = _space_restore.pop(area.as_pointer(), None)
        if saved is None or area.type != 'VIEW_3D':
            continue
        space = area.spaces.active
        space.show_region_ui = saved['show_region_ui']
        space.show_region_toolbar = saved['show_region_toolbar']
        space.show_region_tool_header = saved['show_region_tool_header']
        space.show_gizmo = saved['show_gizmo']
        space.overlay.show_overlays = saved['show_overlays']
        space.show_region_header = saved['show_region_header']
    _space_restore.clear()


def find_view3d(context):
    if context.area is not None and context.area.type == 'VIEW_3D':
        return context.area
    screen = context.screen
    if screen is None:
        return None
    return next((area for area in screen.areas if area.type == 'VIEW_3D'), None)


def workspace_screen_ready(window):
    if window is None or window.workspace is None or window.screen is None:
        return False
    if window.workspace.name != WORKSPACE_NAME:
        return False
    screens = list(window.workspace.screens)
    return bool(screens) and window.screen == screens[0]


def ensure_workspace(context):
    window = context.window
    wm = context.window_manager
    current = window.workspace
    target = bpy.data.workspaces.get(WORKSPACE_NAME)
    if current.name != WORKSPACE_NAME:
        wm.dd_previous_workspace = current.name
    if target is None:
        before = {workspace.name for workspace in bpy.data.workspaces}
        with context.temp_override(window=window, screen=window.screen, workspace=current):
            result = bpy.ops.workspace.duplicate()
        if 'FINISHED' not in result:
            raise RuntimeError('Could not create the Devil Designer workspace.')
        target = next((workspace for workspace in bpy.data.workspaces if workspace.name not in before), None)
        if target is None:
            raise RuntimeError('Could not create the Devil Designer workspace.')
        target.name = WORKSPACE_NAME
    if window.workspace != target:
        window.workspace = target
    return target


def split_pattern_layout(context):
    window = context.window
    screen = window.screen
    existing_pattern = area_by_pointer(window, getattr(context.window_manager, 'dd_pattern_area', ''))
    existing_scene = area_by_pointer(window, getattr(context.window_manager, 'dd_scene_area', ''))
    if existing_pattern is not None and existing_scene is not None and existing_pattern.x < existing_scene.x:
        return existing_pattern, existing_scene
    views = [area for area in screen.areas if area.type == 'VIEW_3D']
    if len(views) >= 2:
        pattern = min(views, key=lambda area: area.x)
        scene_area = max(views, key=lambda area: area.x)
        if pattern is not scene_area and pattern.x < scene_area.x:
            return pattern, scene_area
    view = max(views, key=lambda area: area.width * area.height) if views else find_view3d(context)
    if view is None:
        raise ValueError('Open a 3D Viewport before starting the Devil Designer workspace.')
    region = window_region(view)
    with context.temp_override(window=window, screen=screen, area=view, region=region):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    views = [area for area in window.screen.areas if area.type == 'VIEW_3D']
    if len(views) < 2:
        raise ValueError('Could not split the screen into a pattern area and a 3D view.')
    pattern = min(views, key=lambda area: area.x)
    scene_area = max(views, key=lambda area: area.x)
    if pattern is scene_area or pattern.x >= scene_area.x:
        raise ValueError('The pattern area must open on the left of the 3D view.')
    return pattern, scene_area


def item_id(item):
    if item is None:
        return ''
    return getattr(item, 'idname', '') or ''


def is_tool_group(item):
    return isinstance(item, tuple) and not hasattr(item, 'idname')


def tool_matches(item, pattern):
    ours = item_id(item).startswith('devil_designer.')
    return ours if pattern else not ours


def filter_tool_item(item, pattern):
    if item is None:
        return None
    if is_tool_group(item):
        kept = []
        for part in item:
            if part is None:
                kept.append(None)
            elif tool_matches(part, pattern):
                kept.append(part)
        kept = compact_tools(kept)
        if not kept:
            return None
        if len(kept) == 1:
            return kept[0]
        return tuple(kept)
    return item if tool_matches(item, pattern) else None


def compact_tools(items):
    compacted = []
    for item in items:
        if item is None and (not compacted or compacted[-1] is None):
            continue
        compacted.append(item)
    while compacted and compacted[-1] is None:
        compacted.pop()
    return compacted


def filtered_tools_from_context(cls, context, mode=None):
    items = list(_tools_from_context(cls, context, mode))
    area = getattr(context, 'area', None)
    pattern = is_pattern_area(area)
    filtered = []
    for item in items:
        kept = filter_tool_item(item, pattern)
        if kept is None and item is not None:
            continue
        filtered.append(kept)
    return compact_tools(filtered)


def install_tool_filter():
    global _tools_from_context
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active
    if _tools_from_context is None:
        _tools_from_context = VIEW3D_PT_tools_active.tools_from_context.__func__
        VIEW3D_PT_tools_active.tools_from_context = classmethod(filtered_tools_from_context)


def restore_tool_filter():
    global _tools_from_context
    if _tools_from_context is None:
        return
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active
    VIEW3D_PT_tools_active.tools_from_context = classmethod(_tools_from_context)
    _tools_from_context = None


def draw_pattern_header(header, context):
    from . import editor
    layout = header.layout
    layout.template_header()
    layout.label(text='Pattern', icon='MOD_CLOTH')
    layout.operator('devil_designer.native_action', text='', icon='LOOP_BACK').action = 'UNDO'
    layout.operator('devil_designer.native_action', text='', icon='LOOP_FORWARDS').action = 'REDO'
    active = editor._active
    snap = bool(active.snap) if active is not None else True
    layout.operator('devil_designer.native_toggle', text='', icon='SNAP_ON' if snap else 'SNAP_OFF',
                    depress=snap).toggle = 'SNAP'
    guide = bool(context.scene.dd_reference_visible)
    layout.operator('devil_designer.native_toggle', text='', icon='HIDE_OFF' if guide else 'HIDE_ON',
                    depress=guide).toggle = 'GUIDE'
    lengths = bool(context.scene.dd_lengths_visible)
    layout.operator('devil_designer.native_toggle', text='', icon='DRIVER_DISTANCE',
                    depress=lengths).toggle = 'LENGTHS'
    layout.separator()
    layout.operator('devil_designer.simulate', text='', icon='PLAY')
    layout.operator('devil_designer.stop', text='', icon='PAUSE')
    layout.operator('devil_designer.keep_drape', text='', icon='CHECKMARK')
    layout.separator()
    message = ''
    if active is not None:
        message = active.error_message or active.message or ''
    if message:
        layout.label(text=message[:72])
    layout.operator('devil_designer.close_native_canvas', text='', icon='X')


def install_header():
    global _header_draw
    header = bpy.types.VIEW3D_HT_header
    if _header_draw is None:
        _header_draw = header.draw

    def draw(self, context):
        if is_pattern_area(context.area):
            draw_pattern_header(self, context)
            return
        _header_draw(self, context)

    header.draw = draw


def restore_header():
    global _header_draw
    if _header_draw is None:
        return
    bpy.types.VIEW3D_HT_header.draw = _header_draw
    _header_draw = None


def register_tools():
    global _tools_registered
    if _tools_registered:
        return
    for tool in TOOL_CLASSES:
        bpy.utils.register_tool(tool, separator=True)
    _tools_registered = True


def unregister_tools():
    global _tools_registered
    if not _tools_registered:
        return
    for tool in reversed(TOOL_CLASSES):
        try:
            bpy.utils.unregister_tool(tool)
        except Exception:
            pass
    _tools_registered = False


def activate_tool(context, tool_id):
    region = window_region(context.area) if context.area is not None else None
    try:
        with context.temp_override(window=context.window, area=context.area, region=region):
            bpy.ops.wm.tool_set_by_id(name=tool_id)
    except Exception:
        pass


def active_pattern_tool(context):
    workspace = getattr(context, 'workspace', None)
    if workspace is None:
        return None
    mode = context.mode if getattr(context, 'mode', None) else 'OBJECT'
    try:
        tool = workspace.tools.from_space_view3d_mode(mode, create=False)
    except Exception:
        return None
    if tool is None:
        return None
    return TOOL_MAP.get(tool.idname)


def sync_tool(editor, context):
    name = active_pattern_tool(context)
    if not name or name == editor.tool:
        return
    editor.choose_tool(name)


def scope_event(editor, event):
    if event.type in {'TIMER', 'TIMER_REPORT'}:
        return None
    region = editor._region
    try:
        inside = pointer_in_region(event.mouse_x, event.mouse_y, region.x, region.y, region.width, region.height)
    except ReferenceError:
        return {'PASS_THROUGH'}
    if inside:
        return None
    if editor.gesture and event.type in {'MOUSEMOVE', 'LEFTMOUSE', 'RIGHTMOUSE', 'ESC', 'INBETWEEN_MOUSEMOVE'}:
        return None
    return {'PASS_THROUGH'}


def publish_status(editor):
    text = editor.error_message or editor.message or ''
    try:
        editor._window.workspace.status_text_set(text or None)
    except Exception:
        pass
    try:
        editor._area.tag_redraw()
    except Exception:
        pass


def context_click(editor, context, event):
    if event.type != 'RIGHTMOUSE' or event.value != 'PRESS':
        return False
    if editor.draft or editor.gesture or editor.pending_edge or editor.pending_place or editor.pending_tack:
        return False
    region = editor._region
    try:
        with context.temp_override(window=editor._window, area=editor._area, region=region,
                                   space_data=editor._area.spaces.active, scene=editor._scene):
            bpy.ops.wm.call_menu(name=DD_MT_native_context.bl_idname)
    except Exception:
        return False
    return True


def prepare_editor(editor, context):
    editor.native = True
    editor.full = True
    area = editor._area
    configure_pattern_space(area)
    register_tools()
    activate_tool(context, 'devil_designer.rectangle')
    editor.choose_tool('RECTANGLE')
    publish_status(editor)


def open_pattern_host(context):
    window = context.window
    pattern, scene_area = split_pattern_layout(context)
    configure_pattern_space(pattern)
    configure_scene_space(scene_area)
    tag_areas(pattern, scene_area)
    register_tools()
    region = window_region(pattern)
    with context.temp_override(window=window, screen=window.screen, area=pattern,
                               region=region, space_data=pattern.spaces.active, scene=context.scene):
        activate_tool(bpy.context, 'devil_designer.rectangle')
        result = bpy.ops.devil_designer.pattern_editor('INVOKE_DEFAULT', native=True)
    pattern.tag_redraw()
    scene_area.tag_redraw()
    pattern_pointer = pattern.as_pointer()

    def later():
        area = area_by_pointer(bpy.context.window, str(pattern_pointer))
        if area is not None and is_pattern_area(area):
            show_pattern_sidebar(area)
        return None

    bpy.app.timers.register(later, first_interval=0.1)
    return result


def schedule_pattern_host(window):
    global _open_attempts, _open_token
    _open_attempts = 0
    _open_token += 1
    token = _open_token

    def later():
        global _open_attempts
        if token != _open_token:
            return None
        _open_attempts += 1
        try:
            if not workspace_screen_ready(window):
                if _open_attempts < 40:
                    return 0.05
                finish(window)
                return None
            result = open_pattern_host(bpy.context)
            if result != {'RUNNING_MODAL'}:
                finish(window)
        except Exception:
            finish(window)
        return None

    bpy.app.timers.register(later, first_interval=0.05)


def start(context):
    from . import editor
    if editor._active is not None:
        editor.close_active()
    ensure_workspace(context)
    window = context.window
    if workspace_screen_ready(window):
        return open_pattern_host(bpy.context)
    schedule_pattern_host(window)
    return {'RUNNING_MODAL'}


def finish(window=None):
    global _open_token
    _open_token += 1
    unregister_tools()
    restore_spaces(window or getattr(bpy.context, 'window', None))
    try:
        workspace = getattr(bpy.context, 'workspace', None)
        if workspace is not None:
            workspace.status_text_set(None)
    except Exception:
        pass
    clear_tags()


def on_editor_closed(editor):
    if getattr(editor, 'native', False):
        finish(getattr(editor, '_window', None))


def launch_menu(self, context):
    self.layout.operator('devil_designer.native_canvas', text='Devil Designer Workspace', icon='MOD_CLOTH')


class DD_OT_native_canvas(Operator):
    bl_idname = 'devil_designer.native_canvas'
    bl_label = 'Devil Designer Workspace'
    bl_description = 'Open the Devil Designer workspace with the pattern canvas on the left'

    @classmethod
    def poll(cls, context):
        return context.window is not None

    def invoke(self, context, event):
        from . import editor
        if native_active() and editor._active is not None and getattr(editor._active, 'native', False):
            editor.close_active()
            return {'FINISHED'}
        try:
            result = start(context)
        except Exception as exc:
            finish(context.window)
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        if result != {'RUNNING_MODAL'}:
            finish(context.window)
            return {'CANCELLED'}
        return {'FINISHED'}


class DD_OT_close_native_canvas(Operator):
    bl_idname = 'devil_designer.close_native_canvas'
    bl_label = 'Close Pattern Area'
    bl_description = 'Close the native pattern canvas'

    @classmethod
    def poll(cls, context):
        return pattern_context(context)

    def execute(self, context):
        from .editor import close_active
        close_active()
        finish(context.window)
        return {'FINISHED'}


class DD_OT_pattern_tool_click(Operator):
    bl_idname = 'devil_designer.pattern_tool_click'
    bl_label = 'Pattern Tool Click'
    bl_description = 'Keep the active pattern tool in sync with the native toolbar'
    tool: bpy.props.StringProperty(default='SELECT')

    @classmethod
    def poll(cls, context):
        from . import editor
        return (editor._active is not None and getattr(editor._active, 'native', False)
                and pattern_context(context))

    def invoke(self, context, event):
        from . import editor
        active = editor._active
        if active is not None and self.tool:
            active.choose_tool(self.tool)
            publish_status(active)
        return {'PASS_THROUGH'}


class DD_OT_set_pattern_tool(Operator):
    bl_idname = 'devil_designer.set_pattern_tool'
    bl_label = 'Pattern Tool'
    bl_description = 'Choose a pattern editing tool'
    tool: bpy.props.StringProperty(default='SELECT')

    @classmethod
    def poll(cls, context):
        from . import editor
        return (editor._active is not None and getattr(editor._active, 'native', False)
                and pattern_context(context))

    def execute(self, context):
        from . import editor
        active = editor._active
        if active is None:
            return {'CANCELLED'}
        mapping = {name: tool_id for tool_id, name in PATTERN_TOOLS}
        tool_id = mapping.get(self.tool)
        if tool_id:
            activate_tool(context, tool_id)
        if not active.choose_tool(self.tool):
            return {'CANCELLED'}
        publish_status(active)
        return {'FINISHED'}


class DD_OT_native_action(Operator):
    bl_idname = 'devil_designer.native_action'
    bl_label = 'Pattern Action'
    bl_description = 'Run a pattern editing action'
    action: bpy.props.StringProperty(default='UNDO')

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import editor
        active = editor._active
        if active is None:
            return {'CANCELLED'}
        action = self.action
        if action in {'UNDO', 'REDO', 'DELETE', 'DUPLICATE'}:
            active.perform_action(action)
        elif action == 'REVERSE_SEAM' and active.seam_selected:
            active.run_edit(lambda: active.session.reverse_seam(active.seam_selected), 'Seam direction reversed.')
        elif action == 'REMOVE_SEAM' and active.seam_selected:
            active.perform_action('DELETE')
        publish_status(active)
        active._area.tag_redraw()
        return {'FINISHED'}


class DD_OT_native_toggle(Operator):
    bl_idname = 'devil_designer.native_toggle'
    bl_label = 'Pattern Toggle'
    bl_description = 'Toggle a pattern display option'
    toggle: bpy.props.StringProperty(default='SNAP')

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import editor
        active = editor._active
        if active is None:
            return {'CANCELLED'}
        if self.toggle == 'SNAP':
            active.snap = not active.snap
            active.message = 'Snap: On' if active.snap else 'Snap: Off'
        elif self.toggle == 'GUIDE':
            context.scene.dd_reference_visible = not context.scene.dd_reference_visible
        elif self.toggle == 'LENGTHS':
            context.scene.dd_lengths_visible = not context.scene.dd_lengths_visible
        publish_status(active)
        return {'FINISHED'}


class DD_OT_set_garment_fabric(Operator):
    bl_idname = 'devil_designer.set_garment_fabric'
    bl_label = 'Garment Fabric'
    bl_description = 'Set the default fabric for the garment'
    fabric: bpy.props.StringProperty(default='COTTON')

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import editor
        active = editor._active
        name = self.fabric
        if active is None:
            return {'CANCELLED'}
        active.run_edit(lambda: active.session.set_document_preset(name), 'Default fabric set to ' + name.title() + '.')
        active._scene.dd_fabric = name
        active.sync_fabric_settings(name)
        publish_status(active)
        return {'FINISHED'}


class DD_OT_set_garment_density(Operator):
    bl_idname = 'devil_designer.set_garment_density'
    bl_label = 'Mesh Density'
    bl_description = 'Set the garment mesh density'
    density: bpy.props.FloatProperty(default=.02)

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        context.scene.dd_spacing = self.density
        return {'FINISHED'}


class DD_OT_native_library_save(Operator):
    bl_idname = 'devil_designer.native_library_save'
    bl_label = 'Save to Library'
    bl_description = 'Save the current design to the garment library'

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import library
        try:
            library.save(context, context.scene.dd_library_name)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, 'Garment saved to the library.')
        return {'FINISHED'}


class DD_OT_native_library_load(Operator):
    bl_idname = 'devil_designer.native_library_load'
    bl_label = 'Load from Library'
    bl_description = 'Load the selected library garment onto the current body'

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import library
        try:
            library.load(context, context.scene.dd_library_selected)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, 'Garment loaded from the library.')
        return {'FINISHED'}


class DD_OT_native_library_cycle(Operator):
    bl_idname = 'devil_designer.native_library_cycle'
    bl_label = 'Cycle Library'
    step: bpy.props.IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        from . import editor
        return editor._active is not None and getattr(editor._active, 'native', False)

    def execute(self, context):
        from . import library
        files = library.entries(context.scene)
        if not files:
            return {'CANCELLED'}
        context.scene.dd_library_selected = (context.scene.dd_library_selected + self.step) % len(files)
        return {'FINISHED'}


class DD_MT_native_context(Menu):
    bl_idname = 'DD_MT_native_context'
    bl_label = 'Pattern'

    def draw(self, context):
        layout = self.layout
        layout.operator('devil_designer.native_action', text='Undo', icon='LOOP_BACK').action = 'UNDO'
        layout.operator('devil_designer.native_action', text='Redo', icon='LOOP_FORWARDS').action = 'REDO'
        layout.separator()
        layout.operator('devil_designer.native_action', text='Duplicate', icon='DUPLICATE').action = 'DUPLICATE'
        layout.operator('devil_designer.native_action', text='Delete', icon='TRASH').action = 'DELETE'
        layout.separator()
        layout.operator('devil_designer.native_action', text='Reverse Seam', icon='ARROW_LEFTRIGHT').action = 'REVERSE_SEAM'
        layout.operator('devil_designer.native_action', text='Remove Seam', icon='X').action = 'REMOVE_SEAM'


class DD_PT_native_garment(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Devil Designer'
    bl_label = 'Garment'
    bl_idname = 'DD_PT_native_garment'

    @classmethod
    def poll(cls, context):
        return pattern_context(context)

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.prop(scene, 'dd_avatar', text='Body')
        row = layout.row(align=True)
        for name in FABRICS:
            op = row.operator('devil_designer.set_garment_fabric', text=name.title())
            op.fabric = name
        layout.prop(scene, 'dd_fabric_structural', text='Stretch')
        layout.prop(scene, 'dd_fabric_bending', text='Bending')
        layout.prop(scene, 'dd_fabric_density', text='Mass')
        row = layout.row(align=True)
        for label, value in DENSITY.items():
            op = row.operator('devil_designer.set_garment_density', text=label)
            op.density = value
        layout.prop(scene, 'dd_reference_visible', text='Body silhouette')
        layout.prop(scene, 'dd_reference_view', text='View')
        layout.prop(scene, 'dd_reference_opacity', text='Opacity')
        layout.prop(scene, 'dd_lengths_visible', text='Lengths')


class DD_PT_native_library(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Devil Designer'
    bl_label = 'Library'
    bl_idname = 'DD_PT_native_library'
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return pattern_context(context)

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.prop(scene, 'dd_library_name', text='Name')
        layout.prop(scene, 'dd_library_dir', text='Folder')
        layout.prop(scene, 'dd_library_refit', text='Refit on load')
        layout.operator('devil_designer.native_library_save', icon='FILE_TICK')
        from . import library
        try:
            files = library.entries(scene)
        except Exception as exc:
            layout.label(text=str(exc), icon='ERROR')
            return
        if not files:
            layout.label(text='No saved garments yet.')
            return
        index = min(max(scene.dd_library_selected, 0), len(files) - 1)
        layout.label(text=files[index].stem.replace('.garment', ''))
        row = layout.row(align=True)
        row.operator('devil_designer.native_library_cycle', text='Previous').step = -1
        row.operator('devil_designer.native_library_cycle', text='Next').step = 1
        layout.operator('devil_designer.native_library_load', icon='IMPORT')


class DD_PT_native_simulate(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Devil Designer'
    bl_label = 'Simulate'
    bl_idname = 'DD_PT_native_simulate'

    @classmethod
    def poll(cls, context):
        return pattern_context(context)

    def draw(self, context):
        layout = self.layout
        layout.operator('devil_designer.build_panels', icon='MOD_CLOTH')
        layout.operator('devil_designer.simulate', icon='PLAY')
        layout.operator('devil_designer.stop', icon='PAUSE')
        layout.operator('devil_designer.keep_drape', icon='CHECKMARK')
        layout.operator('devil_designer.reset', icon='LOOP_BACK')
        layout.prop(context.scene, 'dd_quality', text='Keep quality')
        layout.prop(context.scene, 'dd_self_collision', text='Self collision')
        layout.prop(context.scene, 'dd_weld_distance', text='Weld')
        layout.prop(context.scene, 'dd_thickness', text='Thickness')
        layout.prop(context.scene, 'dd_keep_quads', text='Keep as quads')


class DD_TL_select(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.select'
    bl_label = 'Pattern Select'
    bl_description = 'Select and edit pattern pieces'
    bl_icon = 'ops.generic.select_box'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'SELECT')]}),
    )


class DD_TL_rectangle(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.rectangle'
    bl_label = 'Pattern Rectangle'
    bl_description = 'Draw a rectangular pattern piece'
    bl_icon = 'ops.mesh.primitive_cube_add_gizmo'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'RECTANGLE')]}),
    )


class DD_TL_polygon(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.polygon'
    bl_label = 'Pattern Polygon'
    bl_description = 'Draw a polygon pattern piece'
    bl_icon = 'ops.gpencil.draw'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'POLYGON')]}),
    )


class DD_TL_ellipse(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.ellipse'
    bl_label = 'Pattern Ellipse'
    bl_description = 'Draw an ellipse pattern piece'
    bl_icon = 'ops.gpencil.primitive_circle'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'ELLIPSE')]}),
    )


class DD_TL_internal(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.internal'
    bl_label = 'Pattern Internal'
    bl_description = 'Draw internal lines and darts'
    bl_icon = 'ops.mesh.knife_tool'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'INTERNAL')]}),
    )


class DD_TL_sew(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.sew'
    bl_label = 'Pattern Sew'
    bl_description = 'Sew pattern edges together'
    bl_icon = 'ops.generic.select_lasso'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'SEW')]}),
    )


class DD_TL_pin(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.pin'
    bl_label = 'Pattern Pin'
    bl_description = 'Pin fabric or tack it to the body'
    bl_icon = 'ops.generic.select_circle'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'PIN')]}),
    )


class DD_TL_grab(WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = 'devil_designer.grab'
    bl_label = 'Pattern Grab'
    bl_description = 'Grab and shape the draped cloth'
    bl_icon = 'ops.transform.translate'
    bl_widget = None
    bl_keymap = (
        ('devil_designer.pattern_tool_click', {'type': 'LEFTMOUSE', 'value': 'PRESS'},
         {'properties': [('tool', 'SHAPE')]}),
    )


TOOL_CLASSES = (
    DD_TL_select, DD_TL_rectangle, DD_TL_polygon, DD_TL_ellipse,
    DD_TL_internal, DD_TL_sew, DD_TL_pin, DD_TL_grab,
)
CLASSES = (
    DD_OT_native_canvas, DD_OT_close_native_canvas, DD_OT_pattern_tool_click, DD_OT_set_pattern_tool,
    DD_OT_native_action, DD_OT_native_toggle, DD_OT_set_garment_fabric, DD_OT_set_garment_density,
    DD_OT_native_library_save, DD_OT_native_library_load, DD_OT_native_library_cycle,
    DD_MT_native_context, DD_PT_native_garment, DD_PT_native_library, DD_PT_native_simulate,
)


def register():
    wm = bpy.types.WindowManager
    wm.dd_native_canvas = bpy.props.BoolProperty(default=False, options={'HIDDEN'})
    wm.dd_pattern_area = bpy.props.StringProperty(default='', options={'HIDDEN'})
    wm.dd_scene_area = bpy.props.StringProperty(default='', options={'HIDDEN'})
    wm.dd_previous_workspace = bpy.props.StringProperty(default='', options={'HIDDEN'})
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    install_header()
    install_tool_filter()
    bpy.types.VIEW3D_MT_view.append(launch_menu)
    config = bpy.context.window_manager.keyconfigs.addon
    if config:
        keymap = config.keymaps.new(name='Devil Designer Pattern', space_type='VIEW_3D', region_type='WINDOW')
        for key, tool in (('V', 'SELECT'), ('R', 'RECTANGLE'), ('P', 'POLYGON'), ('E', 'ELLIPSE'),
                          ('I', 'INTERNAL'), ('J', 'SEW'), ('K', 'PIN')):
            item = keymap.keymap_items.new('devil_designer.set_pattern_tool', key, 'PRESS')
            item.properties.tool = tool
            KEYMAPS.append((keymap, item))
        item = keymap.keymap_items.new('devil_designer.native_canvas', 'D', 'PRESS', ctrl=True, alt=True, shift=True)
        KEYMAPS.append((keymap, item))


def unregister():
    finish()
    restore_header()
    restore_tool_filter()
    try:
        bpy.types.VIEW3D_MT_view.remove(launch_menu)
    except Exception:
        pass
    for keymap, item in KEYMAPS:
        try:
            keymap.keymap_items.remove(item)
        except Exception:
            pass
    KEYMAPS.clear()
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    for name in ('dd_native_canvas', 'dd_pattern_area', 'dd_scene_area', 'dd_previous_workspace'):
        if hasattr(bpy.types.WindowManager, name):
            delattr(bpy.types.WindowManager, name)
