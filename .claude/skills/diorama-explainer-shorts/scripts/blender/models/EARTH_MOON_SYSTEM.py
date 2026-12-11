import bpy
import math
from ..common import token_mat, create_primitive, add_ink_outline
from . import MOON as MOON_MOD
from . import EARTH as EARTH_MOD


def _build_mini_earth(parent, loc=(0, 0, 0), radius=0.45, bulge=False):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=30, ring_count=20, location=loc)
    eb = bpy.context.active_object
    eb.name = "Sys_EarthBody"
    eb.scale = (0.94 if bulge else 1.0, 1.16 if bulge else 1.0, 1.0)
    eb.parent = parent
    bpy.ops.object.shade_smooth()
    eb.data.materials.append(EARTH_MOD._build_earth_toon_mat())
    add_ink_outline(eb, thickness=0.005)
    return eb


def _build_orbit_ring(parent, name, radius, loc=(0, 0, 0), token="emissive_cyan", tube=0.016):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=radius, minor_radius=min(tube, 0.018),
        major_segments=56, minor_segments=12,
        location=loc, rotation=(0, 0, 0),
    )
    ring = bpy.context.active_object
    ring.name = name
    ring.parent = parent
    ring.data.materials.append(token_mat(token))
    return ring


def _build_orbital_moon(parent, name, radius=0.34, moon_loc=(0, -1.8, 0), face_earth=True):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=moon_loc)
    m_root = bpy.context.active_object
    m_root.name = name
    m_root.parent = parent

    m_reg = token_mat("moon_regolith", rim=0.22)
    m_mare = token_mat("moon_mare", rim=0.12)
    m_red = token_mat("livery_red")
    m_cream = token_mat("anchor_cream_1")

    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=28, ring_count=18, location=(0, 0, 0))
    ms = bpy.context.active_object
    ms.name = f"{name}_Sphere"
    ms.parent = m_root
    bpy.ops.object.shade_smooth()
    ms.data.materials.append(m_reg)
    add_ink_outline(ms, thickness=0.005)

    # Mare spot + Bright RED Earth-facing flag/dot on +Y (if moon at -Y facing origin (0,0))!
    side_y = radius * 0.96 if moon_loc[1] < 0 else -radius * 0.96
    sign_y = 1.0 if moon_loc[1] < 0 else -1.0
    create_primitive(
        f"{name}_NearMare", "sphere", size=1.0,
        location=(0.0, side_y * 0.85, 0.05 * radius),
        scale=(radius * 0.85, radius * 0.35, radius * 0.85),
        parent=m_root, mat=m_mare,
    )
    create_primitive(
        f"{name}_FaceBeacon", "cylinder", size=1.0,
        location=(0.0, side_y + sign_y * 0.02, 0.04 * radius),
        rotation=(math.radians(90), 0, 0),
        scale=(radius * 0.55, radius * 0.55, 0.06),
        parent=m_root, mat=m_red, outline=0.006,
    )
    create_primitive(
        f"{name}_FaceFlag", "cube", size=1.0,
        location=(0.0, side_y + sign_y * 0.16, 0.35 * radius),
        scale=(0.03, radius * 0.55, radius * 0.32),
        parent=m_root, mat=m_cream, outline=0.005,
    )
    return m_root


def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Scaled Earth-Moon Orbital Diorama System with modes:
    - polar: Top-down North Pole view, Moon red flag ALWAYS locks toward Earth during orbit
    - sync_vs_norot: Side-by-side comparison (Sync Lock vs Non-Rotating Moon)
    - far_side_sun: Sun illuminating Moon's far side directly (debunks 'dark side' myth)
    - recession: Tidal ocean bulge ahead of Moon + outward drift arrow (3.8-4 cm/yr)
    - lions_analogy: Center target post + circular floor orbit ring for character walk
    """
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_EARTH_MOON_SYSTEM"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    mode = str(kwargs.get("mode", "polar")).lower()
    m_gold = token_mat("livery_gold")
    m_sun = token_mat("sun_disc")
    m_amber = token_mat("emissive_amber")
    m_cyan = token_mat("emissive_cyan")
    m_red = token_mat("livery_red")
    m_green = token_mat("emissive_green")
    m_slate = token_mat("iss_floor_slate")

    anim_parts = {"mode": mode}

    if mode == "sync_vs_norot":
        # Two stacked orbital systems in 9:16 frame: TOP (+Z=2.15) = Synchronous 1:1, BOT (+Z=0.65) = No Rotation!
        for tag, zc, r_col, is_sync in [("Sync", 2.25, "emissive_green", True), ("NoRot", 0.72, "emissive_red", False)]:
            bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, zc))
            sub = bpy.context.active_object
            sub.name = f"Sys_{tag}"
            sub.parent = root
            _build_mini_earth(sub, loc=(0, 0, 0), radius=0.38)
            _build_orbit_ring(sub, f"Ring_{tag}", radius=1.22, token=r_col, tube=0.025)
            bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
            piv = bpy.context.active_object
            piv.name = f"Pivot_{tag}"
            piv.parent = sub
            moon_o = _build_orbital_moon(piv, f"Moon_{tag}", radius=0.26, moon_loc=(0, -1.22, 0))
            anim_parts[f"pivot_{tag.lower()}"] = piv
            anim_parts[f"moon_{tag.lower()}"] = moon_o
        return {"root": root, "anim_parts": anim_parts}

    if mode == "lions_analogy":
        # Studio cosmic platform + glowing central Earth pedestal + circular walking ring (r=1.65m)
        create_primitive("Analogy_Deck", "cylinder", size=1.0, location=(0, 0, -0.05), scale=(4.6, 4.6, 0.10), parent=root, mat=m_slate)
        _build_orbit_ring(root, "Analogy_TrackRing", radius=1.65, loc=(0, 0, 0.03), token="emissive_amber", tube=0.04)
        create_primitive("Analogy_Pedestal", "cylinder", size=1.0, location=(0, 0, 0.52), scale=(0.30, 0.30, 1.04), parent=root, mat=token_mat("metal_dark"), outline=0.008)
        e = _build_mini_earth(root, loc=(0, 0, 1.38), radius=0.40)
        anim_parts["earth"] = e
        return {"root": root, "anim_parts": anim_parts}

    # Standard Orbital Center at Z = 1.45
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 1.45))
    orb_center = bpy.context.active_object
    orb_center.name = "Sys_OrbitCenter"
    orb_center.parent = root
    # Tilted nicely toward camera (~38 deg, elliptical + 6.7 deg tilt in libration_orbit mode)
    tilt_x = 56 if mode == "polar" else (44 if mode == "libration_orbit" else 38)
    orb_center.rotation_euler = (math.radians(tilt_x), math.radians(6.7 if mode == "libration_orbit" else 0.0), 0.0)

    earth = _build_mini_earth(orb_center, loc=(0, 0, 0), radius=0.58, bulge=(mode == "recession"))
    if mode == "recession":
        # Slight tidal bulge halo offset ~15 deg ahead of Earth-Moon axis + forward gold arrow
        earth.rotation_euler = (0.0, 0.0, math.radians(18))
    orbit_ring = _build_orbit_ring(orb_center, "Sys_OrbitRing", radius=1.95, token="emissive_cyan", tube=0.030)
    if mode == "libration_orbit":
        orbit_ring.scale = (0.86, 1.15, 1.0)  # elliptical orbit visualization!

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    moon_pivot = bpy.context.active_object
    moon_pivot.name = "Sys_MoonPivot"
    moon_pivot.parent = orb_center
    orb_moon = _build_orbital_moon(moon_pivot, "Sys_Moon", radius=0.35, moon_loc=(0, -1.95, 0))

    anim_parts["earth"] = earth
    anim_parts["orbit_pivot"] = moon_pivot
    anim_parts["moon"] = orb_moon

    if mode == "far_side_sun":
        # Glowing Sun positioned right in frame above Earth-Moon line shining onto Moon's far side!
        create_primitive(
            "Sys_SunDisc", "sphere", size=1.0,
            location=(1.55, 1.8, 1.25), scale=(0.78, 0.78, 0.78),
            parent=orb_center, mat=m_sun,
        )
        bpy.ops.object.light_add(type="POINT", location=(1.4, 1.6, 1.2))
        slight = bpy.context.active_object
        slight.name = "Sys_SunPointLight"
        slight.data.energy = 260.0
        slight.data.color = (1.0, 0.94, 0.80)
        slight.parent = orb_center

    if mode == "recession":
        # Outer spiral ring showing outward drift + golden tangential vector cone
        _build_orbit_ring(orb_center, "Sys_OuterOrbitRing", radius=2.32, token="emissive_amber", tube=0.020)
        create_primitive(
            "Sys_RecessionArrow", "cone", size=1.0,
            location=(0.0, -2.14, 0.0), rotation=(math.radians(90), 0, 0),
            scale=(0.24, 0.24, 0.42), parent=moon_pivot, mat=m_gold,
        )

    return {"root": root, "anim_parts": anim_parts}
