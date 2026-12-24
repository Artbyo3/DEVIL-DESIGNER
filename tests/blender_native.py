from pathlib import Path
import sys
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
import devil_designer
from devil_designer.core import Document, Session
from devil_designer import native


def check(condition, message):
    if not condition:
        raise AssertionError(message)
    print('PASS:', message)


devil_designer.register()
check(hasattr(bpy.types, 'DEVIL_DESIGNER_OT_native_canvas'), 'native canvas operator class exists')
check(hasattr(bpy.types, 'DD_PT_native_garment'), 'native garment panel exists')
check(hasattr(bpy.types, 'DD_PT_native_library'), 'native library panel exists')
check(hasattr(bpy.types, 'DD_PT_native_simulate'), 'native simulate panel exists')
check(hasattr(bpy.types, 'DD_MT_native_context'), 'native context menu exists')
check(bpy.ops.devil_designer.set_pattern_tool.get_rna_type().identifier == 'DEVIL_DESIGNER_OT_set_pattern_tool',
      'pattern tool operator registered')
check(devil_designer.bl_info['version'] == (0, 15, 0), 'bl_info version matches the 0.15.0 manifest')
area = next(item for item in bpy.context.screen.areas if item.type == 'VIEW_3D')
check(not native.is_pattern_area(area), 'ordinary 3D view is not tagged as the pattern canvas')
check(not native.DD_PT_native_garment.poll(bpy.context), 'native N-panel stays hidden outside the pattern area')
check(bpy.context.workspace.name != native.WORKSPACE_NAME, 'startup workspace is not the Devil Designer workspace')
session = Session()
session.add([(0, 0), (.3, 0), (.3, .4), (0, .4)])
bpy.context.scene.dd_document = session.document.dumps()
check(len(Document.loads(bpy.context.scene.dd_document).patterns) == 1, 'document remains the pattern source of truth')
native.register_tools()
check(native._tools_registered, 'pattern workspace tools register')
native.unregister_tools()
check(not native._tools_registered, 'pattern workspace tools unregister')
devil_designer.unregister()
check(not hasattr(bpy.types.WindowManager, 'dd_native_canvas'), 'native window tags clean up on unregister')
print('ALL BLENDER NATIVE CHECKS PASSED', bpy.app.version_string)
