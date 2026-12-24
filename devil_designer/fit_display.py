import json
import bpy
import numpy as np
from . import garment, layering
from .fit_map import (OverlayCache, attribute_vectors, mesh_faces, mesh_local_positions,
                      ratio_color, ratio_colors, surface_edges, vertex_ratios, world_points)


def signature_inputs(scene, panels):
    avatar = scene.dd_avatar
    selection = layering.wear_over_selection(scene)
    return (scene.dd_document, scene.dd_spacing, scene.dd_skin_offset, scene.dd_friction,
            scene.dd_self_collision, scene.dd_pin_top, garment.metres_per_unit(scene),
            tuple((panel.get('dd_pattern_id'), tuple(value for row in panel.matrix_world for value in row))
                  for panel in panels),
            None if avatar is None else (avatar.name, tuple(value for row in avatar.matrix_world for value in row)),
            tuple(selection) if selection else ())


def rest_geometry(source, scene, panels):
    rest = np.concatenate([attribute_vectors(panel.data.attributes['dd_rest']) for panel in panels], axis=0) if panels else np.zeros((0, 3))
    flat_faces = []
    offset = 0
    for panel in panels:
        flat_faces.extend(tuple(offset + index for index in face.vertices) for face in panel.data.polygons)
        offset += len(panel.data.vertices)
    if source.get('dd_run_rest'):
        saved = json.loads(source['dd_run_rest'])
        rest = np.array([point for identity in json.loads(source['dd_piece_ids']) for point in saved[identity]], dtype=float)
        flat_faces = mesh_faces(source.data)
    faces = mesh_faces(source.data)
    return rest, flat_faces, faces, surface_edges(faces)


def evaluated_positions(source, depsgraph, rest_count, flat_faces, faces):
    evaluated = source.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        current_faces = mesh_faces(mesh)
        if len(mesh.vertices) != rest_count or faces != flat_faces or current_faces != faces:
            raise ValueError('Fit map unavailable: simulation topology no longer matches flat panels.')
        local = mesh_local_positions(mesh)
        triangles = None
        if hasattr(mesh, 'calc_loop_triangles'):
            mesh.calc_loop_triangles()
            triangles = [tuple(triangle.vertices) for triangle in mesh.loop_triangles]
        copied = mesh.copy()
    finally:
        evaluated.to_mesh_clear()
    return local, triangles, copied


def snapshot(source, depsgraph, scene):
    panels = garment.generated(scene, 'panel')
    if source.get('dd_signature') != garment.signature(scene, panels):
        raise ValueError('Fit map unavailable: reset and simulate the current patterns first.')
    rest, flat_faces, faces, edges = rest_geometry(source, scene, panels)
    local, _, result = evaluated_positions(source, depsgraph, len(rest), flat_faces, faces)
    unit = garment.metres_per_unit(scene)
    current = world_points(local, source.matrix_world, unit)
    ratios = vertex_ratios(rest, current, edges)
    existing = result.color_attributes.get('DD Fit Map')
    if existing is not None:
        result.color_attributes.remove(existing)
    colors = result.color_attributes.new(name='DD Fit Map', type='FLOAT_COLOR', domain='POINT')
    for item, color in zip(colors.data, ratio_colors(ratios)):
        item.color = color
    return result, ratios


class FitOverlay:
    def __init__(self, editor):
        self.editor = editor
        self.enabled = False
        self.handle = None
        self.message = ''
        self.cache = OverlayCache()

    def toggle(self):
        if self.enabled:
            self.close()
        else:
            self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw, (), 'WINDOW', 'POST_VIEW')
            self.enabled = True
            self.message = 'Simulate to see the fit map.'

    def close(self):
        if self.handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self.handle, 'WINDOW')
            self.handle = None
        self.enabled = False
        self.message = ''
        self.cache.clear()

    def source_signature(self, scene, panels, source):
        key = (source.as_pointer(), signature_inputs(scene, panels))
        def build():
            return garment.signature(scene, panels)
        return self.cache.remember_static(('signature',) + key, build)

    def source_rest(self, scene, panels, source):
        key = (source.as_pointer(), source.get('dd_signature'), source.get('dd_run_rest'), source.get('dd_piece_ids'),
               tuple((panel.as_pointer(), len(panel.data.vertices), len(panel.data.polygons)) for panel in panels),
               len(source.data.vertices), len(source.data.polygons))
        return self.cache.remember_static(('rest',) + key, lambda: rest_geometry(source, scene, panels))

    def draw(self):
        context = bpy.context
        editor = self.editor
        if not self.enabled or editor._closed or editor.full or context.area != editor._area or context.region != editor._region or context.scene != editor._scene:
            return
        from gpu_extras.batch import batch_for_shader
        import gpu
        sources = [source for source in garment.generated(context.scene, 'simulation')
                   if source.visible_get(view_layer=context.view_layer)]
        self.message = '' if sources else 'Simulate to see the fit map.'
        panels = garment.generated(context.scene, 'panel')
        depsgraph = context.evaluated_depsgraph_get()
        towards_eye = context.region_data.view_matrix.inverted().to_3x3().col[2].normalized()
        bias = towards_eye * max(1e-6, context.region_data.view_distance * 1e-4)
        view_key = (tuple(context.region_data.view_matrix[row][column] for row in range(4) for column in range(4)),
                    context.region_data.view_distance)
        for source in sources:
            try:
                signature = self.source_signature(context.scene, panels, source)
                if source.get('dd_signature') != signature:
                    raise ValueError('Fit map unavailable: reset and simulate the current patterns first.')
                rest, flat_faces, faces, edges = self.source_rest(context.scene, panels, source)
                evaluated = source.evaluated_get(depsgraph)
                mesh = evaluated.to_mesh()
                try:
                    current_faces = mesh_faces(mesh)
                    if len(mesh.vertices) != len(rest) or faces != flat_faces or current_faces != faces:
                        raise ValueError('Fit map unavailable: simulation topology no longer matches flat panels.')
                    local = mesh_local_positions(mesh)
                    mesh.calc_loop_triangles()
                    triangles = [tuple(triangle.vertices) for triangle in mesh.loop_triangles]
                finally:
                    evaluated.to_mesh_clear()
                frame_key = (source.as_pointer(), context.scene.frame_current, local.tobytes(), view_key,
                             tuple(source.matrix_world[row][column] for row in range(4) for column in range(4)))
                def build_batch(source=source, local=local, rest=rest, edges=edges, triangles=triangles, bias=bias):
                    unit = garment.metres_per_unit(context.scene)
                    current = world_points(local, source.matrix_world, unit)
                    ratios = vertex_ratios(rest, current, edges)
                    positions = world_points(local, source.matrix_world) + np.array((bias.x, bias.y, bias.z))
                    colors = ratio_colors(ratios)
                    shader = gpu.shader.from_builtin('SMOOTH_COLOR')
                    batch = batch_for_shader(shader, 'TRIS', {'pos': positions.tolist(), 'color': colors}, indices=triangles)
                    return shader, batch
                shader, batch = self.cache.remember_frame(frame_key, build_batch)
                depth_test = gpu.state.depth_test_get()
                depth_mask = gpu.state.depth_mask_get()
                blend = gpu.state.blend_get()
                try:
                    gpu.state.depth_test_set('LESS_EQUAL')
                    gpu.state.depth_mask_set(False)
                    gpu.state.blend_set('NONE')
                    shader.bind()
                    batch.draw(shader)
                finally:
                    gpu.state.depth_test_set(depth_test)
                    gpu.state.depth_mask_set(depth_mask)
                    gpu.state.blend_set(blend)
            except (ValueError, KeyError, ReferenceError, RuntimeError) as error:
                self.message = str(error)

    def legend(self, renderer):
        if not self.enabled or self.editor.full:
            return
        from .canvas import Rect
        from .ui_system import SURFACE_FLOATING, TEXT_PRIMARY
        scale = self.editor.canvas_layout.scale
        right = self.editor.canvas_layout.panel.x - 12 * scale
        if right < 225 * scale:
            return
        left = max(12 * scale, right - 330 * scale)
        width = right - left
        bottom = self.editor.canvas_layout.available.y + 18 * scale
        renderer.round_rect(Rect(left, bottom, width, 62 * scale), SURFACE_FLOATING, radius=7)
        if self.message:
            renderer.text(left + 8 * scale, bottom + 27 * scale, self.message, 10, TEXT_PRIMARY, max_width=width - 16 * scale)
            return
        for index in range(60):
            renderer.rect(Rect(left + 8 * scale + (width - 16 * scale) * index / 60,
                               bottom + 29 * scale, (width - 16 * scale) / 60 + .5, 9 * scale),
                          ratio_color(.85 + .30 * index / 59))
        renderer.text(left + 8 * scale, bottom + 46 * scale, 'Fit map: edge deformation', 10, TEXT_PRIMARY)
        renderer.text(left + 8 * scale, bottom + 10 * scale, '-15% loose', 9, (.8, .85, 1, 1))
        renderer.text(left + width / 2, bottom + 10 * scale, '±3% neutral', 9, (1, 1, 1, 1), True)
        renderer.text(right - 84 * scale, bottom + 10 * scale, '+15% stretch', 9, (1, .8, .8, 1))
