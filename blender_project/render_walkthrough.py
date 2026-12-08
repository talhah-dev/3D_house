import bpy
import math
import os
from mathutils import Vector

FT = 0.3048
MAX_Z_FT = 45.0

PROJECT_DIR = r"a:\My Work\3D House\blender_project"
BLEND_PATH = os.path.join(PROJECT_DIR, "house_5marla.blend")
RENDERS_DIR = os.path.join(PROJECT_DIR, "renders")
os.makedirs(RENDERS_DIR, exist_ok=True)


def ft_pos(x_ft, y_ft, z_ft):
    return Vector((x_ft * FT, (MAX_Z_FT - z_ft) * FT, y_ft * FT))


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene

    # Ensure roof is visible for realistic interior + exterior bounce light
    if "Roof" in bpy.data.collections:
        bpy.data.collections["Roof"].hide_render = False

    # Use EEVEE for fast, cool real-time video rendering (~30-45s total)
    engine_items = {i.identifier for i in scene.render.bl_rna.properties['engine'].enum_items}
    scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engine_items else 'BLENDER_EEVEE'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    # -------------------------------------------------------------------------
    # 1. ADJUST INTERIOR FILL FOR WALKTHROUGH VIDEO (Dusk already rendered)
    # -------------------------------------------------------------------------
    for obj in bpy.data.objects:
        if obj.type == 'LIGHT' and obj.data.type == 'AREA':
            obj.data.energy = obj.data.energy * 1.25  # Slightly brighter interior fill for clean 24-sample video

    # -------------------------------------------------------------------------
    # 2. ANIMATE SMOOTH 10-SECOND WALKTHROUGH (240 FRAMES @ 24 FPS, 1280x720)
    # -------------------------------------------------------------------------
    bpy.ops.object.camera_add(location=ft_pos(18.5, 5.2, 58.0))
    cam = bpy.context.active_object
    cam.name = "Cam_Walkthrough"
    cam.data.lens = 24.0
    cam.data.clip_start = 0.05
    scene.camera = cam

    bpy.ops.object.empty_add(type='PLAIN_AXES', location=ft_pos(16.5, 2.5, 36.0))
    target = bpy.context.active_object
    target.name = "Cam_Walkthrough_Target"

    track = cam.constraints.new(type='TRACK_TO')
    track.target = target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'

    # Keyframes: (frame, cam_pos_ft, target_pos_ft) — 180 frames @ 24fps (7.5s)
    keyframes = [
        (1,   (18.5, 5.2, 58.0), (16.5, 2.4, 36.0)),  # Street view looking at Car Porch & BMW
        (38,  (14.5, 4.8, 42.5), (16.6, 2.4, 34.0)),  # Entering Car Porch past BMW
        (65,  (14.2, 4.8, 32.0), (14.5, 4.0, 26.0)),  # Approaching 45-deg Chamfer Main Entrance
        (90,  (14.2, 4.8, 27.5), (4.5,  3.5, 17.0)),  # Stepping through main entrance into TV Lounge
        (115, (11.2, 5.0, 26.5), (4.3,  3.6, 16.2)),  # TV Lounge media wall & sofa
        (140, (12.5, 5.0, 21.0), (21.5, 3.6, 20.5)),  # Panning into open Convertible Kitchen
        (162, (10.2, 4.9, 17.5), (6.0,  3.0, 10.5)),  # Turning toward Master Bedroom 1 door
        (180, (9.4,  4.9, 13.0), (3.8,  2.2, 9.8)),   # Inside Bedroom 1 looking at bed & lamp
    ]

    scene.frame_start = 1
    scene.frame_end = 180
    scene.render.fps = 24

    for frame, cpos, tpos in keyframes:
        scene.frame_set(frame)
        cam.location = ft_pos(*cpos)
        cam.keyframe_insert(data_path="location", frame=frame)
        target.location = ft_pos(*tpos)
        target.keyframe_insert(data_path="location", frame=frame)

    # Blender 5.x defaults to smooth Bezier interpolation on keyframe_insert; guard legacy fcurves
    for obj in (cam, target):
        if obj.animation_data and obj.animation_data.action and hasattr(obj.animation_data.action, "fcurves"):
            for fcurve in obj.animation_data.action.fcurves:
                for kp in fcurve.keyframe_points:
                    kp.interpolation = 'BEZIER'
                    kp.handle_left_type = 'AUTO_CLAMPED'
                    kp.handle_right_type = 'AUTO_CLAMPED'

    # Output MP4 (H.264) at 1280x720 (Blender 5.x media_type = 'VIDEO')
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.media_type = 'VIDEO'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.filepath = os.path.join(RENDERS_DIR, "walkthrough_5marla.mp4")

    bpy.ops.render.render(animation=True)
    print("Walkthrough video complete:", scene.render.filepath)


if __name__ == "__main__":
    main()
