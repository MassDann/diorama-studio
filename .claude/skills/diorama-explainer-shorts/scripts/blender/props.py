import bpy
import math
from .common import make_mat, create_primitive, hex_to_rgb

def create_prop(prop_type="tire", location=(0,0,0), rotation=(0,0,0), scale=1.0):
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=location)
    root = bpy.context.active_object
    root.name = f"Prop_{prop_type}"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    # Materials
    rubber_mat = make_mat("Tire_Rubber", color=(0.12, 0.12, 0.14), roughness=0.85)
    metal_mat  = make_mat("Tire_Alloy", color=(0.75, 0.78, 0.82), metallic=0.85, roughness=0.3)
    dial_mat   = make_mat("Gauge_Dial", color=(0.95, 0.95, 0.92), roughness=0.4)
    needle_mat = make_mat("Gauge_Needle", color=(0.85, 0.15, 0.15), emissive=(0.85, 0.15, 0.15), emissive_strength=1.5)
    flame_mat  = make_mat("Rocket_Flame", color=(1.0, 0.6, 0.1), emissive=(1.0, 0.5, 0.1), emissive_strength=8.0)
    screen_mat = make_mat("Console_Screen", color=(0.05, 0.25, 0.35), emissive=(0.1, 0.6, 0.8), emissive_strength=3.0)

    if prop_type in ["tire", "landing_gear"]:
        # Authentic Aircraft Landing Gear & 30-Ply Torus Tire
        # Materials
        rubber_tread = make_mat("Tire_Rubber_Tread", color=(0.14, 0.14, 0.16), roughness=0.85)
        rubber_groove = make_mat("Tire_Rubber_Groove", color=(0.04, 0.04, 0.05), roughness=0.95)
        alloy_rim   = make_mat("Alloy_Rim", color=(0.88, 0.90, 0.94), metallic=0.92, roughness=0.20)
        chrome_piston = make_mat("Chrome_Piston", color=(0.96, 0.96, 0.98), metallic=0.98, roughness=0.08)
        strut_body  = make_mat("Strut_Body", color=(0.72, 0.74, 0.78), metallic=0.80, roughness=0.35)
        brake_rotor = make_mat("Brake_Rotor", color=(0.42, 0.44, 0.46), metallic=0.85, roughness=0.40)
        brake_caliper = make_mat("Brake_Caliper", color=(0.78, 0.15, 0.12), roughness=0.45) # Industrial Red
        brass_mat   = make_mat("Brass_Plug", color=(0.88, 0.70, 0.25), metallic=0.85, roughness=0.30)
        dial_mat    = make_mat("Gauge_Dial", color=(0.96, 0.96, 0.92), roughness=0.40)
        dial_needle = make_mat("Gauge_Needle", color=(1.0, 0.1, 0.1), emissive=(1.0, 0.1, 0.1), emissive_strength=4.0)
        dark_trim   = make_mat("Dark_Trim", color=(0.08, 0.08, 0.10), roughness=0.60)

        # Base wheel orientation inside assembly: axle along X axis
        wheel_rot = (0, 1.5708, 0)

        # 1. Main Aircraft Tire Body (Realistic Torus with center hole for the alloy rim)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.48, minor_radius=0.185,
            major_segments=32, minor_segments=16,
            location=(0, 0, 0.68), rotation=wheel_rot
        )
        tire = bpy.context.active_object
        tire.name = "Main_Tire_Torus"
        tire.parent = root
        tire.data.materials.append(rubber_tread)

        # 2. Longitudinal Tread Ribs (4 concentric tread ridges on outer rolling face)
        for gx in [-0.10, -0.035, 0.035, 0.10]:
            bpy.ops.mesh.primitive_torus_add(
                major_radius=0.48, minor_radius=0.192,
                major_segments=32, minor_segments=8,
                location=(gx, 0, 0.68), rotation=wheel_rot
            )
            t_rib = bpy.context.active_object
            t_rib.name = f"Tread_Rib_{gx}"
            t_rib.parent = root
            t_rib.data.materials.append(rubber_groove)

        # 3. Alloy Wheel Rim (Silver metallic cylinder inside tire hole)
        rim = create_primitive("Wheel_Rim", "cylinder", size=0.65, location=(0, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.55), parent=root, mat=alloy_rim)

        # 4. Wheel Rim Flange (Beveled outer lip on both sides)
        for rx in [-0.17, 0.17]:
            create_primitive(f"Rim_Flange_{rx:.2f}", "cylinder", size=0.68, location=(rx, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=alloy_rim)

        # 5. Front Wheel Face Details (Lug nuts, hubcap, cooling slots, fusible plugs)
        fx = -0.19 # Front-facing side
        # Center Axle Hubcap
        create_primitive("Center_Hubcap", "cylinder", size=0.28, location=(fx, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.06), parent=root, mat=alloy_rim)
        create_primitive("Axle_Nut", "cylinder", size=0.12, location=(fx - 0.02, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=dark_trim)

        # Ring of 8 Chrome Lug Bolts/Nuts
        for i in range(8):
            ang = i * (2.0 * math.pi / 8.0)
            ly = 0.22 * math.cos(ang)
            lz = 0.68 + 0.22 * math.sin(ang)
            create_primitive(f"LugNut_{i}", "cylinder", size=0.045, location=(fx - 0.012, ly, lz), rotation=wheel_rot, scale=(1.0, 1.0, 0.03), parent=root, mat=chrome_piston)

        # 3 Brass Fusible Plugs
        for i in range(3):
            ang = i * (2.0 * math.pi / 3.0) + 0.35
            py = 0.27 * math.cos(ang)
            pz = 0.68 + 0.27 * math.sin(ang)
            create_primitive(f"FusiblePlug_{i}", "cylinder", size=0.055, location=(fx - 0.015, py, pz), rotation=wheel_rot, scale=(1.0, 1.0, 0.04), parent=root, mat=brass_mat)

        # 6. Carbon Brake Assembly (Behind rim)
        bx = 0.20 # Inner side
        create_primitive("Brake_Disc", "cylinder", size=0.74, location=(bx, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.05), parent=root, mat=brake_rotor)
        create_primitive("Brake_Caliper", "cube", size=0.30, location=(bx + 0.02, 0.05, 1.00), scale=(0.45, 0.85, 0.45), parent=root, mat=brake_caliper)

        # 7. Landing Gear Strut Assembly
        create_primitive("Axle_Spindle", "cylinder", size=0.18, location=(0, 0, 0.68), rotation=wheel_rot, scale=(1.0, 1.0, 0.58), parent=root, mat=strut_body)
        create_primitive("Oleo_Piston", "cylinder", size=0.95, location=(0, 0, 1.15), scale=(0.16, 0.16, 0.95), parent=root, mat=chrome_piston)
        create_primitive("Shock_Strut_Upper", "cylinder", size=1.40, location=(0, 0, 1.95), scale=(0.24, 0.24, 1.40), parent=root, mat=strut_body)

        # 8. Scissor Torque Links (Engsel Gunting Penyerap Torsi)
        link_mat = make_mat("Scissor_Link", color=(0.80, 0.82, 0.86), metallic=0.75, roughness=0.3)
        create_primitive("Scissor_Upper", "cube", size=0.38, location=(-0.16, 0, 1.62), rotation=(0, 0.61, 0), scale=(0.38, 0.08, 0.10), parent=root, mat=link_mat)
        create_primitive("Scissor_Lower", "cube", size=0.38, location=(-0.16, 0, 1.32), rotation=(0, -0.61, 0), scale=(0.38, 0.08, 0.10), parent=root, mat=link_mat)
        create_primitive("Scissor_Hinge_Apex", "cylinder", size=0.09, location=(-0.28, 0, 1.47), rotation=wheel_rot, scale=(1.0, 1.0, 0.12), parent=root, mat=strut_body)

        # 9. Pressure Gauge (200 PSI Dial with Needle)
        gauge_body = create_primitive("Gauge_Body", "cylinder", size=0.32, location=(-0.18, -0.16, 1.82), rotation=(0.26, 0.35, 0.78), scale=(1.0, 1.0, 0.08), parent=root, mat=dark_trim)
        gauge_face = create_primitive("Gauge_Face", "cylinder", size=0.28, location=(-0.19, -0.18, 1.83), rotation=(0.26, 0.35, 0.78), scale=(1.0, 1.0, 0.02), parent=gauge_body, mat=dial_mat)
        create_primitive("Gauge_Needle", "cube", size=0.11, location=(-0.20, -0.20, 1.85), rotation=(0.26, 0.35, 1.65), scale=(0.02, 0.85, 0.08), parent=gauge_body, mat=dial_needle)

    elif prop_type == "nitrogen_cart":
        # Mobile Nitrogen Gas Bottle Cart (Hangar maintenance prop)
        yellow_tank = make_mat("N2_TankYellow", color=(0.92, 0.75, 0.12), roughness=0.45)
        cart_frame  = make_mat("Cart_Steel", color=(0.25, 0.28, 0.32), metallic=0.7, roughness=0.4)
        cart_rubber = make_mat("Cart_WheelRubber", color=(0.12, 0.12, 0.14), roughness=0.9)
        brass_reg   = make_mat("Brass_Regulator", color=(0.85, 0.65, 0.22), metallic=0.85, roughness=0.3)

        # Dual Nitrogen Cylinders
        for cx in [-0.22, 0.22]:
            create_primitive(f"N2_Bottle_{cx}", "cylinder", size=1.4, location=(cx, 0, 0.9), scale=(0.32, 0.32, 1.4), parent=root, mat=yellow_tank)
            create_primitive(f"N2_Cap_{cx}", "sphere", size=0.32, location=(cx, 0, 1.62), scale=(1.0, 1.0, 1.0), parent=root, mat=yellow_tank)
            create_primitive(f"Regulator_{cx}", "cylinder", size=0.12, location=(cx, 0, 1.82), scale=(1.0, 1.0, 0.15), parent=root, mat=brass_reg)

        # Cart Base & Handle
        create_primitive("Cart_Base", "cube", size=0.8, location=(0, 0, 0.25), scale=(0.9, 0.6, 0.1), parent=root, mat=cart_frame)
        create_primitive("Cart_Handle", "cube", size=1.0, location=(0, 0.35, 1.1), rotation=(-0.2, 0, 0), scale=(0.6, 0.06, 1.4), parent=root, mat=cart_frame)

        # Small Cart Wheels
        for wx in [-0.42, 0.42]:
            create_primitive(f"Cart_Wheel_{wx}", "cylinder", size=0.32, location=(wx, 0.05, 0.2), rotation=(0, 1.5708, 0), scale=(1.0, 1.0, 0.12), parent=root, mat=cart_rubber)

    elif prop_type == "airplane":
        body_mat = make_mat("Plane_Fuselage", color=(0.92, 0.94, 0.96), roughness=0.35)
        accent_mat = make_mat("Plane_Accent", color=(0.12, 0.35, 0.75), roughness=0.4)
        glass_mat = make_mat("Plane_CockpitGlass", color=(0.06, 0.08, 0.12), roughness=0.1)
        dark_metal = make_mat("Plane_Turbine", color=(0.15, 0.16, 0.18), metallic=0.8, roughness=0.3)
        rubber_mat = make_mat("Plane_Tire", color=(0.12, 0.12, 0.14), roughness=0.85)

        # 1. Fuselage
        create_primitive("Fuselage", "cylinder", size=1.0, location=(0, 0, 1.5), rotation=(1.5708, 0, 0), scale=(0.95, 0.95, 6.2), parent=root, mat=body_mat)

        # 2. Nose Cone
        create_primitive("Nose_Cone", "cone", size=1.0, location=(0, 3.65, 1.5), rotation=(-1.5708, 0, 0), scale=(0.95, 0.95, 1.1), parent=root, mat=accent_mat)

        # 3. Cockpit Windshield Band
        create_primitive("Cockpit_Windshield", "cube", size=1.0, location=(0, 3.1, 1.76), rotation=(0.42, 0, 0), scale=(0.72, 0.40, 0.22), parent=root, mat=glass_mat)

        # 4. Main Swept Wings
        create_primitive("Main_Wings", "cube", size=1.0, location=(0, 0.4, 1.3), scale=(7.4, 1.1, 0.10), parent=root, mat=body_mat)
        # Winglets
        create_primitive("Winglet_L", "cube", size=1.0, location=(-3.7, 0.4, 1.55), rotation=(0, 0.2, 0), scale=(0.08, 0.4, 0.45), parent=root, mat=accent_mat)
        create_primitive("Winglet_R", "cube", size=1.0, location=(3.7, 0.4, 1.55), rotation=(0, -0.2, 0), scale=(0.08, 0.4, 0.45), parent=root, mat=accent_mat)

        # 5. Tail Stabilizers & Vertical Fin
        create_primitive("Tail_Wings", "cube", size=1.0, location=(0, -2.6, 1.65), scale=(2.6, 0.65, 0.08), parent=root, mat=body_mat)
        create_primitive("Tail_Fin", "cube", size=1.0, location=(0, -2.4, 2.35), rotation=(-0.35, 0, 0), scale=(0.10, 1.0, 1.5), parent=root, mat=accent_mat)

        # 6. Twin Jet Engines under wings
        for ex in [-1.8, 1.8]:
            create_primitive(f"Engine_{ex}", "cylinder", size=1.0, location=(ex, 0.4, 0.85), rotation=(1.5708, 0, 0), scale=(0.58, 0.58, 1.35), parent=root, mat=body_mat)
            create_primitive(f"Turbine_{ex}", "cylinder", size=1.0, location=(ex, 1.05, 0.85), rotation=(1.5708, 0, 0), scale=(0.50, 0.50, 0.08), parent=root, mat=dark_metal)

        # 7. Landing Gear Struts & Wheels
        # Nose Gear
        create_primitive("Nose_Strut", "cylinder", size=1.0, location=(0, 2.6, 0.75), scale=(0.10, 0.10, 1.5), parent=root, mat=dark_metal)
        create_primitive("Nose_Wheel_L", "cylinder", size=1.0, location=(-0.12, 2.6, 0.25), rotation=(0, 1.5708, 0), scale=(0.5, 0.5, 0.10), parent=root, mat=rubber_mat)
        create_primitive("Nose_Wheel_R", "cylinder", size=1.0, location=(0.12, 2.6, 0.25), rotation=(0, 1.5708, 0), scale=(0.5, 0.5, 0.10), parent=root, mat=rubber_mat)
        # Main Gears (L & R)
        for gx in [-1.35, 1.35]:
            create_primitive(f"Main_Strut_{gx}", "cylinder", size=1.0, location=(gx, -0.15, 0.75), scale=(0.12, 0.12, 1.5), parent=root, mat=dark_metal)
            for wx in [-0.15, 0.15]:
                create_primitive(f"Main_Wheel_{gx}_{wx}", "cylinder", size=1.0, location=(gx + wx, -0.15, 0.28), rotation=(0, 1.5708, 0), scale=(0.56, 0.56, 0.12), parent=root, mat=rubber_mat)

    elif prop_type == "rocket":
        white_mat = make_mat("Rocket_White", color=(0.95, 0.96, 0.98), roughness=0.3)
        black_mat = make_mat("Rocket_Black", color=(0.12, 0.12, 0.15), roughness=0.4)

        # Main Stage 1 Body
        stage1 = create_primitive("Rocket_Stage1", "cylinder", size=5.0, location=(0, 0, 2.8), scale=(0.6, 0.6, 5.0), parent=root, mat=white_mat)
        # Roll stripes
        stripe = create_primitive("Rocket_Stripe", "cylinder", size=0.8, location=(0, 0, 3.5), scale=(0.61, 0.61, 0.8), parent=root, mat=black_mat)
        # Capsule Cone on top
        cone = create_primitive("Rocket_Nose", "cone", size=1.8, location=(0, 0, 5.8), scale=(0.6, 0.6, 1.8), parent=root, mat=white_mat)
        # Fins
        fin1 = create_primitive("Rocket_Fin1", "cube", size=1.4, location=(0, 0, 0.8), scale=(1.8, 0.06, 1.2), parent=root, mat=black_mat)
        fin2 = create_primitive("Rocket_Fin2", "cube", size=1.4, location=(0, 0, 0.8), scale=(0.06, 1.8, 1.2), parent=root, mat=black_mat)
        # Engine Flame
        flame = create_primitive("Rocket_Flame", "cone", size=2.2, location=(0, 0, -1.0), rotation=(3.14, 0, 0), scale=(0.55, 0.55, 2.2), parent=root, mat=flame_mat)

    elif prop_type == "console":
        desk_mat = make_mat("Console_Desk", color=(0.20, 0.22, 0.26), roughness=0.7)
        # Desk body
        desk = create_primitive("Console_Desk", "cube", size=1.8, location=(0, 0, 0.6), scale=(1.8, 0.8, 1.2), parent=root, mat=desk_mat)
        # Angled Screen
        screen = create_primitive("Console_Screen", "cube", size=0.8, location=(0, 0.15, 1.35), rotation=(0.35, 0, 0), scale=(1.5, 0.06, 0.7), parent=root, mat=screen_mat)

    return root

def animate_prop(prop, anim_cfg, start_frame=1, end_frame=90):
    if not anim_cfg:
        return
    move = anim_cfg.get("move")
    if move and len(move) >= 2:
        prop.location = (move[0][0], move[0][1], prop.location.z)
        prop.keyframe_insert(data_path="location", frame=start_frame)
        prop.location = (move[1][0], move[1][1], prop.location.z)
        prop.keyframe_insert(data_path="location", frame=end_frame)

    rot = anim_cfg.get("rotate")
    if rot and len(rot) >= 2:
        prop.rotation_euler.z = math.radians(rot[0])
        prop.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        prop.rotation_euler.z = math.radians(rot[1])
        prop.keyframe_insert(data_path="rotation_euler", frame=end_frame)
