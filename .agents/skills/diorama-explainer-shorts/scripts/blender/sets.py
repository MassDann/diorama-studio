import bpy
import math
from .common import make_mat, create_primitive

def build_set(set_name="airfield", palette="day"):
    # Root for the set
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0,0,0))
    root = bpy.context.active_object
    root.name = f"Set_{set_name}"

    # Materials
    asphalt_mat = make_mat("Set_Asphalt", color=(0.18, 0.18, 0.20), roughness=0.9)
    paint_mat   = make_mat("Set_PaintWhite", color=(0.95, 0.95, 0.95), roughness=0.6)
    grass_mat   = make_mat("Set_Grass", color=(0.28, 0.42, 0.22) if palette != "dusk" else (0.45, 0.35, 0.20), roughness=0.9)
    hangar_mat  = make_mat("Set_Hangar", color=(0.55, 0.58, 0.62), roughness=0.6)
    concrete_mat = make_mat("Set_Concrete", color=(0.42, 0.44, 0.46), roughness=0.8)
    screen_mat  = make_mat("Set_ScreenLarge", color=(0.02, 0.15, 0.25), emissive=(0.1, 0.5, 0.7), emissive_strength=4.0)
    glass_mat   = make_mat("Set_Glass", color=(0.8, 0.9, 1.0), roughness=0.1, transmission=0.85)

    if set_name in ["airfield", "street"]:
        # Ground Grass Plate
        create_primitive("Grass_Ground", "plane", size=60.0, location=(0, 0, -0.01), parent=root, mat=grass_mat)
        
        # Asphalt Runway
        create_primitive("Runway_Asphalt", "plane", size=1.0, location=(0, 0, 0.0), scale=(12.0, 50.0, 1.0), parent=root, mat=asphalt_mat)

        # White Center Dashes
        for y in range(-20, 22, 6):
            create_primitive(f"Dash_{y}", "plane", size=1.0, location=(0, y, 0.01), scale=(0.4, 2.5, 1.0), parent=root, mat=paint_mat)

        # Low-poly Hangar (Background left)
        hangar = create_primitive("Hangar_Body", "cube", size=1.0, location=(-14.0, 6.0, 3.5), scale=(12.0, 16.0, 7.0), parent=root, mat=hangar_mat)
        # Hangar curved roof
        create_primitive("Hangar_Roof", "cylinder", size=16.0, location=(-14.0, 6.0, 7.0), rotation=(1.57, 0, 0), scale=(6.0, 6.0, 16.0), parent=root, mat=hangar_mat)

        # ATC Control Tower (Background right)
        create_primitive("Tower_Base", "cylinder", size=1.0, location=(14.0, 10.0, 6.0), scale=(3.5, 3.5, 12.0), parent=root, mat=concrete_mat)
        create_primitive("Tower_Cab", "cylinder", size=1.0, location=(14.0, 10.0, 12.5), scale=(4.8, 4.8, 2.2), parent=root, mat=glass_mat)

    elif set_name == "cockpit":
        dash_mat = make_mat("Cockpit_Dash", color=(0.12, 0.14, 0.18), roughness=0.8)
        dial_glow = make_mat("Cockpit_Dials", color=(0.1, 0.85, 0.45), emissive=(0.2, 0.95, 0.5), emissive_strength=4.5)
        blue_glow = make_mat("Cockpit_PFD", color=(0.1, 0.5, 0.95), emissive=(0.1, 0.6, 1.0), emissive_strength=4.5)
        runway_mat = make_mat("Cockpit_Runway", color=(0.20, 0.22, 0.25), roughness=0.9)

        # Runway ground visible through windshield
        create_primitive("Outside_Runway", "plane", size=80.0, location=(0, 30.0, -0.5), parent=root, mat=runway_mat)
        for y in range(10, 50, 8):
            create_primitive(f"Outside_Line_{y}", "plane", size=1.0, location=(0, y, -0.49), scale=(0.5, 3.0, 1.0), parent=root, mat=paint_mat)

        # Cockpit Floor
        create_primitive("Cockpit_Floor", "plane", size=6.0, location=(0, 0, 0), parent=root, mat=dash_mat)
        
        # Dashboard console table
        dash = create_primitive("Dashboard", "cube", size=1.0, location=(0, 0.9, 0.75), scale=(3.4, 0.9, 0.7), parent=root, mat=dash_mat)
        
        # Glareshield overhang
        create_primitive("Glareshield", "cube", size=1.0, location=(0, 0.95, 1.12), scale=(3.4, 0.4, 0.08), parent=root, mat=dash_mat)

        # Dual glowing flight instrument screens (PFD & ND)
        create_primitive("Screen_PFD", "plane", size=0.45, location=(-0.55, 0.88, 0.95), rotation=(0.35, 0, 0), scale=(1.2, 0.85, 1.0), parent=root, mat=blue_glow)
        create_primitive("Screen_ND", "plane", size=0.45, location=(-0.05, 0.88, 0.95), rotation=(0.35, 0, 0), scale=(1.2, 0.85, 1.0), parent=root, mat=dial_glow)
        create_primitive("Screen_EICAS", "plane", size=0.45, location=(0.45, 0.88, 0.95), rotation=(0.35, 0, 0), scale=(1.2, 0.85, 1.0), parent=root, mat=dial_glow)

        # Control Yoke (steering column)
        create_primitive("Yoke_Column", "cylinder", size=0.6, location=(-0.55, 0.35, 0.75), rotation=(0.3, 0, 0), scale=(0.08, 0.08, 0.6), parent=root, mat=dash_mat)
        create_primitive("Yoke_Handle", "cube", size=0.35, location=(-0.55, 0.42, 0.98), scale=(0.35, 0.06, 0.12), parent=root, mat=dash_mat)

        # Pilot Seats
        for sx in [-0.55, 0.55]:
            create_primitive(f"Seat_{sx}", "cube", size=0.6, location=(sx, -0.15, 0.55), scale=(0.7, 0.7, 0.9), parent=root, mat=dash_mat)

        # Windshield frame posts (Side Pillars only, no center obstruction)
        create_primitive("Windshield_L", "cube", size=1.0, location=(-1.8, 1.2, 1.7), rotation=(0, 0.35, 0), scale=(0.08, 0.08, 1.2), parent=root, mat=dash_mat)
        create_primitive("Windshield_R", "cube", size=1.0, location=(1.8, 1.2, 1.7), rotation=(0, -0.35, 0), scale=(0.08, 0.08, 1.2), parent=root, mat=dash_mat)

    elif set_name == "hangar":
        # Industrial Aircraft Maintenance Hangar
        concrete_floor = make_mat("Hangar_Concrete", color=(0.38, 0.40, 0.42), roughness=0.7)
        wall_metal     = make_mat("Hangar_MetalWall", color=(0.48, 0.52, 0.56), roughness=0.6, metallic=0.4)
        girder_mat     = make_mat("Hangar_Girder", color=(0.75, 0.35, 0.15), roughness=0.5) # Industrial orange/red
        strip_glow     = make_mat("Hangar_LampGlow", color=(1.0, 0.9, 0.8), emissive=(1.0, 0.85, 0.6), emissive_strength=5.0)

        # Floor
        create_primitive("Hangar_Floor", "plane", size=40.0, location=(0, 0, 0), parent=root, mat=concrete_floor)
        
        # Yellow safety zone lines on floor
        for x in [-3.0, 3.0]:
            create_primitive(f"Safety_Line_{x}", "plane", size=1.0, location=(x, 0, 0.005), scale=(0.2, 25.0, 1.0), parent=root, mat=make_mat("Safety_Yellow", color=(0.9, 0.75, 0.1), roughness=0.5))

        # Back industrial wall
        create_primitive("Hangar_BackWall", "cube", size=1.0, location=(0, 6.0, 4.0), scale=(28.0, 0.6, 8.0), parent=root, mat=wall_metal)

        # Steel I-Beam columns
        for px in [-6.0, -2.0, 2.0, 6.0]:
            create_primitive(f"Hangar_Beam_{px}", "cube", size=1.0, location=(px, 5.8, 4.0), scale=(0.6, 0.8, 8.0), parent=root, mat=girder_mat)

        # Maintenance Workbench with tool racks
        bench_mat = make_mat("Hangar_Workbench", color=(0.25, 0.28, 0.32), roughness=0.6)
        create_primitive("Tool_Bench", "cube", size=1.0, location=(3.2, 2.5, 0.5), scale=(2.2, 1.0, 1.0), parent=root, mat=bench_mat)
        # Diagnostic display on bench
        create_primitive("Bench_Screen", "cube", size=0.6, location=(3.2, 2.4, 1.2), rotation=(0.2, 0, 0), scale=(1.2, 0.1, 0.6), parent=root, mat=screen_mat)

        # Overhead industrial light fixture
        create_primitive("Ceiling_LampFixture", "cylinder", size=1.2, location=(0, 0, 4.2), scale=(1.2, 0.6, 0.2), parent=root, mat=wall_metal)
        create_primitive("Ceiling_LampBulb", "cylinder", size=0.9, location=(0, 0, 4.1), scale=(0.9, 0.5, 0.05), parent=root, mat=strip_glow)

    elif set_name in ["sky", "clouds"]:
        # Flight Sky with procedural clouds
        sky_blue = make_mat("Sky_Atmosphere", color=(0.45, 0.65, 0.88), roughness=0.9)
        cloud_mat = make_mat("Sky_Cloud", color=(0.96, 0.96, 0.98), roughness=0.85)

        # Horizon / Lower cloud deck
        create_primitive("Cloud_Deck", "plane", size=80.0, location=(0, 0, -2.0), parent=root, mat=cloud_mat)

        # Low-poly fluffy cloud puffs
        puff_coords = [(-8, 6, -1.0), (-3, 12, -0.5), (4, 8, -1.2), (9, 14, -0.8), (0, 18, -1.5)]
        for i, (cx, cy, cz) in enumerate(puff_coords):
            create_primitive(f"Cloud_Puff_{i}", "sphere", size=3.5, location=(cx, cy, cz), scale=(1.8, 1.2, 0.6), parent=root, mat=cloud_mat)

    elif set_name == "launchpad":
        pad_mat = make_mat("Launch_Pad", color=(0.28, 0.30, 0.34), roughness=0.8)
        gantry_mat = make_mat("Gantry_Red", color=(0.75, 0.22, 0.18), roughness=0.5)

        # Ground base
        create_primitive("Launch_Base", "cube", size=1.0, location=(0, 0, 0.5), scale=(14.0, 14.0, 1.0), parent=root, mat=pad_mat)

        # Lattice Gantry Tower
        tower = create_primitive("Gantry_Tower", "cube", size=1.0, location=(4.2, 0, 8.0), scale=(2.2, 2.2, 16.0), parent=root, mat=gantry_mat)

        # Service Arms
        create_primitive("Service_Arm1", "cube", size=1.0, location=(2.2, 0, 6.0), scale=(3.0, 0.6, 0.6), parent=tower, mat=gantry_mat)
        create_primitive("Service_Arm2", "cube", size=1.0, location=(2.2, 0, 12.0), scale=(3.0, 0.6, 0.6), parent=tower, mat=gantry_mat)

    elif set_name in ["mission_control", "hq"]:
        hall_mat = make_mat("Hall_Wall", color=(0.14, 0.16, 0.20), roughness=0.7)

        # Stepped floor levels
        create_primitive("Tier_1", "cube", size=1.0, location=(0, -2.0, 0.2), scale=(14.0, 3.5, 0.4), parent=root, mat=hall_mat)
        create_primitive("Tier_2", "cube", size=1.0, location=(0, 1.5, 0.6), scale=(14.0, 3.5, 0.8), parent=root, mat=hall_mat)

        # Huge Projection Wall Display
        create_primitive("Front_Wall", "cube", size=1.0, location=(0, 6.0, 4.0), scale=(16.0, 0.5, 8.0), parent=root, mat=hall_mat)
        screen = create_primitive("Big_Map_Screen", "plane", size=1.0, location=(0, 5.7, 4.5), rotation=(1.57, 0, 0), scale=(12.0, 5.5, 1.0), parent=root, mat=screen_mat)

    elif set_name in ["space", "orbit"]:
        # Deep space field
        earth_mat = make_mat("Earth_Sphere", color=(0.15, 0.45, 0.85), roughness=0.6)
        moon_mat  = make_mat("Moon_Sphere", color=(0.75, 0.76, 0.78), roughness=0.9)
        star_mat  = make_mat("Star_Emissive", color=(1.0, 1.0, 1.0), emissive=(1.0, 1.0, 1.0), emissive_strength=6.0)

        # Earth sphere in background
        earth = create_primitive("Earth_Planet", "sphere", size=10.0, location=(-12.0, 20.0, -2.0), parent=root, mat=earth_mat)

        # Deterministic star points
        for i in range(40):
            sx = -25.0 + (i * 73 % 50)
            sy = 15.0 + (i * 37 % 25)
            sz = -10.0 + (i * 91 % 30)
            create_primitive(f"Star_{i}", "sphere", size=0.15, location=(sx, sy, sz), parent=root, mat=star_mat)

    elif set_name == "cabin":
        wall_mat = make_mat("Cabin_Wall", color=(0.82, 0.84, 0.88), roughness=0.5)
        # Curved interior walls
        create_primitive("Cabin_Back", "cylinder", size=1.0, location=(0, 2.5, 2.0), scale=(6.0, 1.5, 4.5), parent=root, mat=wall_mat)
        # Circular Porthole Window
        porthole_frame = make_mat("Porthole_Rim", color=(0.35, 0.38, 0.42), metallic=0.7, roughness=0.4)
        create_primitive("Porthole", "cylinder", size=1.8, location=(0, 2.2, 2.2), rotation=(1.57, 0, 0), scale=(1.0, 1.0, 0.3), parent=root, mat=porthole_frame)
        create_primitive("Porthole_Glass", "cylinder", size=1.5, location=(0, 2.25, 2.2), rotation=(1.57, 0, 0), scale=(1.0, 1.0, 0.1), parent=root, mat=glass_mat)

    return root
