import bpy
import json
import math
import os
from mathutils import Vector

FT = 0.3048
MAX_Z_FT = 45.0

PROJECT_DIR = r"a:\My Work\3D House\blender_project"
ASSETS_DIR = os.path.join(PROJECT_DIR, "assets")
RENDERS_DIR = os.path.join(PROJECT_DIR, "renders")
BMW_GLB = r"a:\My Work\3D House\Models\bmw_car.glb"
os.makedirs(RENDERS_DIR, exist_ok=True)

with open(os.path.join(ASSETS_DIR, "manifest.json"), "r", encoding="utf-8") as f:
    MANIFEST = json.load(f)


def ft_pos(x_ft, y_ft, z_ft):
    """Convert Three.js feet (x, y_up, z_depth) -> Blender meters (X, Y_back, Z_up)."""
    return (x_ft * FT, (MAX_Z_FT - z_ft) * FT, y_ft * FT)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def make_clean_plaster_material(name, base_color=(0.93, 0.91, 0.88, 1.0), roughness=0.72, bump_strength=0.06):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-600, -150)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-360, -150)
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.65
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-100, -150)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.01
    links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_pbr_material(name, tex_key=None, base_color=(0.8, 0.8, 0.8, 1.0), roughness=0.5, metallic=0.0, scale=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_info = MANIFEST.get(tex_key, {}) if tex_key else {}
    if tex_info:
        tex_coord = nodes.new("ShaderNodeTexCoord")
        tex_coord.location = (-750, 0)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-550, 0)
        mapping.inputs["Scale"].default_value = (scale, scale, scale)
        links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

        if "Diffuse" in tex_info and os.path.exists(tex_info["Diffuse"]):
            img_d = bpy.data.images.load(tex_info["Diffuse"], check_existing=True)
            tex_d = nodes.new("ShaderNodeTexImage")
            tex_d.location = (-280, 220)
            tex_d.image = img_d
            tex_d.projection = 'BOX'
            tex_d.projection_blend = 0.2
            links.new(mapping.outputs["Vector"], tex_d.inputs["Vector"])
            links.new(tex_d.outputs["Color"], bsdf.inputs["Base Color"])

        if "nor_gl" in tex_info and os.path.exists(tex_info["nor_gl"]):
            img_n = bpy.data.images.load(tex_info["nor_gl"], check_existing=True)
            img_n.colorspace_settings.name = "Non-Color"
            tex_n = nodes.new("ShaderNodeTexImage")
            tex_n.location = (-280, -140)
            tex_n.image = img_n
            tex_n.projection = 'BOX'
            tex_n.projection_blend = 0.2
            links.new(mapping.outputs["Vector"], tex_n.inputs["Vector"])
            norm_map = nodes.new("ShaderNodeNormalMap")
            norm_map.location = (-20, -140)
            norm_map.inputs["Strength"].default_value = 0.35
            links.new(tex_n.outputs["Color"], norm_map.inputs["Color"])
            links.new(norm_map.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_glass_material(name="ArchGlass"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.88, 0.95, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["IOR"].default_value = 1.5
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = 0.92
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = 0.92
    return mat


def make_emission_material(name="WarmLED", color=(1.0, 0.86, 0.65, 1.0), strength=6.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def add_box_ft(name, w_ft, h_ft, d_ft, x_ft, y_ft, z_ft, mat, col, rot_z_rad=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=ft_pos(x_ft, y_ft, z_ft))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (w_ft * FT, d_ft * FT, h_ft * FT)
    if rot_z_rad != 0.0:
        obj.rotation_euler = (0.0, 0.0, rot_z_rad)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def add_wall_segment_ft(name, x1, z1, x2, z2, thickness=0.48, height=10.0, y_base=0.0, mat=None, col=None):
    dx = x2 - x1
    dz = z2 - z1
    length = math.hypot(dx, dz)
    if length < 0.05:
        return None
    cx = (x1 + x2) / 2.0
    cz = (z1 + z2) / 2.0
    # In Blender: X = x_ft, Y = (45 - z_ft), so vector is (dx, -dz)
    angle = math.atan2(-dz, dx)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=ft_pos(cx, y_base + height / 2.0, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (length * FT, thickness * FT, height * FT)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler = (0.0, 0.0, angle)
    if mat:
        obj.data.materials.append(mat)
    link_to_collection(obj, col)
    return obj


def add_wall_with_door_ft(prefix, x1, z1, x2, z2, door_start, door_end, door_h=7.6, thickness=0.45, mat_wall=None, mat_frame=None, col=None):
    H = 10.0
    is_x = abs(x2 - x1) > abs(z2 - z1)
    if is_x:
        if door_start > x1:
            add_wall_segment_ft(f"{prefix}_L", x1, z1, door_start, z1, thickness, H, 0, mat_wall, col)
        if door_end < x2:
            add_wall_segment_ft(f"{prefix}_R", door_end, z1, x2, z1, thickness, H, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Top", door_start, z1, door_end, z1, thickness, H - door_h, door_h, mat_wall, col)
        if mat_frame:
            add_box_ft(f"{prefix}_FrameL", 0.18, door_h, thickness + 0.12, door_start + 0.09, door_h / 2, z1, mat_frame, col)
            add_box_ft(f"{prefix}_FrameR", 0.18, door_h, thickness + 0.12, door_end - 0.09, door_h / 2, z1, mat_frame, col)
            add_box_ft(f"{prefix}_FrameT", door_end - door_start, 0.18, thickness + 0.12, (door_start + door_end) / 2, door_h - 0.09, z1, mat_frame, col)
    else:
        if door_start > z1:
            add_wall_segment_ft(f"{prefix}_L", x1, z1, x1, door_start, thickness, H, 0, mat_wall, col)
        if door_end < z2:
            add_wall_segment_ft(f"{prefix}_R", x1, door_end, x1, z2, thickness, H, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Top", x1, door_start, x1, door_end, thickness, H - door_h, door_h, mat_wall, col)
        if mat_frame:
            add_box_ft(f"{prefix}_FrameL", thickness + 0.12, door_h, 0.18, x1, door_h / 2, door_start + 0.09, mat_frame, col)
            add_box_ft(f"{prefix}_FrameR", thickness + 0.12, door_h, 0.18, x1, door_h / 2, door_end - 0.09, mat_frame, col)
            add_box_ft(f"{prefix}_FrameT", thickness + 0.12, 0.18, door_end - door_start, x1, door_h - 0.09, (door_start + door_end) / 2, mat_frame, col)


def add_wall_with_window_ft(prefix, x1, z1, x2, z2, win_start, win_end, sill=2.4, win_top=8.2, thickness=0.52, mat_wall=None, mat_frame=None, mat_glass=None, col=None):
    H = 10.0
    is_x = abs(x2 - x1) > abs(z2 - z1)
    if is_x:
        if win_start > x1:
            add_wall_segment_ft(f"{prefix}_L", x1, z1, win_start, z1, thickness, H, 0, mat_wall, col)
        if win_end < x2:
            add_wall_segment_ft(f"{prefix}_R", win_end, z1, x2, z1, thickness, H, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Sill", win_start, z1, win_end, z1, thickness, sill, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Head", win_start, z1, win_end, z1, thickness, H - win_top, win_top, mat_wall, col)
        w = win_end - win_start
        h = win_top - sill
        cx = (win_start + win_end) / 2
        cy = sill + h / 2
        add_box_ft(f"{prefix}_Glass", w, h, 0.06, cx, cy, z1, mat_glass, col)
        add_box_ft(f"{prefix}_MB", w, 0.16, 0.25, cx, sill + 0.08, z1, mat_frame, col)
        add_box_ft(f"{prefix}_MT", w, 0.16, 0.25, cx, win_top - 0.08, z1, mat_frame, col)
        add_box_ft(f"{prefix}_ML", 0.16, h, 0.25, win_start + 0.08, cy, z1, mat_frame, col)
        add_box_ft(f"{prefix}_MR", 0.16, h, 0.25, win_end - 0.08, cy, z1, mat_frame, col)
        add_box_ft(f"{prefix}_MC", 0.10, h, 0.20, cx, cy, z1, mat_frame, col)
    else:
        if win_start > z1:
            add_wall_segment_ft(f"{prefix}_L", x1, z1, x1, win_start, thickness, H, 0, mat_wall, col)
        if win_end < z2:
            add_wall_segment_ft(f"{prefix}_R", x1, win_end, x1, z2, thickness, H, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Sill", x1, win_start, x1, win_end, thickness, sill, 0, mat_wall, col)
        add_wall_segment_ft(f"{prefix}_Head", x1, win_start, x1, win_end, thickness, H - win_top, win_top, mat_wall, col)
        d = win_end - win_start
        h = win_top - sill
        cz = (win_start + win_end) / 2
        cy = sill + h / 2
        add_box_ft(f"{prefix}_Glass", 0.06, h, d, x1, cy, cz, mat_glass, col)
        add_box_ft(f"{prefix}_MB", 0.25, 0.16, d, x1, sill + 0.08, cz, mat_frame, col)
        add_box_ft(f"{prefix}_MT", 0.25, 0.16, d, x1, win_top - 0.08, cz, mat_frame, col)
        add_box_ft(f"{prefix}_ML", 0.25, h, 0.16, x1, cy, win_start + 0.08, mat_frame, col)
        add_box_ft(f"{prefix}_MR", 0.25, h, 0.16, x1, cy, win_end - 0.08, mat_frame, col)


def world_bounds(objs):
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type != 'MESH':
            continue
        for corner in o.bound_box:
            wc = o.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    return min_v, max_v


def import_gltf_asset(name, filepath, target_pos_ft, target_len_m=None, target_width_m=None, target_height_m=None, rot_z_deg=0.0, col=None, align_longest_to_y=False):
    if not filepath or not os.path.exists(filepath):
        print(f"Missing model {name}: {filepath}")
        return None
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    imported = [o for o in bpy.data.objects if o not in before]
    if not imported:
        return None

    parent = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(parent)
    link_to_collection(parent, col)

    roots = [o for o in imported if o.parent not in imported]
    for o in imported:
        link_to_collection(o, col)
    for r in roots:
        r.parent = parent

    bpy.context.view_layer.update()
    min_v, max_v = world_bounds(imported)
    size = max_v - min_v

    if align_longest_to_y and size.x > size.y:
        parent.rotation_euler.z += math.radians(90.0)
        bpy.context.view_layer.update()
        min_v, max_v = world_bounds(imported)
        size = max_v - min_v

    if rot_z_deg != 0.0:
        parent.rotation_euler.z += math.radians(rot_z_deg)
        bpy.context.view_layer.update()
        min_v, max_v = world_bounds(imported)
        size = max_v - min_v

    scale = 1.0
    if target_height_m and size.z > 0.001:
        scale = target_height_m / size.z
    elif target_len_m and max(size.x, size.y) > 0.001:
        scale = target_len_m / max(size.x, size.y)
    elif target_width_m and min(size.x, size.y) > 0.001:
        scale = target_width_m / min(size.x, size.y)

    if target_len_m and max(size.x, size.y) * scale > target_len_m:
        scale = target_len_m / max(size.x, size.y, 0.001)
    if target_width_m and min(size.x, size.y) * scale > target_width_m:
        scale = target_width_m / max(min(size.x, size.y), 0.001)

    parent.scale = (scale, scale, scale)
    bpy.context.view_layer.update()

    min_v, max_v = world_bounds(imported)
    center = (min_v + max_v) * 0.5
    tx, ty, tz = ft_pos(*target_pos_ft)
    parent.location.x += tx - center.x
    parent.location.y += ty - center.y
    parent.location.z += tz - min_v.z
    bpy.context.view_layer.update()
    return parent


def add_beveled_box_ft(name, w_ft, h_ft, d_ft, x_ft, y_ft, z_ft, mat, col, bevel_m=0.015):
    obj = add_box_ft(name, w_ft, h_ft, d_ft, x_ft, y_ft, z_ft, mat, col)
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_m
    bev.segments = 2
    return obj


def add_modern_plant_ft(prefix, x_ft, z_ft, m_pot, col):
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.45 * FT, depth=0.95 * FT, location=ft_pos(x_ft, 0.55, z_ft))
    pot = bpy.context.active_object
    pot.name = f"{prefix}_Pot"
    pot.data.materials.append(m_pot)
    link_to_collection(pot, col)
    m_leaf = make_pbr_material(f"{prefix}_Leaf", None, (0.12, 0.30, 0.12, 1.0), roughness=0.45)
    for i in range(6):
        ang = (i / 6.0) * math.tau
        lx = x_ft + math.cos(ang) * 0.32
        lz = z_ft + math.sin(ang) * 0.32
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.38 * FT, location=ft_pos(lx, 1.35 + (i % 2) * 0.3, lz))
        leaf = bpy.context.active_object
        leaf.name = f"{prefix}_Leaf_{i}"
        leaf.scale = (0.45, 0.2, 1.35)
        leaf.rotation_euler = (0.35, 0.0, ang)
        leaf.data.materials.append(m_leaf)
        link_to_collection(leaf, col)


def add_modern_bed_ft(prefix, x_ft, z_ft, facing_x_sign, m_frame, m_sheet, m_duvet, m_head, col):
    """Build a realistic beveled modern platform bed strictly inside room bounds."""
    # facing_x_sign: +1 means headboard at -X (Bed 1), -1 means headboard at +X (Bed 2)
    add_beveled_box_ft(f"{prefix}_Frame", 6.5, 0.85, 6.2, x_ft, 0.50, z_ft, m_frame, col, 0.02)
    add_beveled_box_ft(f"{prefix}_Mattress", 6.2, 0.65, 5.9, x_ft + 0.1 * facing_x_sign, 1.15, z_ft, m_sheet, col, 0.04)
    add_beveled_box_ft(f"{prefix}_Duvet", 4.1, 0.24, 6.0, x_ft + 1.15 * facing_x_sign, 1.52, z_ft, m_duvet, col, 0.05)
    add_beveled_box_ft(f"{prefix}_Headboard", 0.42, 3.3, 6.5, x_ft - 3.2 * facing_x_sign, 1.73, z_ft, m_head, col, 0.03)
    for pz in (-1.4, 1.4):
        add_beveled_box_ft(f"{prefix}_Pillow_{pz}", 1.1, 0.38, 2.2, x_ft - 2.2 * facing_x_sign, 1.66, z_ft + pz, m_sheet, col, 0.06)


def build_scene():
    clear_scene()

    col_arch = get_or_create_collection("Architecture")
    col_stairs = get_or_create_collection("Stairs_Doors")
    col_furn = get_or_create_collection("Furniture")
    col_car = get_or_create_collection("Car_BMW")
    col_roof = get_or_create_collection("Roof")
    col_lights = get_or_create_collection("Lighting")

    # Materials
    m_wall_int = make_clean_plaster_material("Wall_Interior", (0.94, 0.92, 0.88, 1.0), roughness=0.72, bump_strength=0.05)
    m_wall_ext = make_clean_plaster_material("Wall_Exterior", (0.83, 0.81, 0.77, 1.0), roughness=0.78, bump_strength=0.07)
    m_marble = make_pbr_material("Floor_Marble", "tex_marble", (0.92, 0.90, 0.87, 1.0), roughness=0.14, scale=0.65)
    m_marble_dark = make_pbr_material("Granite_Dark", None, (0.09, 0.10, 0.12, 1.0), roughness=0.16)
    m_wood_floor = make_pbr_material("Floor_Wood", "tex_wood_floor", (0.55, 0.36, 0.22, 1.0), roughness=0.38, scale=0.7)
    m_walnut = make_pbr_material("Wood_Walnut", "tex_walnut", (0.28, 0.16, 0.09, 1.0), roughness=0.35, scale=0.35)
    m_oak = make_pbr_material("Wood_Oak", "tex_wood_floor", (0.62, 0.44, 0.26, 1.0), roughness=0.38, scale=0.55)
    m_tile = make_pbr_material("Tile_Porch_Bath", "tex_tile", (0.78, 0.77, 0.74, 1.0), roughness=0.42, scale=0.8)
    m_grass = make_pbr_material("Grass_Front", "tex_grass", (0.18, 0.38, 0.16, 1.0), roughness=0.88, scale=1.0)
    m_metal_blk = make_pbr_material("Metal_Black", None, (0.05, 0.06, 0.07, 1.0), roughness=0.28, metallic=0.85)
    m_chrome = make_pbr_material("Metal_Chrome", None, (0.85, 0.87, 0.90, 1.0), roughness=0.12, metallic=0.98)
    m_glass = make_glass_material("Glass_Arch")
    m_led = make_emission_material("LED_Warm", (1.0, 0.88, 0.68, 1.0), strength=8.0)
    m_tv_screen = make_pbr_material("TV_Screen", None, (0.02, 0.02, 0.03, 1.0), roughness=0.06)
    m_road = make_pbr_material("Road_Asphalt", None, (0.14, 0.15, 0.17, 1.0), roughness=0.85)
    m_ground = make_pbr_material("Ground_Surrounding", None, (0.52, 0.54, 0.50, 1.0), roughness=0.92)
    m_sheet = make_pbr_material("Bed_Sheet", None, (0.95, 0.95, 0.96, 1.0), roughness=0.75)
    m_duvet1 = make_pbr_material("Bed_Duvet1", None, (0.20, 0.30, 0.42, 1.0), roughness=0.72)
    m_duvet2 = make_pbr_material("Bed_Duvet2", None, (0.28, 0.38, 0.32, 1.0), roughness=0.72)
    m_headboard = make_pbr_material("Bed_Headboard", None, (0.38, 0.36, 0.34, 1.0), roughness=0.82)

    # 1. Site & Floors
    add_box_ft("Site_Ground", 140, 0.4, 140, 12.5, -0.35, 22.5, m_ground, col_arch)
    add_box_ft("Site_Street", 140, 0.12, 20, 12.5, -0.08, 56, m_road, col_arch)
    add_box_ft("Plinth", 25.6, 0.3, 45.6, 12.5, -0.15, 22.5, m_wall_ext, col_arch)

    add_box_ft("Floor_Bath1", 6.5, 0.08, 4.5, 3.25, 0.04, 2.25, m_tile, col_arch)
    add_box_ft("Floor_Laundry", 12.0, 0.08, 4.5, 12.5, 0.04, 2.25, m_tile, col_arch)
    add_box_ft("Floor_Bath2", 6.5, 0.08, 4.5, 21.75, 0.04, 2.25, m_tile, col_arch)
    add_box_ft("Floor_Bed1", 12.5, 0.08, 11.0, 6.25, 0.04, 10.0, m_wood_floor, col_arch)
    add_box_ft("Floor_Bed2", 12.5, 0.08, 11.0, 18.75, 0.04, 10.0, m_wood_floor, col_arch)
    add_box_ft("Floor_Lounge", 16.5, 0.08, 15.0, 8.25, 0.04, 23.0, m_marble, col_arch)
    add_box_ft("Floor_Kitchen", 8.5, 0.08, 10.5, 20.75, 0.04, 20.75, m_marble, col_arch)
    add_box_ft("Floor_Drawing", 12.5, 0.08, 12.5, 6.25, 0.04, 36.75, m_marble, col_arch)
    add_box_ft("Floor_Green", 12.5, 0.08, 2.0, 6.25, 0.04, 44.0, m_grass, col_arch)
    add_box_ft("Floor_Porch", 12.5, 0.08, 19.0, 18.75, 0.04, 35.5, m_tile, col_arch)
    add_box_ft("Porch_Drain", 12.0, 0.09, 0.4, 18.75, 0.06, 44.3, m_metal_blk, col_arch)

    # 2. Walls, Doors & Windows
    H = 10.0
    add_wall_segment_ft("Wall_Rear", 0, 0, 25, 0, 0.55, H, 0, m_wall_ext, col_arch)
    add_wall_segment_ft("Wall_Left", 0, 0, 0, 43, 0.55, H, 0, m_wall_ext, col_arch)
    add_wall_segment_ft("Wall_Right", 25, 0, 25, 45, 0.55, H, 0, m_wall_ext, col_arch)
    add_wall_with_window_ft("Wall_FrontDraw", 0, 43, 12.5, 43, 2.0, 10.5, 1.5, 8.4, 0.55, m_wall_ext, m_metal_blk, m_glass, col_arch)

    # Front Boundary & Gates
    add_wall_segment_ft("Boundary_L", 0, 43, 0, 45, 0.45, 3.2, 0, m_wall_ext, col_arch)
    add_wall_segment_ft("Boundary_F", 0, 45, 9.5, 45, 0.45, 3.2, 0, m_wall_ext, col_arch)
    add_box_ft("Gate_Pillar1", 0.8, 7.8, 0.8, 9.7, 3.9, 45.0, m_wall_ext, col_arch)
    add_box_ft("Gate_Pillar2", 0.8, 7.8, 0.8, 12.7, 3.9, 45.0, m_wall_ext, col_arch)
    add_box_ft("Gate_Pillar3", 0.8, 7.8, 0.8, 24.7, 3.9, 45.0, m_wall_ext, col_arch)
    add_box_ft("Gate_Wicket", 2.2, 6.2, 0.18, 11.2, 3.1, 45.0, m_metal_blk, col_stairs)
    # Sliding driveway gate open enough to show the BMW cleanly
    add_box_ft("Gate_MainSteel", 3.6, 6.2, 0.2, 22.8, 3.1, 45.1, m_metal_blk, col_stairs)
    add_box_ft("Gate_MainWood", 3.2, 0.35, 0.26, 22.8, 1.8, 45.1, m_oak, col_stairs)

    # Rear Strip
    add_wall_segment_ft("Part_Bath1", 6.5, 0, 6.5, 4.5, 0.42, H, 0, m_wall_int, col_arch)
    add_wall_segment_ft("Part_Bath2", 18.5, 0, 18.5, 4.5, 0.42, H, 0, m_wall_int, col_arch)
    add_wall_with_door_ft("Wall_Bath1", 0, 4.5, 6.5, 4.5, 1.0, 3.5, 7.5, 0.42, m_wall_int, m_walnut, col_arch)
    add_wall_with_window_ft("Wall_Bed1Rear", 6.5, 4.5, 12.5, 4.5, 7.2, 11.6, 2.4, 7.8, 0.42, m_wall_int, m_metal_blk, m_glass, col_arch)
    add_wall_with_window_ft("Wall_Bed2Rear", 12.5, 4.5, 18.5, 4.5, 13.4, 17.8, 2.4, 7.8, 0.42, m_wall_int, m_metal_blk, m_glass, col_arch)
    add_wall_with_door_ft("Wall_Bath2", 18.5, 4.5, 25, 4.5, 21.5, 24.0, 7.5, 0.42, m_wall_int, m_walnut, col_arch)

    # Bedrooms & Lounge
    add_wall_segment_ft("Part_Beds", 12.5, 4.5, 12.5, 15.5, 0.45, H, 0, m_wall_int, col_arch)
    add_wall_with_door_ft("Wall_Bed1Door", 0, 15.5, 12.5, 15.5, 8.6, 11.6, 7.6, 0.45, m_wall_int, m_walnut, col_arch)
    add_wall_with_door_ft("Wall_Bed2Door", 12.5, 15.5, 16.5, 15.5, 13.2, 16.2, 7.6, 0.45, m_wall_int, m_walnut, col_arch)
    add_wall_segment_ft("Wall_KitchRear", 16.5, 15.5, 25, 15.5, 0.45, H, 0, m_wall_int, col_arch)

    # Kitchen Sliding Opening & Window
    add_wall_segment_ft("Wall_KitchL1", 16.5, 15.5, 16.5, 17.0, 0.42, H, 0, m_wall_int, col_arch)
    add_wall_segment_ft("Wall_KitchL_Lintel", 16.5, 17.0, 16.5, 24.4, 0.42, H - 8.2, 8.2, m_wall_int, col_arch)
    add_wall_segment_ft("Wall_KitchL2", 16.5, 24.4, 16.5, 26.0, 0.42, H, 0, m_wall_int, col_arch)
    add_wall_with_window_ft("Wall_KitchFront", 16.5, 26.0, 25.0, 26.0, 18.0, 23.0, 3.4, 7.8, 0.45, m_wall_ext, m_metal_blk, m_glass, col_arch)

    # Kitchen sliding glass doors (open)
    for idx, z_pos in enumerate((15.8, 25.6)):
        x_pos = 16.32 if idx == 0 else 16.68
        pw = 3.7
        add_box_ft(f"KitchDoor_Glass{idx}", 0.10, 8.0, pw, x_pos, 4.0, z_pos, m_glass, col_stairs)
        add_box_ft(f"KitchDoor_FrameL{idx}", 0.16, 8.0, 0.14, x_pos, 4.0, z_pos - pw / 2 + 0.07, m_metal_blk, col_stairs)
        add_box_ft(f"KitchDoor_FrameR{idx}", 0.16, 8.0, 0.14, x_pos, 4.0, z_pos + pw / 2 - 0.07, m_metal_blk, col_stairs)
        add_box_ft(f"KitchDoor_FrameT{idx}", 0.16, 0.14, pw, x_pos, 7.93, z_pos, m_metal_blk, col_stairs)
        add_box_ft(f"KitchDoor_FrameB{idx}", 0.16, 0.14, pw, x_pos, 0.08, z_pos, m_metal_blk, col_stairs)
    add_box_ft("KitchDoor_Track", 0.36, 0.18, 7.6, 16.5, 8.12, 20.7, m_metal_blk, col_stairs)

    # 45-deg Chamfer Main Entrance
    add_wall_segment_ft("Chamfer_1", 12.5, 30.5, 13.3, 29.6, 0.48, H, 0, m_wall_int, col_arch)
    add_wall_segment_ft("Chamfer_2", 15.7, 26.9, 16.5, 26.0, 0.48, H, 0, m_wall_int, col_arch)
    add_wall_segment_ft("Chamfer_Lintel", 13.3, 29.6, 15.7, 26.9, 0.48, H - 7.8, 7.8, m_wall_int, col_arch)
    chamfer_ang = math.atan2(4.5, 4.0)
    add_box_ft("Chamfer_Post1", 0.6, 7.8, 0.22, 13.35, 3.9, 29.55, m_walnut, col_stairs, rot_z_rad=chamfer_ang)
    add_box_ft("Chamfer_Post2", 0.6, 7.8, 0.22, 15.65, 3.9, 26.95, m_walnut, col_stairs, rot_z_rad=chamfer_ang)

    # Drawing Room Walls
    add_wall_with_door_ft("Wall_DrawLounge", 0, 30.5, 12.5, 30.5, 8.2, 12.0, 8.2, 0.45, m_wall_int, m_walnut, col_arch)
    add_wall_with_door_ft("Wall_DrawPorch", 12.5, 30.5, 12.5, 43.0, 39.0, 42.0, 7.6, 0.45, m_wall_int, m_walnut, col_arch)

    # 3. L-Shaped Staircase
    main_steps = 12
    step_rise = 0.62
    step_run = 0.95
    for i in range(main_steps):
        y = (i + 1) * step_rise
        z = 40.5 - i * step_run
        add_box_ft(f"Stair_Riser_{i}", 3.3, step_rise, step_run + 0.04, 23.1, y - step_rise / 2, z, m_marble, col_stairs)
        add_box_ft(f"Stair_Tread_{i}", 3.35, 0.09, step_run + 0.1, 23.1, y, z, m_oak, col_stairs)
    land_y = main_steps * step_rise
    add_box_ft("Stair_Landing", 3.4, 0.45, 3.0, 23.0, land_y - 0.22, 27.6, m_marble, col_stairs)
    for j in range(4):
        y = land_y + (j + 1) * step_rise
        x = 21.0 - j * 0.95
        add_box_ft(f"Stair_UpRiser_{j}", 0.98, step_rise, 2.9, x, y - step_rise / 2, 27.6, m_marble, col_stairs)
        add_box_ft(f"Stair_UpTread_{j}", 1.02, 0.09, 2.95, x, y, 27.6, m_oak, col_stairs)

    # 4. Built-in Architectural Cabinetry, Media Wall, Kitchen & Baths
    # TV Lounge Media Wall (Z=15.9, X: 1..7.6)
    add_box_ft("Media_Marble", 4.8, 8.6, 0.25, 4.3, 4.4, 15.9, m_marble, col_furn)
    for s in range(6):
        add_box_ft(f"Media_SlatL_{s}", 0.18, 8.6, 0.22, 1.0 + s * 0.28, 4.4, 15.9, m_walnut, col_furn)
        add_box_ft(f"Media_SlatR_{s}", 0.18, 8.6, 0.22, 6.9 + s * 0.28, 4.4, 15.9, m_walnut, col_furn)
    add_box_ft("Media_Console", 4.8, 0.85, 1.2, 4.3, 1.35, 16.4, m_oak, col_furn)
    add_box_ft("Media_LED", 4.8, 0.12, 0.12, 4.3, 8.6, 16.1, m_led, col_furn)

    # Kitchen Cabinetry & Appliances
    add_box_ft("Kitch_CabR", 2.2, 2.9, 9.6, 23.6, 1.5, 20.8, m_oak, col_furn)
    add_box_ft("Kitch_TopR", 2.3, 0.16, 9.7, 23.55, 3.0, 20.8, m_marble_dark, col_furn)
    add_box_ft("Kitch_CabB", 5.6, 2.9, 2.2, 19.7, 1.5, 16.9, m_oak, col_furn)
    add_box_ft("Kitch_TopB", 5.7, 0.16, 2.3, 19.7, 3.0, 16.9, m_marble_dark, col_furn)
    add_box_ft("Kitch_UpperR", 1.4, 2.8, 6.5, 24.0, 6.8, 21.5, m_oak, col_furn)
    add_box_ft("Kitch_UpperB", 4.8, 2.8, 1.4, 20.0, 6.8, 16.5, m_oak, col_furn)
    add_box_ft("Kitch_Hob", 2.4, 0.12, 1.5, 20.2, 3.12, 16.9, m_metal_blk, col_furn)
    add_box_ft("Kitch_Hood", 2.4, 1.8, 1.4, 20.2, 6.5, 16.5, m_metal_blk, col_furn)
    add_box_ft("Kitch_Sink", 1.4, 0.14, 2.0, 23.55, 3.1, 21.8, m_chrome, col_furn)
    add_box_ft("Kitch_Fridge", 2.3, 7.2, 2.2, 23.5, 3.65, 24.4, m_chrome, col_furn)
    add_box_ft("Kitch_OvenTower", 2.0, 7.2, 2.0, 17.8, 3.65, 16.8, m_oak, col_furn)

    # Wardrobes & Nightstands
    add_box_ft("Bed1_Wardrobe", 1.4, 6.4, 6.2, 11.55, 5.2, 9.6, m_oak, col_furn)
    add_box_ft("Bed2_Wardrobe", 1.4, 6.4, 6.2, 13.45, 5.2, 9.6, m_oak, col_furn)
    add_box_ft("Bed1_Night1", 1.3, 1.4, 1.3, 1.0, 0.78, 6.2, m_walnut, col_furn)
    add_box_ft("Bed1_Night2", 1.3, 1.4, 1.3, 1.0, 0.78, 13.8, m_walnut, col_furn)
    add_box_ft("Bed2_Night1", 1.3, 1.4, 1.3, 24.0, 0.78, 6.2, m_walnut, col_furn)
    add_box_ft("Bed2_Night2", 1.3, 1.4, 1.3, 24.0, 0.78, 13.8, m_walnut, col_furn)

    # 5. Real 3D Models (Poly Haven + User's BMW) & Sleek Modern Props
    # BMW Car in Car Porch
    import_gltf_asset("BMW_Car", BMW_GLB, (17.0, 0.08, 36.2), target_len_m=4.33, target_width_m=1.95, col=col_car, align_longest_to_y=True)

    # Drawing Room real furniture (Sofa_01 scaled strictly by height=0.85m)
    import_gltf_asset("Draw_Sofa_Main", MANIFEST.get("mod_sofa"), (2.1, 0.08, 36.8), target_height_m=0.85, rot_z_deg=-90, col=col_furn)
    import_gltf_asset("Draw_Chair_1", MANIFEST.get("mod_chair"), (6.2, 0.08, 32.8), target_height_m=0.82, rot_z_deg=0, col=col_furn)
    import_gltf_asset("Draw_Chair_2", MANIFEST.get("mod_chair"), (6.2, 0.08, 40.6), target_height_m=0.82, rot_z_deg=180, col=col_furn)
    add_beveled_box_ft("Draw_TableTop", 2.6, 0.16, 4.2, 5.8, 1.25, 36.8, m_marble, col_furn, 0.02)
    add_beveled_box_ft("Draw_TableBase", 2.2, 1.05, 3.8, 5.8, 0.60, 36.8, m_metal_blk, col_furn, 0.02)
    add_modern_plant_ft("Draw_Plant", 1.3, 41.6, m_sheet, col_furn)

    # TV Lounge real furniture + Sleek 65" OLED TV
    import_gltf_asset("Lounge_Sofa", MANIFEST.get("mod_sofa"), (5.4, 0.08, 28.0), target_height_m=0.85, rot_z_deg=0, col=col_furn)
    import_gltf_asset("Lounge_Chair", MANIFEST.get("mod_chair"), (2.2, 0.08, 22.8), target_height_m=0.82, rot_z_deg=-90, col=col_furn)
    add_beveled_box_ft("Lounge_TableTop", 3.4, 0.16, 2.4, 5.4, 1.20, 23.5, m_marble, col_furn, 0.02)
    add_beveled_box_ft("Lounge_TableBase", 3.0, 1.00, 2.0, 5.4, 0.55, 23.5, m_oak, col_furn, 0.02)
    add_beveled_box_ft("Lounge_TV_Frame", 4.6, 2.75, 0.12, 4.3, 4.5, 16.08, m_metal_blk, col_furn, 0.01)
    add_box_ft("Lounge_TV_Screen", 4.45, 2.60, 0.06, 4.3, 4.5, 16.13, m_tv_screen, col_furn)
    add_modern_plant_ft("Lounge_Plant", 1.3, 17.5, m_sheet, col_furn)

    # Bedrooms modern upholstered beds & real lamps
    add_modern_bed_ft("Bed1", 4.2, 10.0, +1, m_walnut, m_sheet, m_duvet1, m_headboard, col_furn)
    add_modern_bed_ft("Bed2", 20.8, 10.0, -1, m_walnut, m_sheet, m_duvet2, m_headboard, col_furn)
    import_gltf_asset("Bed1_Lamp1", MANIFEST.get("mod_lamp"), (1.0, 1.48, 6.2), target_height_m=0.45, col=col_furn)
    import_gltf_asset("Bed2_Lamp1", MANIFEST.get("mod_lamp"), (24.0, 1.48, 6.2), target_height_m=0.45, col=col_furn)

    # 6. Roof & Modern Architectural Parapet Fascia
    add_box_ft("Roof_Main", 25.8, 0.55, 39.0, 12.5, H + 0.27, 23.9, m_wall_ext, col_roof)
    add_box_ft("Roof_Bath1", 6.8, 0.55, 4.8, 3.25, H + 0.27, 2.25, m_wall_ext, col_roof)
    add_box_ft("Roof_Bath2", 6.8, 0.55, 4.8, 21.75, H + 0.27, 2.25, m_wall_ext, col_roof)
    # Modern cantilever fascia trim over Car Porch & Drawing Room
    add_box_ft("Roof_Fascia_Front", 25.8, 0.65, 1.2, 12.5, H + 0.45, 43.2, m_walnut, col_roof)

    # 7. World HDRI + Sun + Warm Interior Lights
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World_Day")
    scene.world = world
    world.use_nodes = True
    w_nodes = world.node_tree.nodes
    w_links = world.node_tree.links
    w_nodes.clear()
    w_out = w_nodes.new("ShaderNodeOutputWorld")
    w_bg = w_nodes.new("ShaderNodeBackground")
    w_bg.inputs["Strength"].default_value = 0.9
    w_links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    hdr_path = MANIFEST.get("hdri_day")
    if hdr_path and os.path.exists(hdr_path):
        env_tex = w_nodes.new("ShaderNodeTexEnvironment")
        env_tex.image = bpy.data.images.load(hdr_path)
        w_links.new(env_tex.outputs["Color"], w_bg.inputs["Color"])

    # Daylight Sun
    bpy.ops.object.light_add(type='SUN', location=ft_pos(35, 45, 65))
    sun = bpy.context.active_object
    sun.name = "Sun_Daylight"
    sun.data.energy = 3.2
    sun.data.angle = math.radians(1.8)
    sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-35))
    link_to_collection(sun, col_lights)

    # Warm interior ceiling area lights
    for lname, (lx, ly, lz), size_m, energy in [
        ("Light_Lounge", (7.5, 9.5, 23.0), 2.2, 140),
        ("Light_Drawing", (6.2, 9.5, 36.7), 2.0, 120),
        ("Light_Kitchen", (20.7, 9.5, 20.8), 1.6, 110),
        ("Light_Porch", (17.5, 9.5, 36.0), 2.0, 95),
        ("Light_Bed1", (6.2, 9.5, 10.0), 1.6, 80),
        ("Light_Bed2", (18.7, 9.5, 10.0), 1.6, 80),
    ]:
        bpy.ops.object.light_add(type='AREA', location=ft_pos(lx, ly, lz))
        lgt = bpy.context.active_object
        lgt.name = lname
        lgt.data.shape = 'RECTANGLE'
        lgt.data.size = size_m
        lgt.data.size_y = size_m
        lgt.data.energy = energy
        lgt.data.color = (1.0, 0.91, 0.80)
        link_to_collection(lgt, col_lights)

    # 8. Configure Cycles + OptiX GPU + AgX
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ('OPTIX', 'CUDA'))
        scene.cycles.device = 'GPU'
        scene.cycles.denoiser = 'OPTIX'
    except Exception as e:
        print("OptiX setup fallback:", e)
        scene.cycles.device = 'CPU'

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.image_settings.file_format = 'PNG'

    # Save .blend file
    blend_path = os.path.join(PROJECT_DIR, "house_5marla.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Saved blend file:", blend_path)

    # 9. Render 3 Test Views (Exterior Porch/BMW, TV Lounge Interior, Dollhouse Cutaway)
    def aim_camera(name, pos_ft, target_ft, lens_mm=28):
        bpy.ops.object.camera_add(location=ft_pos(*pos_ft))
        cam = bpy.context.active_object
        cam.name = name
        cam.data.lens = lens_mm
        direction = Vector(ft_pos(*target_ft)) - cam.location
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        scene.camera = cam
        return cam

    # View 1: Exterior Car Porch + BMW
    col_roof.hide_render = False
    aim_camera("Cam_Exterior", (20.5, 6.8, 62.0), (13.5, 3.2, 35.0), lens_mm=28)
    scene.render.filepath = os.path.join(RENDERS_DIR, "final_exterior_porch.png")
    bpy.ops.render.render(write_still=True)

    # View 2: TV Lounge Interior
    aim_camera("Cam_TVLounge", (13.2, 5.6, 29.2), (4.2, 3.4, 17.5), lens_mm=24)
    scene.render.filepath = os.path.join(RENDERS_DIR, "final_tv_lounge.png")
    bpy.ops.render.render(write_still=True)

    # View 3: Master Bedroom 1
    aim_camera("Cam_Bedroom1", (10.5, 5.2, 13.8), (3.5, 2.2, 9.2), lens_mm=24)
    scene.render.filepath = os.path.join(RENDERS_DIR, "final_bedroom.png")
    bpy.ops.render.render(write_still=True)

    # View 4: Dollhouse Cutaway (Roof Hidden)
    col_roof.hide_render = True
    aim_camera("Cam_Dollhouse", (36.0, 28.0, 56.0), (12.5, 2.0, 22.0), lens_mm=32)
    scene.render.filepath = os.path.join(RENDERS_DIR, "final_dollhouse.png")
    bpy.ops.render.render(write_still=True)

    col_roof.hide_render = False
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("Test renders complete!")


if __name__ == "__main__":
    build_scene()
