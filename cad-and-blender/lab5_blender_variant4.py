
import bpy
import math
from mathutils import Vector

# ---------------------------
# Utilities
# ---------------------------

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        if block.users == 0:
            bpy.data.materials.remove(block)
    for block in list(bpy.data.curves):
        if block.users == 0:
            bpy.data.curves.remove(block)

def get_or_create_collection(name):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll

def set_active_collection(coll):
    layer_collection = bpy.context.view_layer.layer_collection
    target = find_layer_collection(layer_collection, coll.name)
    if target:
        bpy.context.view_layer.active_layer_collection = target

def find_layer_collection(layer_collection, name):
    if layer_collection.collection.name == name:
        return layer_collection
    for child in layer_collection.children:
        found = find_layer_collection(child, name)
        if found:
            return found
    return None

def move_object_to_collection(obj, coll):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    coll.objects.link(obj)

def make_principled_material(name, base_color=(0.93, 0.93, 0.95, 1.0), roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break
    if bsdf is None:
        bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
        output = None
        for node in nodes:
            if node.type == 'OUTPUT_MATERIAL':
                output = node
                break
        if output:
            nt.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    if 'Base Color' in bsdf.inputs:
        bsdf.inputs['Base Color'].default_value = base_color
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def apply_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)

def add_cube(name, dims, loc, coll, mat=None, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.dimensions = dims
    move_object_to_collection(obj, coll)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat:
        apply_mat(obj, mat)
    return obj

def add_cylinder(name, radius, depth, loc, rot, coll, mat=None, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=loc, rotation=rot, vertices=verts)
    obj = bpy.context.active_object
    obj.name = name
    move_object_to_collection(obj, coll)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat:
        apply_mat(obj, mat)
    return obj

def add_plane(name, size, loc, coll, mat=None):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    move_object_to_collection(obj, coll)
    if mat:
        apply_mat(obj, mat)
    return obj

def boolean_apply(target, cutter, operation='DIFFERENCE'):
    mod = target.modifiers.new(name=f'Bool_{cutter.name}', type='BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    target.select_set(False)

def join_objects(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    return obj

def duplicate_to_collection(obj, new_name, coll, location=None):
    dup = obj.copy()
    dup.data = obj.data.copy()
    dup.name = new_name
    if location:
        dup.location = location
    coll.objects.link(dup)
    return dup

# ---------------------------
# Scene / world / camera / light
# ---------------------------

def setup_scene():
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.01
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 64
    scene.eevee.taa_samples = 32
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.film_transparent = False

    world = bpy.data.worlds['World']
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0.035, 0.035, 0.045, 1.0)
        bg.inputs[1].default_value = 0.65

def setup_camera_and_light(coll):
    bpy.ops.object.camera_add(location=(3.9, -5.8, 3.0), rotation=(math.radians(78), 0, math.radians(35)))
    cam = bpy.context.active_object
    cam.name = 'RenderCamera'
    cam.data.lens = 48
    move_object_to_collection(cam, coll)
    bpy.context.scene.camera = cam

    bpy.ops.object.light_add(type='AREA', location=(2.0, -3.5, 4.0), rotation=(math.radians(65), 0, math.radians(15)))
    light = bpy.context.active_object
    light.name = 'KeyLight'
    light.data.energy = 2800
    light.data.shape = 'RECTANGLE'
    light.data.size = 3.5
    light.data.size_y = 2.2
    move_object_to_collection(light, coll)
    return cam, light

# ---------------------------
# Model
# ---------------------------

def build_variant4_model(coll, mat):
    # Dimensions are an interpreted approximation of variant 4 from Appendix A.
    # Goal: reproduce the constructive logic of Lab 5 (primitives + Boolean).
    parts = []

    base = add_cube('Base', (10.0, 5.0, 1.0), (0.0, 0.0, 0.5), coll, mat)
    parts.append(base)

    left_wall = add_cube('LeftWall', (2.0, 5.0, 5.0), (-4.0, 0.0, 3.0), coll, mat)
    parts.append(left_wall)

    center_block = add_cube('CenterBlock', (6.0, 5.0, 4.0), (-0.3, 0.0, 3.0), coll, mat)
    parts.append(center_block)

    right_post = add_cube('RightPost', (1.0, 5.0, 3.0), (4.0, 0.0, 2.0), coll, mat)
    parts.append(right_post)

    left_support = add_cube('LeftSupport', (1.0, 5.0, 5.2), (-2.7, 0.0, 3.1), coll, mat, rot=(0.0, math.radians(-28), 0.0))
    parts.append(left_support)

    right_support = add_cube('RightSupport', (1.0, 5.0, 4.8), (2.8, 0.0, 3.0), coll, mat, rot=(0.0, math.radians(30), 0.0))
    parts.append(right_support)

    top_bridge = add_cube('TopBridge', (3.0, 5.0, 1.4), (0.8, 0.0, 5.3), coll, mat)
    parts.append(top_bridge)

    # Join constructive solids
    solid = join_objects(parts, 'Variant4Solid')
    apply_mat(solid, mat)

    # Cutters visible in STAGE_3 / applied in FINAL
    groove_top = add_cylinder(
        'TopGrooveCutter',
        radius=1.0,
        depth=5.4,
        loc=(0.0, 0.0, 5.3),
        rot=(math.radians(90), 0.0, 0.0),
        coll=coll,
        mat=None,
    )

    groove_bottom = add_cylinder(
        'BottomGrooveCutter',
        radius=1.0,
        depth=5.4,
        loc=(1.0, 0.0, 1.0),
        rot=(math.radians(90), 0.0, 0.0),
        coll=coll,
        mat=None,
    )

    # Hide cutters for final later if needed
    return solid, groove_top, groove_bottom

def build_stage_collection(name, mode, x_offset, mats):
    coll = get_or_create_collection(name)
    set_active_collection(coll)
    mat = mats['model']

    # Ground per stage
    ground = add_plane(f'{name}_Ground', 20, (x_offset, 0.0, 0.0), coll, mats['ground'])

    if mode == 1:
        # primitives only
        add_cube('Base', (10.0, 5.0, 1.0), (x_offset + 0.0, 0.0, 0.5), coll, mat)
        add_cube('LeftWall', (2.0, 5.0, 5.0), (x_offset - 4.0, 0.0, 3.0), coll, mat)
        add_cube('CenterBlock', (6.0, 5.0, 4.0), (x_offset - 0.3, 0.0, 3.0), coll, mat)
        add_cube('RightPost', (1.0, 5.0, 3.0), (x_offset + 4.0, 0.0, 2.0), coll, mat)
    elif mode == 2:
        add_cube('Base', (10.0, 5.0, 1.0), (x_offset + 0.0, 0.0, 0.5), coll, mat)
        add_cube('LeftWall', (2.0, 5.0, 5.0), (x_offset - 4.0, 0.0, 3.0), coll, mat)
        add_cube('CenterBlock', (6.0, 5.0, 4.0), (x_offset - 0.3, 0.0, 3.0), coll, mat)
        add_cube('RightPost', (1.0, 5.0, 3.0), (x_offset + 4.0, 0.0, 2.0), coll, mat)
        add_cube('LeftSupport', (1.0, 5.0, 5.2), (x_offset - 2.7, 0.0, 3.1), coll, mat, rot=(0.0, math.radians(-28), 0.0))
        add_cube('RightSupport', (1.0, 5.0, 4.8), (x_offset + 2.8, 0.0, 3.0), coll, mat, rot=(0.0, math.radians(30), 0.0))
        add_cube('TopBridge', (3.0, 5.0, 1.4), (x_offset + 0.8, 0.0, 5.3), coll, mat)
    elif mode == 3:
        solid, top, bottom = build_variant4_model(coll, mat)
        solid.location.x += x_offset
        top.location.x += x_offset
        bottom.location.x += x_offset
        # make cutters visible for screenshot
        top.display_type = 'WIRE'
        bottom.display_type = 'WIRE'
    else:
        solid, top, bottom = build_variant4_model(coll, mat)
        solid.location.x += x_offset
        top.location.x += x_offset
        bottom.location.x += x_offset
        boolean_apply(solid, top, 'DIFFERENCE')
        boolean_apply(solid, bottom, 'DIFFERENCE')
        top.hide_viewport = True
        top.hide_render = True
        bottom.hide_viewport = True
        bottom.hide_render = True

    return coll

def set_collection_visibility(active_name):
    for coll in bpy.data.collections:
        lc = find_layer_collection(bpy.context.view_layer.layer_collection, coll.name)
        if lc:
            if coll.name in {'SETUP'}:
                lc.exclude = False
            else:
                lc.exclude = (coll.name != active_name)

def main():
    clear_scene()
    setup_scene()

    mats = {
        'model': make_principled_material('ModelWhite', (0.93, 0.94, 0.97, 1.0), 0.32),
        'ground': make_principled_material('GroundGray', (0.78, 0.80, 0.84, 1.0), 0.75),
    }

    setup_coll = get_or_create_collection('SETUP')
    set_active_collection(setup_coll)
    setup_camera_and_light(setup_coll)

    build_stage_collection('STAGE_1', 1, 0.0, mats)
    build_stage_collection('STAGE_2', 2, 0.0, mats)
    build_stage_collection('STAGE_3', 3, 0.0, mats)
    build_stage_collection('FINAL', 4, 0.0, mats)

    set_collection_visibility('FINAL')

    # Nice viewport defaults
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'MATERIAL'
            area.spaces.active.overlay.show_overlays = False

if __name__ == '__main__':
    main()
