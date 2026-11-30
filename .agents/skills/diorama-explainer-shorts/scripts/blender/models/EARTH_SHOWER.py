import bpy
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Earth bathroom shower stall (1.4m x 1.4m x 2.3m) with showerhead & falling droplet stream."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_EARTH_SHOWER"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_tile = token_mat("tile_warm")
    m_grout = token_mat("tile_grout")
    m_tray = token_mat("aircraft_white")
    m_chrome = token_mat("metal_chrome")
    m_dark = token_mat("metal_dark")
    m_glass = token_mat("glass_clear", alpha=0.22, rim=0.25)
    m_water = token_mat("water_blue")
    m_bright = token_mat("water_bright")
    m_teal = token_mat("towel_teal")
    m_warm = token_mat("emissive_warm")

    # 1. Drain Tray Base (1.4m x 1.4m x 0.14m) + Floor Puddle Ripple
    create_primitive("Shower_Tray", "cube", size=1.0, location=(0.0, 0.0, 0.07), scale=(1.4, 1.4, 0.14), parent=root, mat=m_tray, bevel=0.02)
    create_primitive("Shower_Drain", "cylinder", size=1.0, location=(0.0, 0.0, 0.145), scale=(0.18, 0.18, 0.015), parent=root, mat=m_chrome)
    create_primitive("Shower_Puddle", "cylinder", size=1.0, location=(0.0, 0.0, 0.142), scale=(0.68, 0.68, 0.01), parent=root, mat=m_water)

    # 2. Back (+Y) and Left (-X) Ceramic Tile Walls (h = 2.3m) with wainscoting accent trim
    create_primitive("Shower_BackWall", "cube", size=1.0, location=(0.0, 0.65, 1.15), scale=(1.4, 0.10, 2.30), parent=root, mat=m_tile)
    create_primitive("Shower_SideWall", "cube", size=1.0, location=(-0.65, 0.0, 1.15), scale=(0.10, 1.4, 2.30), parent=root, mat=m_tile)
    create_primitive("Shower_AccentB", "cube", size=1.0, location=(0.0, 0.592, 1.12), scale=(1.36, 0.018, 0.10), parent=root, mat=m_teal)
    create_primitive("Shower_AccentL", "cube", size=1.0, location=(-0.592, 0.0, 1.12), scale=(0.018, 1.36, 0.10), parent=root, mat=m_teal)
    for gz in [0.45, 0.90, 1.40, 1.82]:
        create_primitive(f"Grout_B_{gz}", "cube", size=1.0, location=(0.0, 0.595, gz), scale=(1.36, 0.015, 0.02), parent=root, mat=m_grout)
        create_primitive(f"Grout_L_{gz}", "cube", size=1.0, location=(-0.595, 0.0, gz), scale=(0.015, 1.36, 0.02), parent=root, mat=m_grout)

    # Corner Chrome Soap Caddy + Warm Bathroom Sconce Light
    create_primitive("Shower_Caddy", "cube", size=1.0, location=(-0.48, 0.45, 1.05), scale=(0.24, 0.16, 0.03), parent=root, mat=m_chrome)
    create_primitive("Shower_Shampoo", "cylinder", size=1.0, location=(-0.48, 0.45, 1.16), scale=(0.07, 0.07, 0.18), parent=root, mat=m_teal)
    create_primitive("Shower_Sconce", "sphere", size=1.0, location=(-0.38, 0.56, 2.08), scale=(0.18, 0.12, 0.12), parent=root, mat=m_warm)

    # 3. Glass Side Partition (+X)
    create_primitive("Shower_GlassFrame", "cube", size=1.0, location=(0.66, 0.0, 1.15), scale=(0.04, 1.36, 2.15), parent=root, mat=m_glass)
    create_primitive("Shower_FrameTop", "cube", size=1.0, location=(0.66, 0.0, 2.23), scale=(0.06, 1.40, 0.05), parent=root, mat=m_dark)

    # 4. Chrome Shower Riser, Faucet Valve & Overhead Rain Showerhead
    create_primitive("Shower_Riser", "cylinder", size=1.0, location=(0.0, 0.54, 1.50), scale=(0.045, 0.045, 1.20), parent=root, mat=m_chrome)
    create_primitive("Shower_Arm", "cylinder", size=1.0, location=(0.0, 0.34, 2.08), rotation=(1.5708, 0, 0), scale=(0.042, 0.042, 0.44), parent=root, mat=m_chrome)
    create_primitive("Shower_Head", "cone", size=1.0, location=(0.0, 0.14, 1.98), rotation=(0.35, 0, 0), scale=(0.28, 0.28, 0.10), parent=root, mat=m_chrome)
    create_primitive("Shower_Valve", "cylinder", size=1.0, location=(0.0, 0.55, 1.02), rotation=(1.5708, 0, 0), scale=(0.12, 0.12, 0.08), parent=root, mat=m_chrome)
    create_primitive("Shower_Lever", "cube", size=1.0, location=(0.08, 0.50, 1.02), rotation=(0, 0, 0.4), scale=(0.14, 0.025, 0.025), parent=root, mat=m_chrome)

    # 5. Falling Water Droplet Stream (animatable child group!)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    stream_grp = bpy.context.active_object
    stream_grp.name = "Shower_WaterStream"
    stream_grp.parent = root
    for i in range(14):
        dx = -0.09 + (i % 4) * 0.06
        dy = 0.04 + ((i // 4) % 3) * 0.06
        dz = 0.30 + (i * 0.12) % 1.55
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.5, location=(dx, dy, dz))
        d_obj = bpy.context.active_object
        d_obj.name = f"Drop_{i:02d}"
        d_obj.scale = (0.028, 0.028, 0.085)
        d_obj.parent = stream_grp
        d_obj.data.materials.append(m_bright if i % 2 == 0 else m_water)
        bpy.ops.object.shade_smooth()

    return {"root": root, "anim_parts": {"stream": stream_grp}}
