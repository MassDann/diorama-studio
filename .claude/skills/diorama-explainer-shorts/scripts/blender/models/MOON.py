import bpy
import math
from mathutils import Vector
from ..common import token_mat, create_primitive, add_ink_outline


def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Stylized 3D Moon diorama asset (<= 3200 tris) with distinct near-side mare, craters,
    Earth-facing flag/red marker, and optional modes: tidal_bulge, far_side_lit, cutaway_heat,
    pie_59, libration, laser_ranging, chaotic_demo.
    """
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_MOON"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    tidal_bulge = bool(kwargs.get("tidal_bulge", False))
    bulge_offset_deg = float(kwargs.get("offset_deg", 0.0))
    far_side_lit = bool(kwargs.get("far_side_lit", False))
    cutaway_heat = bool(kwargs.get("cutaway_heat", False))
    pie_59 = bool(kwargs.get("pie_59", False))
    libration = bool(kwargs.get("libration", False))
    laser_ranging = bool(kwargs.get("laser_ranging", False))
    chaotic_demo = bool(kwargs.get("chaotic_demo", False))
    no_flag = bool(kwargs.get("no_flag", False))

    m_regolith = token_mat("moon_regolith", rim=0.22)
    m_mare = token_mat("moon_mare", rim=0.14)
    m_red = token_mat("livery_red")
    m_cream = token_mat("anchor_cream_1")
    m_gold = token_mat("livery_gold")
    m_amber = token_mat("emissive_amber")
    m_em_red = token_mat("emissive_red")
    m_cyan = token_mat("emissive_cyan")
    m_laser = token_mat("emissive_lunar_laser")
    m_chrome = token_mat("metal_chrome")
    m_dark = token_mat("metal_dark")
    m_sun = token_mat("sun_disc")

    # Tilt holder (6.7 deg axial obliquity when libration=True, else upright/rotated)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 1.35))
    spin_pivot = bpy.context.active_object
    spin_pivot.name = "Moon_SpinPivot"
    spin_pivot.parent = root
    if libration:
        spin_pivot.rotation_euler = (math.radians(6.7), math.radians(4.0), 0.0)
    elif far_side_lit:
        # Rotate far side directly toward -Y camera so bright sunlit highlands are hero!
        spin_pivot.rotation_euler = (0.0, 0.0, math.pi)

    # 1. Core Lunar Sphere (triaxial stretch along Y when tidal_bulge=True)
    stretch_y = 1.24 if tidal_bulge else 1.0
    stretch_x = 0.90 if tidal_bulge else 1.0
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.85, segments=36, ring_count=24, location=(0, 0, 0))
    moon_body = bpy.context.active_object
    moon_body.name = "Moon_Body"
    moon_body.scale = (stretch_x, stretch_y, 0.95 if tidal_bulge else 1.0)
    moon_body.rotation_euler = (0.0, 0.0, math.radians(bulge_offset_deg))
    moon_body.parent = spin_pivot
    bpy.ops.object.shade_smooth()
    moon_body.data.materials.append(m_regolith)
    add_ink_outline(moon_body, thickness=0.006)

    # 2. Near-Side Dark Maria Patches (-Y side faces Earth / camera when rot=0) — tangent-aligned caps (zero Z-fighting)
    near_maria = [
        (-0.28, -0.76, 0.28, 0.23),
        (0.26, -0.77, 0.22, 0.21),
        (-0.16, -0.78, -0.18, 0.17),
        (0.32, -0.72, -0.22, 0.16),
    ]
    for idx_m, (mx, my, mz, mrad) in enumerate(near_maria):
        nrm = Vector((mx, my, mz)).normalized()
        mloc = (nrm.x * 0.775 * stretch_x, nrm.y * 0.775 * stretch_y, nrm.z * 0.775)
        mrot = tuple(nrm.to_track_quat("Z", "Y").to_euler())
        create_primitive(
            f"Moon_Mare_{idx_m}", "sphere", size=1.0,
            location=mloc, rotation=mrot,
            scale=(mrad * 1.9, mrad * 1.9, 0.165),
            parent=moon_body, mat=m_mare,
        )

    # 3. Craters on BOTH Near & Far sides — normal-aligned to hug sphere surface flush!
    crater_locs = [
        (-0.34, 0.74, 0.24, 0.20),
        (0.32, 0.76, -0.22, 0.15),
        (0.08, 0.80, 0.36, 0.12),
        (-0.56, 0.56, -0.28, 0.14),
        (0.58, 0.52, 0.14, 0.17),
        (0.08, -0.72, -0.44, 0.15),
        (0.54, -0.60, 0.15, 0.14),
        (-0.62, -0.52, -0.05, 0.14),
    ]
    for ci, (cx, cy, cz, crad) in enumerate(crater_locs):
        nrm = Vector((cx, cy, cz)).normalized()
        r_seat = 0.842 - crad * 0.06
        cloc = (nrm.x * r_seat * stretch_x, nrm.y * r_seat * stretch_y, nrm.z * r_seat)
        crot = tuple(nrm.to_track_quat("Z", "Y").to_euler())
        bpy.ops.mesh.primitive_torus_add(
            major_radius=crad, minor_radius=crad * 0.18,
            major_segments=28, minor_segments=10,
            location=cloc, rotation=crot,
        )
        cr = bpy.context.active_object
        cr.name = f"Moon_Crater_{ci}"
        cr.parent = moon_body
        cr.data.materials.append(m_mare if not far_side_lit else m_cream)
        bpy.ops.object.shade_smooth()

    # 4. Near-Side Beacon + Red Flag (points toward Earth/camera on -Y face so locking is crystal clear!)
    if not no_flag:
        flag_y = -0.86 * stretch_y
        create_primitive(
            "Moon_BeaconDot", "cylinder", size=1.0,
            location=(0.0, flag_y, 0.06), rotation=(math.radians(90), 0, 0),
            scale=(0.24, 0.24, 0.08), parent=moon_body, mat=m_red, outline=0.008,
        )
        create_primitive(
            "Moon_FlagPole", "cylinder", size=1.0,
            location=(0.0, flag_y - 0.12, 0.12), rotation=(math.radians(78), 0, 0),
            scale=(0.032, 0.032, 0.34), parent=moon_body, mat=m_chrome,
        )
        create_primitive(
            "Moon_FlagBanner", "cube", size=1.0,
            location=(0.11, flag_y - 0.22, 0.16), rotation=(0, 0, 0),
            scale=(0.22, 0.03, 0.14), parent=moon_body, mat=m_red, outline=0.005,
        )

    anim_parts = {"moon": spin_pivot}

    # 5. Optional Sub-Mode Features
    if tidal_bulge:
        # Equatorial tidal distortion ring + pull indicator arrows
        bpy.ops.mesh.primitive_torus_add(
            major_radius=1.02, minor_radius=0.035,
            major_segments=28, minor_segments=8,
            location=(0, 0, 0), rotation=(0, 0, math.radians(bulge_offset_deg)),
        )
        t_ring = bpy.context.active_object
        t_ring.name = "Moon_TidalBulgeRing"
        t_ring.scale = (0.86, 1.18, 1.0)
        t_ring.parent = spin_pivot
        t_ring.data.materials.append(m_amber)
        anim_parts["pulse"] = t_ring

    if cutaway_heat:
        # Exposed hot glowing mantle core showing friction heat dissipation
        heat_core = create_primitive(
            "Moon_HeatCore", "sphere", size=1.0,
            location=(0.35, -0.58, 0.12), scale=(0.56, 0.56, 0.56),
            parent=moon_body, mat=m_em_red,
        )
        heat_halo = create_primitive(
            "Moon_HeatMantle", "sphere", size=1.0,
            location=(0.35, -0.58, 0.12), scale=(0.72, 0.72, 0.72),
            parent=moon_body, mat=m_amber,
        )
        anim_parts["pulse"] = heat_core
        anim_parts["heat_halo"] = heat_halo

    if pie_59:
        # 59% visible band ring (gold) vs 41% hidden cap ring
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.92, minor_radius=0.032,
            major_segments=32, minor_segments=8,
            location=(0.0, 0.16, 0.0), rotation=(math.radians(90), 0, 0),
        )
        pie_ring = bpy.context.active_object
        pie_ring.name = "Moon_59PctBoundary"
        pie_ring.parent = spin_pivot
        pie_ring.data.materials.append(m_gold)
        # Highlighted libration fringe crescent arcs on E/W/N/S
        create_primitive(
            "Moon_FringeEast", "torus", size=0.92,
            location=(0.06, -0.02, 0.0), rotation=(0, math.radians(90), 0),
            scale=(1.0, 1.0, 0.35), parent=spin_pivot, mat=m_cyan,
        )
        anim_parts["pulse"] = pie_ring

    if libration:
        # Visible tilted axis rod showing ~6.7 degree obliquity
        create_primitive(
            "Moon_AxisRod", "cylinder", size=1.0,
            location=(0, 0, 0), scale=(0.035, 0.035, 2.25),
            parent=spin_pivot, mat=m_gold,
        )
        anim_parts["libration"] = spin_pivot

    if laser_ranging:
        # Corner-cube Apollo retroreflector pad + glowing green laser beam pulsing from bottom-front
        create_primitive(
            "Moon_RetroReflector", "cube", size=1.0,
            location=(0.0, -0.88, -0.05), scale=(0.24, 0.08, 0.18),
            parent=moon_body, mat=m_chrome, outline=0.006,
        )
        laser_beam = create_primitive(
            "Moon_LaserBeam", "cylinder", size=1.0,
            location=(0.0, -2.05, -0.45), rotation=(math.radians(74), 0, 0),
            scale=(0.045, 0.045, 2.45), parent=spin_pivot, mat=m_laser,
        )
        anim_parts["laser"] = laser_beam

    if far_side_lit:
        # Bright miniature directional Sun disc placed cleanly top-right behind Moon (never occluding guide!)
        create_primitive(
            "Moon_FarSunDisc", "sphere", size=1.0,
            location=(1.35, 1.5, 2.35), scale=(0.48, 0.48, 0.48),
            parent=root, mat=m_sun,
        )

    if chaotic_demo:
        # Smaller potato-shaped moonlet representing chaotic small moons (Nix/Hydra) clearly visible top-left of Moon!
        chaos_m = create_primitive(
            "Moon_ChaoticMoonlet", "sphere", size=1.0,
            location=(-0.78, -0.52, 2.32), scale=(0.44, 0.28, 0.24),
            parent=root, mat=m_gold, outline=0.010,
        )
        anim_parts["chaos"] = chaos_m

    return {"root": root, "anim_parts": anim_parts}
