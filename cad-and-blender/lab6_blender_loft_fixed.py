# -*- coding: utf-8 -*-
"""
Lab 6 (Loft objects) adapted for Blender.
Creates the surname "КИНО" as separate curve objects with a circular
cross-section (bevel object), which is the closest Blender analogue to a lofted
shape running along a spline path.

Blender 5.x compatible version.
"""

import bpy
import os
import math
from mathutils import Vector

SURNAME = "КИНО"
LETTER_SPACING = 0.45
LETTER_SIZE = 2.6
PROFILE_RADIUS = 0.09
PROFILE_RESOLUTION = 20
BEVEL_RESOLUTION = 8
GROUND_SIZE = 30.0


def find_cyrillic_font() -> str | None:
    candidates = [
        r"C:\\Windows\\Fonts\\arial.ttf",
        r"C:\\Windows\\Fonts\\arialbd.ttf",
        r"C:\\Windows\\Fonts\\times.ttf",
        r"C:\\Windows\\Fonts\\timesbd.ttf",
        r"C:\\Windows\\Fonts\\calibri.ttf",
        r"C:\\Windows\\Fonts\\cambria.ttc",
        r"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        r"/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def clear_scene() -> None:
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for _ in range(3):
        try:
            bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
        except Exception:
            pass


def get_node_by_type(nodes, bl_idname: str):
    for node in nodes:
        if node.bl_idname == bl_idname:
            return node
    return None


def setup_scene() -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.01

    # Blender 5.x still exposes EEVEE as BLENDER_EEVEE in most builds.
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except Exception:
        pass

    if hasattr(scene, 'eevee'):
        if hasattr(scene.eevee, 'taa_render_samples'):
            scene.eevee.taa_render_samples = 64
        if hasattr(scene.eevee, 'taa_samples'):
            scene.eevee.taa_samples = 32

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.film_transparent = False

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new('World')
        bpy.context.scene.world = world

    world.use_nodes = True
    bg = get_node_by_type(world.node_tree.nodes, 'ShaderNodeBackground')
    if bg:
        bg.inputs[0].default_value = (0.035, 0.035, 0.045, 1.0)
        bg.inputs[1].default_value = 0.65


def make_material(name: str, color: tuple[float, float, float, float], roughness: float = 0.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = get_node_by_type(nodes, 'ShaderNodeBsdfPrincipled')
    if bsdf is None:
        nodes.clear()
        out = nodes.new(type='ShaderNodeOutputMaterial')
        bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
        out.location = (300, 0)
        bsdf.location = (0, 0)
        mat.node_tree.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])

    # Avoid localized input names: use stable indexes when possible.
    if len(bsdf.inputs) > 0:
        bsdf.inputs[0].default_value = color
    roughness_input = bsdf.inputs.get('Roughness') if hasattr(bsdf.inputs, 'get') else None
    if roughness_input is not None:
        roughness_input.default_value = roughness
    elif len(bsdf.inputs) > 2:
        bsdf.inputs[2].default_value = roughness
    return mat


def add_bevel_profile() -> bpy.types.Object:
    bpy.ops.curve.primitive_bezier_circle_add(radius=PROFILE_RADIUS, location=(0, 0, 0))
    profile = bpy.context.active_object
    profile.name = 'LoftProfileCircle'
    profile.data.resolution_u = PROFILE_RESOLUTION
    profile.hide_viewport = True
    profile.hide_render = True
    return profile


def convert_active_to_curve() -> bpy.types.Object:
    bpy.ops.object.convert(target='CURVE')
    obj = bpy.context.active_object
    obj.data.dimensions = '2D'
    obj.data.fill_mode = 'BOTH'
    obj.data.resolution_u = 12
    return obj


def create_letter(letter: str, x_offset: float, font_path: str | None, profile_obj: bpy.types.Object, material) -> bpy.types.Object:
    bpy.ops.object.text_add(location=(x_offset, 0.0, 0.0), rotation=(math.radians(90), 0.0, 0.0))
    txt = bpy.context.active_object
    txt.name = f'Text_{letter}'
    txt.data.body = letter
    txt.data.size = LETTER_SIZE
    txt.data.align_x = 'LEFT'
    txt.data.align_y = 'CENTER'
    txt.data.offset_y = 0.0
    txt.data.resolution_u = 12
    if font_path:
        try:
            txt.data.font = bpy.data.fonts.load(font_path)
        except Exception:
            pass

    curve_obj = convert_active_to_curve()
    curve_obj.name = f'Letter_{letter}'
    curve_obj.data.bevel_mode = 'OBJECT'
    curve_obj.data.bevel_object = profile_obj
    curve_obj.data.bevel_resolution = BEVEL_RESOLUTION
    curve_obj.data.use_fill_caps = True
    curve_obj.data.twist_mode = 'Z_UP'

    if curve_obj.data.materials:
        curve_obj.data.materials[0] = material
    else:
        curve_obj.data.materials.append(material)

    bpy.context.view_layer.update()
    return curve_obj


def create_letters(profile_obj: bpy.types.Object, material) -> list[bpy.types.Object]:
    font_path = find_cyrillic_font()
    letters: list[bpy.types.Object] = []
    x_cursor = 0.0

    for ch in SURNAME:
        obj = create_letter(ch, x_cursor, font_path, profile_obj, material)
        bpy.context.view_layer.update()
        width = max(obj.dimensions.x, 0.6)
        x_cursor += width + LETTER_SPACING
        letters.append(obj)

    bpy.context.view_layer.update()
    min_x = min((obj.matrix_world @ Vector(corner)).x for obj in letters for corner in obj.bound_box)
    max_x = max((obj.matrix_world @ Vector(corner)).x for obj in letters for corner in obj.bound_box)
    center_x = (min_x + max_x) / 2.0
    for obj in letters:
        obj.location.x -= center_x
        obj.location.y = 0.0
        obj.location.z = 0.0

    return letters


def add_ground(material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_plane_add(size=GROUND_SIZE, location=(0, 0, -0.35))
    plane = bpy.context.active_object
    plane.name = 'Ground'
    if plane.data.materials:
        plane.data.materials[0] = material
    else:
        plane.data.materials.append(material)
    return plane


def add_camera() -> bpy.types.Object:
    bpy.ops.object.camera_add(location=(0, -17, 7.5), rotation=(math.radians(74), 0, 0))
    cam = bpy.context.active_object
    cam.name = 'RenderCamera'
    cam.data.lens = 52
    bpy.context.scene.camera = cam
    return cam


def add_lights() -> None:
    bpy.ops.object.light_add(type='AREA', location=(0, -10, 10))
    key = bpy.context.active_object
    key.name = 'KeyLight'
    key.data.energy = 3500
    key.data.shape = 'RECTANGLE'
    key.data.size = 12
    key.data.size_y = 6
    key.rotation_euler = (math.radians(68), 0, 0)

    bpy.ops.object.light_add(type='AREA', location=(8, 4, 6))
    rim = bpy.context.active_object
    rim.name = 'RimLight'
    rim.data.energy = 1100
    rim.data.size = 6
    rim.rotation_euler = (math.radians(58), 0, math.radians(135))


def create_stage_collections(letter_objects: list[bpy.types.Object], ground: bpy.types.Object, profile: bpy.types.Object) -> None:
    scene_col = bpy.context.scene.collection

    def make_stage(name: str, visible_count: int, realistic: bool):
        col = bpy.data.collections.new(name)
        scene_col.children.link(col)
        stage_objs = []

        for src in [ground] + letter_objects[:visible_count]:
            dup = src.copy()
            dup.data = src.data.copy()
            col.objects.link(dup)
            stage_objs.append(dup)

        prof = profile.copy()
        prof.data = profile.data.copy()
        prof.hide_viewport = True
        prof.hide_render = True
        col.objects.link(prof)

        for obj in stage_objs:
            if obj.type == 'CURVE':
                obj.data.bevel_object = prof

        col['display_style'] = 'RENDERED' if realistic else 'MATERIAL'
        return col

    make_stage('STAGE_1', 3, False)
    make_stage('STAGE_2', 6, False)
    make_stage('STAGE_3', len(letter_objects), False)
    make_stage('FINAL', len(letter_objects), True)


def main() -> None:
    clear_scene()
    setup_scene()

    text_mat = make_material('TextMaterial', (0.82, 0.84, 0.89, 1.0), roughness=0.28)
    ground_mat = make_material('GroundMaterial', (0.14, 0.15, 0.18, 1.0), roughness=0.8)

    profile = add_bevel_profile()
    letters = create_letters(profile, text_mat)
    ground = add_ground(ground_mat)
    add_camera()
    add_lights()
    create_stage_collections(letters, ground, profile)

    bpy.ops.object.select_all(action='DESELECT')
    for obj in letters:
        obj.select_set(True)
    if letters:
        bpy.context.view_layer.objects.active = letters[0]

    print('Done: Blender loft-style surname project generated.')


if __name__ == '__main__':
    main()
