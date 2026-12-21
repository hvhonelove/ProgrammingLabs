# -*- coding: utf-8 -*-
"""
Lab 7 (Animation of a 3D scene) adapted for Blender 5.x.
Creates the surname "КИНО" as curve-based loft-style letters and
builds a simple animation clip:
- letters appear sequentially from below the ground plane,
- each letter slightly rotates into place,
- camera performs a smooth dolly move,
- ready for viewport preview or final render.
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
FPS = 24
FRAME_START = 1
FRAME_END = 180
LETTER_DELAY = 12
LETTER_ANIM_LEN = 22
DROP_START_Z = -1.2
FINAL_Z = 0.18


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
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    # Blender 5.1 can reject video enums here in some builds/localizations.
    # Use PNG image sequence by default for maximum compatibility.
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = "//lab7_frames/frame_"
    scene.render.film_transparent = False
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except Exception:
        pass

    if hasattr(scene, 'eevee'):
        if hasattr(scene.eevee, 'taa_render_samples'):
            scene.eevee.taa_render_samples = 96
        if hasattr(scene.eevee, 'taa_samples'):
            scene.eevee.taa_samples = 48
        if hasattr(scene.eevee, 'use_gtao'):
            scene.eevee.use_gtao = True

    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new('World')
        bpy.context.scene.world = world

    world.use_nodes = True
    bg = get_node_by_type(world.node_tree.nodes, 'ShaderNodeBackground')
    if bg:
        bg.inputs[0].default_value = (0.030, 0.032, 0.040, 1.0)
        bg.inputs[1].default_value = 0.75


def make_material(name: str, color: tuple[float, float, float, float], roughness: float = 0.35):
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

    for i, obj in enumerate(letters):
        obj.location.x -= center_x
        obj.location.y = 0.0
        obj.location.z = DROP_START_Z
        obj.rotation_euler = (math.radians(90), 0.0, math.radians(10 - i * 1.5))
        obj["final_x"] = obj.location.x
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
    bpy.ops.object.camera_add(location=(-8.2, -18.0, 5.6), rotation=(math.radians(75), 0.0, math.radians(-8)))
    cam = bpy.context.active_object
    cam.name = 'RenderCamera'
    cam.data.lens = 55
    bpy.context.scene.camera = cam
    return cam


def add_lights() -> tuple[bpy.types.Object, bpy.types.Object]:
    bpy.ops.object.light_add(type='AREA', location=(-3, -8, 10))
    key = bpy.context.active_object
    key.name = 'KeyLight'
    key.data.energy = 3200
    key.data.shape = 'RECTANGLE'
    key.data.size = 12
    key.data.size_y = 6
    key.rotation_euler = (math.radians(65), 0, math.radians(8))

    bpy.ops.object.light_add(type='AREA', location=(10, 5, 7))
    rim = bpy.context.active_object
    rim.name = 'RimLight'
    rim.data.energy = 900
    rim.data.size = 7
    rim.rotation_euler = (math.radians(58), 0, math.radians(135))
    return key, rim


def _iter_action_fcurves(action):
    """Compatibility wrapper for Blender versions with different Action APIs."""
    if action is None:
        return []

    # Blender versions with classic API.
    if hasattr(action, "fcurves"):
        try:
            return list(action.fcurves)
        except Exception:
            pass

    # Newer layered action API variants.
    try:
        layers = getattr(action, "layers", None)
        if layers:
            out = []
            for layer in layers:
                for strip in getattr(layer, "strips", []):
                    channelbags = getattr(strip, "channelbags", None)
                    if channelbags:
                        for bag in channelbags:
                            out.extend(list(getattr(bag, "fcurves", [])))
            if out:
                return out
    except Exception:
        pass

    # If API changed again, just skip custom interpolation instead of crashing.
    return []



def set_keyframe_interpolation_bezier(obj: bpy.types.Object):
    if obj.animation_data and obj.animation_data.action:
        for fcurve in _iter_action_fcurves(obj.animation_data.action):
            for kf in fcurve.keyframe_points:
                kf.interpolation = 'BEZIER'
                if hasattr(kf, "easing"):
                    kf.easing = 'EASE_IN_OUT'


def animate_letters(letters: list[bpy.types.Object]) -> None:
    for i, obj in enumerate(letters):
        start = FRAME_START + i * LETTER_DELAY
        mid = start + LETTER_ANIM_LEN - 6
        end = start + LETTER_ANIM_LEN

        obj.location.z = DROP_START_Z
        obj.rotation_euler[2] = math.radians(12 - i)
        obj.keyframe_insert(data_path="location", frame=start)
        obj.keyframe_insert(data_path="rotation_euler", frame=start)

        obj.location.z = FINAL_Z + 0.18
        obj.rotation_euler[2] = math.radians(-3)
        obj.keyframe_insert(data_path="location", frame=mid)
        obj.keyframe_insert(data_path="rotation_euler", frame=mid)

        obj.location.z = FINAL_Z
        obj.rotation_euler[2] = 0.0
        obj.keyframe_insert(data_path="location", frame=end)
        obj.keyframe_insert(data_path="rotation_euler", frame=end)

        set_keyframe_interpolation_bezier(obj)


def animate_camera(cam: bpy.types.Object) -> None:
    scene = bpy.context.scene
    scene.frame_set(FRAME_START)
    cam.location = Vector((-8.2, -18.0, 5.6))
    cam.rotation_euler = (math.radians(75), 0.0, math.radians(-8))
    cam.keyframe_insert(data_path="location", frame=FRAME_START)
    cam.keyframe_insert(data_path="rotation_euler", frame=FRAME_START)

    scene.frame_set(FRAME_END)
    cam.location = Vector((1.5, -15.2, 4.9))
    cam.rotation_euler = (math.radians(78), 0.0, math.radians(4))
    cam.keyframe_insert(data_path="location", frame=FRAME_END)
    cam.keyframe_insert(data_path="rotation_euler", frame=FRAME_END)
    set_keyframe_interpolation_bezier(cam)


def add_timeline_markers() -> None:
    scene = bpy.context.scene
    markers = scene.timeline_markers
    markers.clear()
    markers.new("Старт анимации", frame=1)
    markers.new("Появление первых букв", frame=25)
    markers.new("Почти готовая сцена", frame=95)
    markers.new("Финальный кадр", frame=180)


def main() -> None:
    clear_scene()
    setup_scene()

    text_mat = make_material('TextMaterial', (0.86, 0.88, 0.93, 1.0), roughness=0.24)
    ground_mat = make_material('GroundMaterial', (0.16, 0.17, 0.20, 1.0), roughness=0.82)

    profile = add_bevel_profile()
    letters = create_letters(profile, text_mat)
    add_ground(ground_mat)
    cam = add_camera()
    add_lights()

    animate_letters(letters)
    animate_camera(cam)
    add_timeline_markers()

    bpy.context.scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    print('Done: Lab 7 animation scene generated. Render output: //lab7_frames/frame_####.png')


if __name__ == '__main__':
    main()
