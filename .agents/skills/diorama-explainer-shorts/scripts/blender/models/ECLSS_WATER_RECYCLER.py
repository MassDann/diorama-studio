import bpy
import math
from ..common import token_mat, create_primitive

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """ISS ECLSS Water Recovery System ISPR Rack (1.05m W x 0.86m D x 2.00m H, <=8k tris)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_ECLSS_WATER_RECYCLER"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    m_teal = token_mat("iss_rack_teal")
    m_hull = token_mat("metal_hull")
    m_chrome = token_mat("metal_chrome")
    m_dark = token_mat("metal_dark")
    m_gold = token_mat("livery_gold")
    m_water = token_mat("water_bright")
    m_cyan = token_mat("emissive_cyan")
    m_green = token_mat("emissive_green")

    # 1. Standard ISPR Outer Rack Frame (1.05m x 0.86m x 2.00m, origin at z=0) + Frame Rails
    create_primitive("WRS_Chassis", "cube", size=1.0, location=(0.0, -0.04, 1.00), scale=(1.05, 0.78, 2.00), parent=root, mat=m_teal, bevel=0.025)
    create_primitive("WRS_TopHeader", "cube", size=1.0, location=(0.0, 0.34, 1.92), scale=(1.02, 0.14, 0.12), parent=root, mat=m_hull)
    create_primitive("WRS_Recess", "cube", size=1.0, location=(0.0, 0.31, 0.98), scale=(0.90, 0.14, 1.66), parent=root, mat=m_dark)

    # 2. UPA Vacuum Distillation Centrifuge Drum + Ribbed Collar + Copper Feed Pipe (Bottom-Left)
    create_primitive("WRS_UPADrum", "cylinder", size=1.0, location=(-0.22, 0.34, 0.58), scale=(0.34, 0.34, 0.60), parent=root, mat=m_chrome)
    create_primitive("WRS_UPACollar", "cylinder", size=1.0, location=(-0.22, 0.34, 0.85), scale=(0.37, 0.37, 0.05), parent=root, mat=m_gold)
    create_primitive("WRS_TransferPipe", "cylinder", size=1.0, location=(-0.10, 0.40, 1.06), rotation=(0.0, 1.15, 0.0), scale=(0.042, 0.042, 0.34), parent=root, mat=m_gold)

    # 3. WPA Multi-Stage Filtration Columns (Bottom-Right)
    for ix, fx in enumerate([0.12, 0.30]):
        create_primitive(f"WRS_Filter_{ix}", "cylinder", size=1.0, location=(fx, 0.34, 0.62), scale=(0.14, 0.14, 0.68), parent=root, mat=m_hull)
        create_primitive(f"WRS_Pipe_{ix}", "cylinder", size=1.0, location=(fx, 0.34, 1.02), scale=(0.05, 0.05, 0.24), parent=root, mat=m_gold)
        create_primitive(f"WRS_Collar_{ix}", "cylinder", size=1.0, location=(fx, 0.34, 0.88), scale=(0.16, 0.16, 0.04), parent=root, mat=m_gold)

    # 4. Illuminated Sight-Glass Pure Water Tank + Gold Valve (Center)
    create_primitive("WRS_SightFrame", "cylinder", size=1.0, location=(-0.02, 0.39, 1.38), scale=(0.16, 0.16, 0.46), parent=root, mat=m_hull)
    fluid = create_primitive("WRS_PureWater", "cylinder", size=1.0, location=(-0.02, 0.42, 1.38), scale=(0.11, 0.11, 0.42), parent=root, mat=m_water)
    create_primitive("WRS_TankValve", "cylinder", size=1.0, location=(-0.02, 0.42, 1.14), scale=(0.17, 0.17, 0.05), parent=root, mat=m_gold)

    # 5. Dehumidifier Air Suction Vent Grille + Spinning Impeller Fan (Top-Right)
    create_primitive("WRS_VentHousing", "cylinder", size=1.0, location=(0.24, 0.36, 1.54), rotation=(1.5708, 0, 0), scale=(0.34, 0.34, 0.12), parent=root, mat=m_dark)
    create_primitive("WRS_VentBezel", "torus", size=0.17, location=(0.24, 0.41, 1.54), rotation=(1.5708, 0, 0), scale=(1.0, 1.0, 0.25), parent=root, mat=m_gold)
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.24, 0.42, 1.54))
    fan_pivot = bpy.context.active_object
    fan_pivot.name = "WRS_FanImpeller"
    fan_pivot.parent = root
    for bi in range(4):
        create_primitive(f"FanBlade_{bi}", "cube", size=1.0, location=(0.0, 0.0, 0.0), rotation=(0.0, bi * (math.pi / 4.0), 0.25), scale=(0.27, 0.016, 0.048), parent=fan_pivot, mat=m_chrome)

    # 6. Telemetry Display Panel ("98%" Monitor, Top-Left)
    create_primitive("WRS_Monitor", "cube", size=1.0, location=(-0.25, 0.38, 1.56), scale=(0.32, 0.05, 0.26), parent=root, mat=m_cyan)
    create_primitive("WRS_StatusOK", "cube", size=1.0, location=(-0.25, 0.38, 1.34), scale=(0.28, 0.05, 0.08), parent=root, mat=m_green)
    for li in range(3):
        create_primitive(f"WRS_LED_{li}", "cube", size=1.0, location=(-0.33 + li * 0.08, 0.39, 1.24), scale=(0.05, 0.04, 0.04), parent=root, mat=m_green if li < 2 else m_cyan)

    return {"root": root, "anim_parts": {"fan": fan_pivot, "fluid": fluid}}
