import bpy
import math
from .common import get_style_bible

ALLOWED_LENSES = (28, 35, 50, 85)

CAMERA_PRESETS = {
    "wide_high_angle": {
        "pos_start": (0.0, -8.5, 4.2),
        "pos_end":   (0.0, -7.2, 3.6),
        "target":    (0.0, 0.5, 0.9),
        "lens_mm": 28,
    },
    "ground_closeup": {
        "pos_start": (-1.4, -3.2, 1.3),
        "pos_end":   (-1.1, -2.7, 1.2),
        "target":    (0.0, 0.2, 0.8),
        "lens_mm": 50,
    },
    "over_shoulder": {
        "pos_start": (1.0, -2.5, 1.55),
        "pos_end":   (0.85, -2.1, 1.48),
        "target":    (0.0, 0.4, 1.15),
        "lens_mm": 35,
    },
    "dolly_in": {
        "pos_start": (0.0, -5.2, 1.9),
        "pos_end":   (0.0, -4.0, 1.6),
        "target":    (0.0, 0.2, 1.0),
        "lens_mm": 35,
    },
    "orbit": {
        "pos_start": (-3.5, -6.5, 3.0),
        "pos_end":   (2.5, -6.8, 3.2),
        "target":    (0.0, 0.0, 1.0),
        "lens_mm": 35,
    },
    "pan": {
        "pos_start": (-2.8, -6.2, 2.4),
        "pos_end":   (2.8, -6.2, 2.4),
        "target":    (0.0, 0.2, 1.0),
        "lens_mm": 35,
    },
    "reaction_face": {
        "pos_start": (0.35, -2.0, 1.42),
        "pos_end":   (0.25, -1.75, 1.42),
        "target":    (0.0, 0.0, 1.32),
        "lens_mm": 50,
    },
    "insert_macro": {
        "pos_start": (0.0, -1.5, 1.15),
        "pos_end":   (0.0, -1.25, 1.12),
        "target":    (0.0, 0.0, 1.05),
        "lens_mm": 85,
    },
    "cockpit_pov": {
        "pos_start": (0.0, -1.85, 1.70),
        "pos_end":   (0.0, -1.40, 1.58),
        "target":    (0.0, 1.10, 0.90),
        "lens_mm": 28,
    },
}

def snap_allowed_lens(lens_mm):
    bible = get_style_bible()
    allowed = bible["render"]["allowed_lenses_mm"]
    val = int(round(float(lens_mm)))
    if val in allowed:
        return val
    return min(allowed, key=lambda x: abs(x - val))

def setup_camera(
    preset="wide_high_angle",
    start_frame=1,
    end_frame=90,
    custom_pos=None,
    custom_target=None,
    lens_mm=None,
    shake_frame=None,
    shake_amp=0.045,
):
    """Setup camera with bezier easing, true curved orbit, optional DoF & beat micro-shake."""
    cfg = CAMERA_PRESETS.get(preset, CAMERA_PRESETS["wide_high_angle"])

    pos_start = tuple(custom_pos[0]) if custom_pos else cfg["pos_start"]
    pos_end = tuple(custom_pos[1]) if custom_pos else cfg["pos_end"]
    target_pos = tuple(custom_target) if custom_target else cfg["target"]
    chosen_lens = snap_allowed_lens(lens_mm if lens_mm is not None else cfg.get("lens_mm", 35))

    bpy.ops.object.camera_add(location=pos_start)
    cam = bpy.context.active_object
    cam.name = "Main_Camera"
    cam.data.lens_unit = "MILLIMETERS"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 36.0
    cam.data.lens = float(chosen_lens)
    cam.data.clip_start = 0.05
    cam.data.clip_end = 1000.0
    bpy.context.scene.camera = cam

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target_pos)
    target = bpy.context.active_object
    target.name = "Camera_Target"

    # Cinematic miniature Depth of Field on closeups / macro lenses
    if preset in ("insert_macro", "ground_closeup", "reaction_face") or chosen_lens >= 50:
        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = target
        cam.data.dof.aperture_fstop = 2.8 if chosen_lens >= 50 else 4.0

    tt = cam.constraints.new(type="TRACK_TO")
    tt.target = target
    tt.track_axis = "TRACK_NEGATIVE_Z"
    tt.up_axis = "UP_Y"

    # Curved orbital arc or smooth ease-in-out dolly + subtle living float drift
    n_span = max(1, end_frame - start_frame)
    cam.location = pos_start
    cam.keyframe_insert(data_path="location", frame=start_frame)

    if preset == "orbit" and n_span >= 24:
        # Interpolate polar angle + radius around target so orbit follows a smooth arc
        dx0, dy0 = pos_start[0] - target_pos[0], pos_start[1] - target_pos[1]
        dx1, dy1 = pos_end[0] - target_pos[0], pos_end[1] - target_pos[1]
        r0, r1 = math.hypot(dx0, dy0), math.hypot(dx1, dy1)
        a0, a1 = math.atan2(dy0, dx0), math.atan2(dy1, dx1)
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        if abs(da) < 0.25:
            da = 0.55 if a1 >= a0 else -0.55
        for step_u in (0.33, 0.67):
            f_mid = int(round(start_frame + step_u * n_span))
            r_mid = r0 + (r1 - r0) * step_u
            a_mid = a0 + da * step_u
            z_mid = pos_start[2] + (pos_end[2] - pos_start[2]) * step_u + 0.08 * math.sin(math.pi * step_u)
            cam.location = (target_pos[0] + r_mid * math.cos(a_mid), target_pos[1] + r_mid * math.sin(a_mid), z_mid)
            cam.keyframe_insert(data_path="location", frame=f_mid)
    elif n_span >= 30:
        f_mid = start_frame + n_span // 2
        cam.location = (
            (pos_start[0] + pos_end[0]) * 0.5,
            (pos_start[1] + pos_end[1]) * 0.5,
            (pos_start[2] + pos_end[2]) * 0.5 + 0.035,
        )
        cam.keyframe_insert(data_path="location", frame=f_mid)

    cam.location = pos_end
    cam.keyframe_insert(data_path="location", frame=end_frame)

    # Subtle target breathing motion + optional beat micro-shake (handheld impact realism)
    target.location = target_pos
    target.keyframe_insert(data_path="location", frame=start_frame)
    if shake_frame and start_frame + 2 <= shake_frame <= end_frame - 6:
        sf = int(shake_frame)
        target.location = target_pos
        target.keyframe_insert(data_path="location", frame=sf - 1)
        for k, (sx, sz) in enumerate([(1.0, 0.8), (-0.85, -0.7), (0.55, 0.45), (-0.25, -0.2), (0.0, 0.0)]):
            target.location = (target_pos[0] + sx * shake_amp, target_pos[1], target_pos[2] + sz * shake_amp)
            target.keyframe_insert(data_path="location", frame=sf + k * 2)
    target.location = (target_pos[0] + 0.015, target_pos[1], target_pos[2] + 0.01)
    target.keyframe_insert(data_path="location", frame=end_frame)

    for obj in (cam, target):
        if obj.animation_data and obj.animation_data.action:
            for fcurve in obj.animation_data.action.fcurves:
                for kf in fcurve.keyframe_points:
                    kf.interpolation = "BEZIER"
                    kf.easing = "EASE_IN_OUT"

    return cam
