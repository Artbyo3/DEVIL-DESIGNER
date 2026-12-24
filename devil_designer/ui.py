import bpy
from bpy.app.handlers import persistent
from .editor import DD_OT_pattern_editor, close_active
from .operators import CLASSES
from .viewport_sewing import DD_OT_viewport_seam_action
from .avatar_field import avatar_poll


def launch_menu(self,context):
    self.layout.separator()
    self.layout.operator(DD_OT_pattern_editor.bl_idname,text='Devil Designer',icon='MOD_CLOTH')

KEYMAPS = []


@persistent
def on_load(_):
    close_active()


@persistent
def on_load_post(_):
    from . import timeline
    timeline.restore_locked_timelines(bpy.data.scenes)


@persistent
def on_save_pre(_):
    from . import timeline
    timeline.prepare_timelines_for_save(bpy.data.scenes)


@persistent
def on_save_post(_):
    from . import timeline
    from .xpbd import SIM_FPS
    timeline.relock_timelines_after_save(SIM_FPS)


classes = (DD_OT_pattern_editor,DD_OT_viewport_seam_action)+CLASSES
PROPERTIES = ('dd_document','dd_history','dd_collection','dd_avatar','dd_spacing','dd_clearance',
              'dd_quality','dd_self_collision','dd_pin_top','dd_weld_distance','dd_thickness','dd_skin_offset','dd_friction','dd_keep_quads',
              'dd_ui_rect','dd_reference_visible','dd_points_visible','dd_reference_view',
              'dd_reference_opacity','dd_reference_x','dd_reference_y','dd_reference_placed',
              'dd_point_x','dd_point_y','dd_segment_length',
              'dd_sew_a0','dd_sew_a1','dd_sew_b0','dd_sew_b1','dd_free_sewing','dd_sew_reverse','dd_internal_mode',
              'dd_lengths_visible','dd_measure_visible','dd_library_name','dd_library_dir','dd_library_selected','dd_library_refit','dd_fabric',
              'dd_fabric_structural','dd_fabric_bending','dd_fabric_density',
              'dd_fabric_weft','dd_fabric_bias','dd_fabric_shrink_warp','dd_fabric_shrink_weft')


def register():
    from . import tracing
    tracing.register()
    Scene = bpy.types.Scene
    Scene.dd_history = bpy.props.StringProperty(default='', options={'HIDDEN'})
    Scene.dd_ui_rect = bpy.props.FloatVectorProperty(name='Editor window bounds',size=4,default=(-1,-1,0,0))
    Scene.dd_reference_visible = bpy.props.BoolProperty(name='Body silhouette',default=True)
    Scene.dd_points_visible = bpy.props.BoolProperty(name='Arrangement points',default=True)
    Scene.dd_reference_view = bpy.props.EnumProperty(name='Body reference view',items=[
        ('FRONT','Front','Front orthographic projection'),('BACK','Back','Back orthographic projection'),
        ('LEFT','Left','Left orthographic projection'),('RIGHT','Right','Right orthographic projection')],default='FRONT')
    Scene.dd_reference_opacity = bpy.props.FloatProperty(name='Silhouette opacity',default=.20,min=0,max=.65)
    Scene.dd_reference_x = bpy.props.FloatProperty(name='Reference X (m)',default=0,min=-100,max=100)
    Scene.dd_reference_y = bpy.props.FloatProperty(name='Reference Y (m)',default=0,min=-100,max=100)
    Scene.dd_reference_placed = bpy.props.BoolProperty(default=False)
    for key,default,low,high in [('dd_point_x',0,-100,100),('dd_point_y',0,-100,100),('dd_segment_length',.1,.0001,100),
        ('dd_sew_a0',0,0,1),('dd_sew_a1',1,0,1),('dd_sew_b0',0,0,1),('dd_sew_b1',1,0,1)]:\
        setattr(Scene,key,bpy.props.FloatProperty(default=default,min=low,max=high,precision=4))
    Scene.dd_free_sewing=bpy.props.BoolProperty(default=False)
    Scene.dd_sew_reverse=bpy.props.BoolProperty(default=True)
    Scene.dd_internal_mode=bpy.props.BoolProperty(default=False)
    Scene.dd_lengths_visible=bpy.props.BoolProperty(default=True)
    Scene.dd_measure_visible=bpy.props.BoolProperty(default=False)
    Scene.dd_library_name=bpy.props.StringProperty(default='Garment',maxlen=80)
    Scene.dd_library_dir=bpy.props.StringProperty(default='',subtype='DIR_PATH')
    Scene.dd_library_selected=bpy.props.IntProperty(default=0,min=0)
    Scene.dd_library_refit=bpy.props.BoolProperty(default=True)
    Scene.dd_fabric = bpy.props.StringProperty(name='Garment fabric',default='COTTON')
    Scene.dd_fabric_structural = bpy.props.FloatProperty(name='Stretch stiffness',default=25.0,min=0.1,max=500.0,precision=2)
    Scene.dd_fabric_bending = bpy.props.FloatProperty(name='Bending stiffness',default=0.5,min=0.001,max=120.0,precision=3)
    Scene.dd_fabric_density = bpy.props.FloatProperty(name='Mass density',default=0.3,min=0.01,max=10.0,precision=3)
    Scene.dd_fabric_weft = bpy.props.FloatProperty(name='Weft stretch',default=1.0,min=0.05,max=4.0,precision=2)
    Scene.dd_fabric_bias = bpy.props.FloatProperty(name='Bias stiffness',default=1.0,min=0.05,max=4.0,precision=2)
    Scene.dd_fabric_shrink_warp = bpy.props.FloatProperty(name='Shrink lengthwise',default=0.0,min=-0.3,max=0.3,precision=3)
    Scene.dd_fabric_shrink_weft = bpy.props.FloatProperty(name='Shrink widthwise',default=0.0,min=-0.3,max=0.3,precision=3)
    Scene.dd_document = bpy.props.StringProperty(name='Pattern document',default='')
    Scene.dd_collection = bpy.props.PointerProperty(type=bpy.types.Collection)
    from . import live_panels,arrangement_controls
    Scene.dd_avatar = bpy.props.PointerProperty(type=bpy.types.Object,name='Avatar body',poll=avatar_poll,update=live_panels.avatar_changed)
    Scene.dd_spacing = bpy.props.FloatProperty(name='Mesh spacing (m)',default=.02,min=.003,max=.2,precision=3)
    Scene.dd_clearance = bpy.props.FloatProperty(name='Body clearance (m)',default=.03,min=.005,max=.3,precision=3)
    Scene.dd_quality = bpy.props.IntProperty(name='Keep quality steps',default=24,min=12,max=48)
    Scene.dd_self_collision = bpy.props.BoolProperty(name='Self collision',default=True)
    Scene.dd_pin_top = bpy.props.BoolProperty(name='Pin highest panel points',default=False)
    Scene.dd_weld_distance = bpy.props.FloatProperty(name='Seam weld distance (m)',default=.01,min=.0001,max=.05,precision=4)
    Scene.dd_thickness = bpy.props.FloatProperty(name='Final thickness (m)',default=.001,min=0,max=.01,precision=4)
    Scene.dd_skin_offset = bpy.props.FloatProperty(name='Skin offset (m)',default=.003,min=.0005,max=.02,precision=4)
    Scene.dd_friction = bpy.props.FloatProperty(name='Body friction',default=.3,min=0,max=1,precision=2)
    Scene.dd_keep_quads = bpy.props.BoolProperty(name='Keep as quads',default=False)
    for cls in classes:
        bpy.utils.register_class(cls)
    live_panels.register()
    arrangement_controls.register()
    bpy.app.handlers.load_pre.append(on_load)
    bpy.app.handlers.load_post.append(on_load_post)
    bpy.app.handlers.save_pre.append(on_save_pre)
    bpy.app.handlers.save_post.append(on_save_post)
    if hasattr(bpy.app.handlers,'save_post_fail'):
        bpy.app.handlers.save_post_fail.append(on_save_post)
    bpy.types.VIEW3D_MT_view.append(launch_menu)
    config=bpy.context.window_manager.keyconfigs.addon
    if config:
        keymap=config.keymaps.new(name='3D View',space_type='VIEW_3D')
        item=keymap.keymap_items.new(DD_OT_pattern_editor.bl_idname,'D','PRESS',ctrl=True,alt=True)
        KEYMAPS.append((keymap,item))


def unregister():
    from . import live_panels,arrangement_controls
    arrangement_controls.unregister()
    live_panels.unregister()
    close_active()
    from . import tracing
    tracing.unregister()
    if on_load in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(on_load)
    if on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(on_load_post)
    if on_save_pre in bpy.app.handlers.save_pre:
        bpy.app.handlers.save_pre.remove(on_save_pre)
    if on_save_post in bpy.app.handlers.save_post:
        bpy.app.handlers.save_post.remove(on_save_post)
    if hasattr(bpy.app.handlers,'save_post_fail') and on_save_post in bpy.app.handlers.save_post_fail:
        bpy.app.handlers.save_post_fail.remove(on_save_post)
    bpy.types.VIEW3D_MT_view.remove(launch_menu)
    for keymap,item in KEYMAPS:
        keymap.keymap_items.remove(item)
    KEYMAPS.clear()
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    for name in PROPERTIES:
        delattr(bpy.types.Scene,name)
