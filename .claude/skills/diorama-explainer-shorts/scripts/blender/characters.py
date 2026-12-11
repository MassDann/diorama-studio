import bpy
import math
from .common import (
    get_style_bible,
    token_mat,
    create_primitive,
    add_head_outline,
    create_contact_shadow,
)

# Canonical 1.70 m diorama proportions (+Y forward, +Z up, origin at z=0 ground contact)
H_TOTAL = 1.70
Z_SHOE = 0.03
Z_LEG = 0.35
Z_TORSO = 0.88
Z_NECK = 1.18
Z_HEAD = 1.46
HEAD_DIAM = 0.44  # ~25.8% of 1.70m (within 22-28% spec)
HEAD_RAD = HEAD_DIAM * 0.5  # 0.22m

def _get_cast_entry(role_id):
    bible = get_style_bible()
    cast = bible["cast_bible"]
    key = role_id.upper()
    if key in cast:
        return key, cast[key]
    aliases = {
        "PILOT": "CAPTAIN",
        "ENGINEER": "MECHANIC",
        "CIVILIAN": "PASSENGER_A",
        "CREW": "GROUND_CREW",
        "ASTRONAUT_CABIN": "ASTRONAUT_IVA",
    }
    mapped = aliases.get(key, "ASTRONAUT_IVA")
    return mapped, cast[mapped]

def _attach_hand_prop(hand_parent, prop_name, skin_mat, torso_mat):
    """Attach a stylized diorama prop directly to the character's right hand pivot."""
    if not prop_name:
        return
    p = prop_name.lower()
    if p == "towel":
        m_teal = token_mat("towel_teal")
        m_terra = token_mat("towel_terracotta")
        m_foam = token_mat("soap_foam")
        # Folded textured cloth held naturally in palm (no head intersection)
        create_primitive("HandProp_Towel", "cube", size=1.0, location=(0.0, 0.045, -0.02), rotation=(0.25, 0.15, 0.0), scale=(0.16, 0.14, 0.036), parent=hand_parent, mat=m_teal, bevel=0.012)
        create_primitive("HandProp_TowelTrim", "cube", size=1.0, location=(0.0, 0.052, -0.005), rotation=(0.25, 0.15, 0.0), scale=(0.13, 0.10, 0.018), parent=hand_parent, mat=m_terra, bevel=0.006)
        create_primitive("HandProp_FoamEdge", "sphere", size=1.0, location=(-0.03, 0.065, -0.02), scale=(0.045, 0.045, 0.03), parent=hand_parent, mat=m_foam)
    elif p == "pouch":
        m_foil = token_mat("metal_hull")
        m_navy = token_mat("livery_navy")
        m_red = token_mat("livery_red")
        m_water = token_mat("water_blue")
        m_bright = token_mat("water_bright")
        create_primitive("HandProp_Pouch", "cube", size=1.0, location=(0.0, 0.055, -0.03), rotation=(0.35, 0.0, 0.15), scale=(0.14, 0.055, 0.18), parent=hand_parent, mat=m_foil, bevel=0.014)
        create_primitive("HandProp_PouchBand", "cube", size=1.0, location=(0.0, 0.058, -0.025), rotation=(0.35, 0.0, 0.15), scale=(0.10, 0.060, 0.07), parent=hand_parent, mat=m_navy)
        create_primitive("HandProp_PouchRed", "cube", size=1.0, location=(0.0, 0.059, -0.01), rotation=(0.35, 0.0, 0.15), scale=(0.102, 0.062, 0.018), parent=hand_parent, mat=m_red)
        create_primitive("HandProp_Nozzle", "cylinder", size=1.0, location=(0.0, 0.075, 0.07), rotation=(0.2, 0.0, 0.0), scale=(0.020, 0.020, 0.06), parent=hand_parent, mat=m_water)
        create_primitive("HandProp_Drop", "sphere", size=1.0, location=(0.0, 0.088, 0.11), scale=(0.022, 0.022, 0.022), parent=hand_parent, mat=m_bright)
    elif p == "soap":
        m_cream = token_mat("anchor_cream_1")
        m_teal = token_mat("towel_teal")
        m_red = token_mat("livery_red")
        create_primitive("HandProp_Bottle", "cylinder", size=1.0, location=(0.0, 0.05, -0.02), rotation=(0.2, 0.0, 0.0), scale=(0.068, 0.058, 0.15), parent=hand_parent, mat=m_cream)
        create_primitive("HandProp_BottleLabel", "cylinder", size=1.0, location=(0.0, 0.05, -0.02), rotation=(0.2, 0.0, 0.0), scale=(0.071, 0.061, 0.08), parent=hand_parent, mat=m_teal)
        create_primitive("HandProp_BottleCap", "cylinder", size=1.0, location=(0.0, 0.062, 0.07), rotation=(0.2, 0.0, 0.0), scale=(0.032, 0.032, 0.032), parent=hand_parent, mat=m_red)
    elif p == "tablet":
        m_dark = token_mat("metal_dark")
        m_cyan = token_mat("emissive_cyan")
        create_primitive("HandProp_Pad", "cube", size=1.0, location=(0.0, 0.08, -0.02), rotation=(0.65, 0.0, 0.0), scale=(0.18, 0.22, 0.018), parent=hand_parent, mat=m_dark, bevel=0.005, outline=0.005)
        create_primitive("HandProp_Screen", "cube", size=1.0, location=(0.0, 0.085, -0.014), rotation=(0.65, 0.0, 0.0), scale=(0.15, 0.18, 0.012), parent=hand_parent, mat=m_cyan)
    elif p == "stopwatch":
        m_chrome = token_mat("metal_chrome")
        m_white = token_mat("teeth_white")
        m_red = token_mat("livery_red")
        m_dark = token_mat("outline_dark")
        # Upright watch sub-root rotated (-2.28 rad around X) cancels arm+elbow (+2.30 rad); offset (+Z) puts hand cleanly on bottom rim!
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.02, -0.06, 0.13))
        wr = bpy.context.active_object
        wr.name = "HandProp_WatchRoot"
        wr.rotation_euler = (-2.28, 0.0, 0.0)
        wr.parent = hand_parent
        create_primitive("HandProp_WatchBody", "cylinder", size=1.0, location=(0.0, 0.0, 0.0), rotation=(1.5708, 0.0, 0.0), scale=(0.24, 0.24, 0.055), parent=wr, mat=m_chrome, outline=0.008)
        create_primitive("HandProp_WatchFace", "cylinder", size=1.0, location=(0.0, 0.022, 0.0), rotation=(1.5708, 0.0, 0.0), scale=(0.20, 0.20, 0.020), parent=wr, mat=m_white)
        create_primitive("HandProp_WatchRing", "torus", size=0.075, location=(0.0, 0.0, 0.145), rotation=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0), parent=wr, mat=m_chrome, outline=0.004)
        create_primitive("HandProp_WatchNeedle", "cube", size=1.0, location=(-0.020, 0.034, 0.028), rotation=(0.0, -0.58, 0.0), scale=(0.015, 0.010, 0.082), parent=wr, mat=m_red)
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            create_primitive(f"HandProp_Tick_{ang}", "cube", size=1.0, location=(0.080 * math.cos(rad), 0.033, 0.080 * math.sin(rad)), rotation=(0.0, rad, 0.0), scale=(0.018, 0.008, 0.009), parent=wr, mat=m_dark)

def create_character(name="Actor", role="ASTRONAUT_IVA", location=(0, 0, 0), rotation_z=0.0, scale=1.0, prop_in_hand=None):
    """Build a consistent 1.70m stylized diorama character from the Cast Bible (+Y forward) with elbow/knee joints."""
    cast_id, cfg = _get_cast_entry(role)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name
    root["cast_id"] = cast_id
    root["base_loc"] = tuple(float(v) for v in location)
    root.rotation_euler = (0, 0, math.radians(rotation_z))
    root.scale = (scale, scale, scale)

    skin_mat = token_mat(cfg["skin"])
    torso_mat = token_mat(cfg["torso"])
    pants_mat = token_mat(cfg["pants"])
    dark_mat = token_mat("outline_dark", roughness=0.9)
    shoe_mat = token_mat("shoe_dark", roughness=0.8)
    white_eye_mat = token_mat("aircraft_white", mat_name="TL_EyeWhite", rim=0.0)
    gold_mat = token_mat("livery_gold")
    navy_mat = token_mat("livery_navy")
    red_mat = token_mat("livery_red")
    cream_mat = token_mat("anchor_cream_1")
    metal_mat = token_mat("metal_hull")
    dark_metal_mat = token_mat("metal_dark")
    glass_mat = token_mat("glass_clear", mat_name="TL_HelmetGlass", alpha=0.20, roughness=0.1, rim=0.28)
    hair_dark_mat = token_mat("anchor_dark_2")
    hair_brown_mat = token_mat("anchor_warm_brown_5")

    # 1. Soft radial contact shadow (zero noise)
    create_contact_shadow(f"{name}_ContactShadow", location=(0, 0, 0.004), scale_xy=(0.48, 0.34), parent=root)

    # 2. Articulated Legs (Hip tucked inside pelvis at (±0.088, 0, 0.72) -> Knee -> Shin -> Shoe z=0)
    leg_w = 0.125 if cast_id == "ASTRONAUT" else 0.072
    leg_mat = pants_mat if cast_id == "ASTRONAUT" else dark_mat
    hips, knees = {}, {}
    for side, sx in [("L", -0.088), ("R", 0.088)]:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(sx, 0.0, 0.72))
        hip = bpy.context.active_object
        hip.name = f"{name}_Hip_{side}"
        hip.parent = root

        create_primitive(
            f"{name}_HipJoint_{side}", "sphere", size=1.0,
            location=(0.0, 0.0, 0.0), scale=(leg_w * 1.15, leg_w * 1.15, leg_w * 1.15),
            parent=hip, mat=leg_mat
        )
        create_primitive(
            f"{name}_Thigh_{side}", "cylinder", size=1.0,
            location=(0.0, 0.0, -0.175), scale=(leg_w, leg_w, 0.36),
            parent=hip, mat=leg_mat, outline=0.006
        )
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, -0.35))
        knee = bpy.context.active_object
        knee.name = f"{name}_Knee_{side}"
        knee.parent = hip
        create_primitive(
            f"{name}_KneeJoint_{side}", "sphere", size=1.0,
            location=(0.0, 0.0, 0.0), scale=(leg_w * 1.08, leg_w * 1.08, leg_w * 1.08),
            parent=knee, mat=leg_mat
        )
        create_primitive(
            f"{name}_Shin_{side}", "cylinder", size=1.0,
            location=(0.0, 0.0, -0.17), scale=(leg_w * 0.94, leg_w * 0.94, 0.35),
            parent=knee, mat=leg_mat, outline=0.006
        )
        if cast_id == "ASTRONAUT":
            create_primitive(
                f"{name}_BootTrim_{side}", "cylinder", size=1.0,
                location=(0.0, 0.0, -0.23), scale=(0.132, 0.132, 0.16),
                parent=knee, mat=dark_metal_mat, outline=0.005
            )
        create_primitive(
            f"{name}_Shoe_{side}", "sphere", size=1.0,
            location=(0.0, 0.035, -0.34), scale=(0.088, 0.15, 0.058),
            parent=knee, mat=shoe_mat, outline=0.006
        )
        hips[side] = hip
        knees[side] = knee

    # 3. Torso (smooth rounded capsule ~28% height = 0.48m + crisp Story Motion ink contour!)
    torso = create_primitive(
        f"{name}_Torso", "sphere", size=1.0,
        location=(0.0, 0.0, Z_TORSO), scale=(0.35, 0.27, 0.50),
        parent=root, mat=torso_mat, outline=0.006
    )

    # 4. Neck
    create_primitive(
        f"{name}_Neck", "cylinder", size=1.0,
        location=(0.0, 0.0, Z_NECK), scale=(0.068, 0.068, 0.14),
        parent=root, mat=skin_mat, outline=0.005
    )

    # 5. Articulated Arms (Shoulder tucked cleanly into torso -> UpperArm -> Elbow -> Forearm -> Hand)
    arms, elbows, hands = {}, {}, {}
    for side, sx in [("L", -0.134), ("R", 0.134)]:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(sx, 0.0, 1.00))
        sh = bpy.context.active_object
        sh.name = f"{name}_Shoulder_{side}"
        sh.parent = root

        arm_m = torso_mat if cast_id in ("ASTRONAUT", "ASTRONAUT_IVA", "MECHANIC", "GROUND_CREW") else dark_mat
        arm_w = 0.095 if cast_id == "ASTRONAUT" else 0.056
        create_primitive(
            f"{name}_ShoulderBall_{side}", "sphere", size=1.0,
            location=(0.0, 0.0, 0.0), scale=(arm_w * 1.25, arm_w * 1.25, arm_w * 1.25),
            parent=sh, mat=arm_m
        )
        create_primitive(
            f"{name}_UpperArm_{side}", "cylinder", size=1.0,
            location=(0.0, 0.0, -0.11), scale=(arm_w, arm_w, 0.23),
            parent=sh, mat=arm_m, outline=0.005
        )
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, -0.22))
        elbow = bpy.context.active_object
        elbow.name = f"{name}_Elbow_{side}"
        elbow.parent = sh
        create_primitive(
            f"{name}_ElbowBall_{side}", "sphere", size=1.0,
            location=(0.0, 0.0, 0.0), scale=(arm_w * 1.12, arm_w * 1.12, arm_w * 1.12),
            parent=elbow, mat=arm_m
        )
        create_primitive(
            f"{name}_Forearm_{side}", "cylinder", size=1.0,
            location=(0.0, 0.0, -0.105), scale=(arm_w * 0.92, arm_w * 0.92, 0.22),
            parent=elbow, mat=arm_m, outline=0.005
        )
        hand_m = torso_mat if cast_id == "ASTRONAUT" else skin_mat
        hand_obj = create_primitive(
            f"{name}_Hand_{side}", "sphere", size=1.0,
            location=(0.0, 0.0, -0.22), scale=(0.080, 0.080, 0.080),
            parent=elbow, mat=hand_m, outline=0.005
        )
        arms[side] = sh
        elbows[side] = elbow
        hands[side] = hand_obj

    if prop_in_hand:
        _attach_hand_prop(hands["R"], prop_in_hand, skin_mat, torso_mat)

    # 6. Head (smooth sphere with subsurf=2 + thin dark contour, local origin at (0,0,Z_HEAD))
    head = create_primitive(
        f"{name}_Head", "sphere", size=HEAD_DIAM,
        location=(0.0, 0.0, Z_HEAD), scale=(1.0, 0.96, 1.0),
        parent=root, mat=skin_mat
    )
    sub = head.modifiers.new(name="Subsurf", type="SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    add_head_outline(head, thickness=0.009)

    # Small Ears (local to head!)
    for side, ex in [("L", -0.21), ("R", 0.21)]:
        create_primitive(
            f"{name}_Ear_{side}", "sphere", size=1.0,
            location=(ex, 0.0, 0.0), scale=(0.055, 0.045, 0.085),
            parent=head, mat=skin_mat
        )

    # 7. Stylized Comic Face (Large expressive Story Motion eyes + articulated mouth w/ teeth & tongue!)
    eyelids = []
    brows = []
    teeth_m = token_mat("teeth_white", mat_name="TL_TeethWhite", rim=0.0)
    tongue_m = token_mat("tongue_pink", mat_name="TL_TonguePink", rim=0.0)
    for side, fx in [("L", -0.056), ("R", 0.056)]:
        # Large expressive oval sclera pushed cleanly proud of head sphere (+Y)
        create_primitive(
            f"{name}_Sclera_{side}", "sphere", size=1.0,
            location=(fx, 0.204, 0.015), scale=(0.086, 0.034, 0.068),
            parent=head, mat=white_eye_mat, outline=0.003
        )
        # Black pupil
        create_primitive(
            f"{name}_Pupil_{side}", "sphere", size=1.0,
            location=(fx, 0.220, 0.010), scale=(0.024, 0.016, 0.024),
            parent=head, mat=dark_mat
        )
        # Half-closed comic eyelid
        lid = create_primitive(
            f"{name}_Eyelid_{side}", "cube", size=1.0,
            location=(fx, 0.212, 0.036), scale=(0.088, 0.030, 0.024),
            parent=head, mat=skin_mat, bevel=0.004
        )
        eyelids.append(lid)
        # Crisp dark upper lid curve
        create_primitive(
            f"{name}_LidLine_{side}", "cube", size=1.0,
            location=(fx, 0.226, 0.024), scale=(0.086, 0.010, 0.008),
            parent=head, mat=dark_mat
        )
        # Expressive eyebrow
        brow = create_primitive(
            f"{name}_Brow_{side}", "cube", size=1.0,
            location=(fx, 0.214, 0.068), rotation=(0.0, -0.09 if side == "L" else 0.09, 0.0),
            scale=(0.088, 0.020, 0.016), parent=head, mat=dark_mat, bevel=0.003
        )
        brows.append(brow)

    # Articulated rounded comic mouth + teeth + tongue (mesh baked in create_primitive, animated relatively)
    mouth = create_primitive(
        f"{name}_Mouth", "sphere", size=1.0,
        location=(0.0, 0.214, -0.072), scale=(0.094, 0.032, 0.056),
        parent=head, mat=dark_mat
    )
    teeth = create_primitive(
        f"{name}_Teeth", "cube", size=1.0,
        location=(0.0, 0.219, -0.056), scale=(0.054, 0.010, 0.010),
        parent=head, mat=teeth_m
    )
    tongue = create_primitive(
        f"{name}_Tongue", "sphere", size=1.0,
        location=(0.0, 0.223, -0.082), scale=(0.046, 0.016, 0.022),
        parent=head, mat=tongue_m
    )
    mouth.scale = (1.0, 1.0, 0.25)
    teeth.scale = (0.001, 0.001, 0.001)
    tongue.scale = (0.001, 0.001, 0.001)

    # 8. Role Uniform Details & Accessories (Cast Bible)
    accs = cfg.get("accessories", [])
    hat_type = cfg.get("hat", "none")

    # Torso front details (+Y)
    if "tie_black" in accs or "tie_red" in accs or "tie_navy" in accs:
        t_mat = dark_mat if "tie_black" in accs else (red_mat if "tie_red" in accs else navy_mat)
        create_primitive(f"{name}_Tie", "cube", size=1.0, location=(0.0, 0.138, 0.88), scale=(0.045, 0.020, 0.24), parent=root, mat=t_mat)
    if "stripes_4_gold" in accs or "stripes_3_gold" in accs:
        n_str = 4 if "stripes_4_gold" in accs else 3
        for idx_s in range(n_str):
            for el in elbows.values():
                create_primitive(
                    f"{name}_Stripe_{idx_s}", "cylinder", size=1.0,
                    location=(0.0, 0.0, -0.175 + idx_s * 0.018), scale=(0.058, 0.058, 0.009),
                    parent=el, mat=gold_mat
                )
    if "reflective_stripes" in accs or cast_id in ("GROUND_CREW", "MECHANIC"):
        stripe_m = cream_mat if cast_id == "GROUND_CREW" else gold_mat
        create_primitive(f"{name}_HiVis_Band", "cylinder", size=1.0, location=(0.0, 0.0, 0.94), scale=(0.356, 0.278, 0.042), parent=root, mat=stripe_m, outline=0.004)
    if "tool_belt" in accs or "belt_dark" in accs or cast_id in ("GROUND_CREW", "MECHANIC", "CAPTAIN", "COPILOT"):
        create_primitive(f"{name}_Belt", "cylinder", size=1.0, location=(0.0, 0.0, 0.72), scale=(0.33, 0.25, 0.048), parent=root, mat=dark_mat, outline=0.004)
        create_primitive(f"{name}_Buckle", "cube", size=1.0, location=(0.0, 0.132, 0.72), scale=(0.068, 0.024, 0.046), parent=root, mat=metal_mat, outline=0.003)
    if "generic_patch" in accs:
        # Generic circular mission emblem (no real NASA/agency logo)
        create_primitive(f"{name}_PatchBase", "cylinder", size=1.0, location=(0.08, 0.136, 0.98), rotation=(1.4, 0, 0), scale=(0.068, 0.068, 0.014), parent=root, mat=navy_mat)
        create_primitive(f"{name}_PatchStar", "cylinder", size=1.0, location=(0.08, 0.142, 0.98), rotation=(1.4, 0, 0), scale=(0.032, 0.032, 0.012), parent=root, mat=gold_mat)
    if "collar_gold" in accs:
        create_primitive(f"{name}_Collar", "cylinder", size=1.0, location=(0.0, 0.0, 1.15), scale=(0.30, 0.30, 0.055), parent=root, mat=gold_mat)
    if "plss_backpack" in accs:
        create_primitive(f"{name}_PLSS", "cube", size=1.0, location=(0.0, -0.195, 0.93), scale=(0.34, 0.18, 0.44), parent=root, mat=torso_mat, bevel=0.025)
        create_primitive(f"{name}_PLSS_Trim", "cube", size=1.0, location=(0.0, -0.285, 0.95), scale=(0.24, 0.02, 0.14), parent=root, mat=dark_metal_mat)
    if "glasses" in accs:
        for side, gx in [("L", -0.066), ("R", 0.066)]:
            create_primitive(f"{name}_Glass_{side}", "torus", size=0.065, location=(gx, 0.218, 0.012), rotation=(1.5708, 0, 0), scale=(1.0, 1.0, 0.3), parent=head, mat=dark_mat)
        create_primitive(f"{name}_GlassBridge", "cube", size=1.0, location=(0.0, 0.220, 0.016), scale=(0.045, 0.01, 0.008), parent=head, mat=dark_mat)

    # Headwear / Hair (LOCAL to head!) with Story Motion ink outlines & forehead bangs!
    if hat_type == "captain_cap":
        create_primitive(f"{name}_HairUnderCap", "sphere", size=1.0, location=(0.0, -0.02, 0.095), scale=(0.445, 0.44, 0.28), parent=head, mat=hair_dark_mat)
        create_primitive(f"{name}_CapCrown", "cylinder", size=1.0, location=(0.0, -0.01, 0.21), rotation=(-0.12, 0, 0), scale=(0.38, 0.40, 0.12), parent=head, mat=navy_mat, outline=0.008)
        create_primitive(f"{name}_CapBand", "cylinder", size=1.0, location=(0.0, 0.0, 0.16), rotation=(-0.12, 0, 0), scale=(0.35, 0.36, 0.045), parent=head, mat=dark_mat)
        create_primitive(f"{name}_CapVisor", "cube", size=1.0, location=(0.0, 0.21, 0.13), rotation=(0.15, 0, 0), scale=(0.24, 0.15, 0.018), parent=head, mat=dark_mat, outline=0.004)
        create_primitive(f"{name}_CapBadge", "cylinder", size=1.0, location=(0.0, 0.19, 0.21), rotation=(1.57, 0, 0), scale=(0.055, 0.055, 0.018), parent=head, mat=gold_mat)
    elif hat_type in ("helmet_white", "helmet_yellow"):
        hmat = cream_mat if hat_type == "helmet_white" else token_mat("helmet_yellow")
        create_primitive(f"{name}_HairUnderHat", "sphere", size=1.0, location=(0.0, -0.015, 0.088), scale=(0.445, 0.442, 0.25), parent=head, mat=hair_dark_mat)
        hh = create_primitive(f"{name}_HardHat", "sphere", size=1.0, location=(0.0, -0.015, 0.165), rotation=(-0.12, 0, 0), scale=(0.474, 0.478, 0.31), parent=head, mat=hmat)
        hh_sub = hh.modifiers.new(name="Subsurf", type="SUBSURF")
        hh_sub.levels = 1
        hh_sub.render_levels = 1
        from .common import add_ink_outline
        add_ink_outline(hh, thickness=0.006)
        create_primitive(f"{name}_HardHatCrest", "cube", size=1.0, location=(0.0, -0.010, 0.282), rotation=(-0.12, 0, 0), scale=(0.082, 0.29, 0.050), parent=head, mat=hmat, bevel=0.012, outline=0.004)
        create_primitive(f"{name}_HardHatBrim", "cylinder", size=1.0, location=(0.0, 0.085, 0.150), rotation=(-0.10, 0, 0), scale=(0.44, 0.45, 0.022), parent=head, mat=hmat, outline=0.004)
    elif hat_type == "helmet_clear_eva":
        # Transparent spherical space helmet keeping face crisp and visible!
        create_primitive(f"{name}_EVAHelmet", "sphere", size=1.0, location=(0.0, 0.0, 0.02), scale=(0.56, 0.56, 0.56), parent=head, mat=glass_mat)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.185, minor_radius=0.022,
            major_segments=32, minor_segments=12,
            location=(0.0, 0.0, -0.19)
        )
        hrim = bpy.context.active_object
        hrim.name = f"{name}_HelmetRim"
        hrim.data.materials.append(gold_mat)
        hrim.parent = head
        bpy.ops.object.shade_smooth()
    elif hat_type == "hair_short_dark":
        create_primitive(f"{name}_HairTop", "sphere", size=1.0, location=(0.0, -0.025, 0.085), scale=(0.445, 0.44, 0.34), parent=head, mat=hair_dark_mat)
    elif hat_type == "hair_bob_brown":
        create_primitive(f"{name}_HairBob", "sphere", size=1.0, location=(0.0, -0.04, 0.06), scale=(0.47, 0.46, 0.40), parent=head, mat=hair_brown_mat)

    if "headset" in accs or "ear_defender" in accs:
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.228, minor_radius=0.014,
            major_segments=32, minor_segments=10,
            location=(0.0, 0.0, 0.02), rotation=(1.5708, 0, 0)
        )
        hb = bpy.context.active_object
        hb.name = f"{name}_HSBand"
        hb.data.materials.append(dark_mat)
        hb.parent = head
        bpy.ops.object.shade_smooth()
        for side, ex in [("L", -0.232), ("R", 0.232)]:
            create_primitive(f"{name}_EarCup_{side}", "cylinder", size=1.0, location=(ex, 0.0, 0.0), rotation=(0, 1.5708, 0), scale=(0.105, 0.105, 0.045), parent=head, mat=dark_mat)
        if "headset" in accs:
            create_primitive(f"{name}_MicBoom", "cube", size=1.0, location=(0.14, 0.13, -0.06), rotation=(0, 0, -0.5), scale=(0.16, 0.015, 0.015), parent=head, mat=dark_mat)

    return {
        "root": root,
        "head": head,
        "torso": torso,
        "arm_l": arms["L"],
        "arm_r": arms["R"],
        "elbow_l": elbows["L"],
        "elbow_r": elbows["R"],
        "hand_l": hands["L"],
        "hand_r": hands["R"],
        "leg_l": hips["L"],
        "leg_r": hips["R"],
        "knee_l": knees["L"],
        "knee_r": knees["R"],
        "eyelids": eyelids,
        "brows": brows,
        "mouth": mouth,
        "teeth": teeth,
        "tongue": tongue,
    }

def animate_character(char, action="idle", start_frame=1, end_frame=90, move=None, beat_frame=None, beat_action=None):
    """Articulated animation library supporting multi-beat pose transitions on spoken keywords."""
    root = char["root"]
    head = char["head"]
    arm_l = char["arm_l"]
    arm_r = char["arm_r"]
    elbow_l = char.get("elbow_l")
    elbow_r = char.get("elbow_r")
    leg_l = char["leg_l"]
    leg_r = char["leg_r"]
    knee_l = char.get("knee_l")
    knee_r = char.get("knee_r")
    eyelids = char.get("eyelids", [])
    brows = char.get("brows", [])
    mouth = char.get("mouth")
    teeth = char.get("teeth")
    tongue = char.get("tongue")

    bx, by, bz = root.get("base_loc", tuple(root.location))
    fps = 30.0
    total_f = max(1, end_frame - start_frame)
    base_act = action
    if not beat_action and beat_frame and action in ("idle", "operate", "head_turn", "talk"):
        beat_action = "point" if action in ("idle", "head_turn") else "react"

    for f in range(start_frame, end_frame + 1, 3):
        t = (f - start_frame) / fps
        u = (f - start_frame) / total_f
        action = beat_action if (beat_frame and beat_action and f >= int(beat_frame)) else base_act

        cur_x, cur_y, cur_z = bx, by, bz
        if move and len(move) >= 2:
            cur_x = move[0][0] + (move[1][0] - move[0][0]) * u
            cur_y = move[0][1] + (move[1][1] - move[0][1]) * u

        el_l_rot = (0.0, 0.0, 0.0)
        el_r_rot = (0.0, 0.0, 0.0)
        kn_l_rot = (0.0, 0.0, 0.0)
        kn_r_rot = (0.0, 0.0, 0.0)
        m_scale = (0.95, 1.0, 0.25)
        brow_dz = 0.0

        if action == "idle":
            cur_z = bz + 0.016 * math.sin(2 * math.pi * 0.65 * t)
            head.rotation_euler = (0.04 * math.sin(2 * math.pi * 0.65 * t), 0.0, 0.06 * math.sin(2 * math.pi * 0.3 * t))
            arm_l.rotation_euler = (0.08, 0.22, 0.0)
            arm_r.rotation_euler = (0.08, -0.22, 0.0)
            el_l_rot = (0.22, 0.0, 0.0)
            el_r_rot = (0.22, 0.0, 0.0)
        elif action == "float":
            cur_z = bz + 0.075 * math.sin(2 * math.pi * 0.38 * t)
            root.rotation_euler.x = math.radians(5.0 * math.sin(2 * math.pi * 0.25 * t))
            root.rotation_euler.y = math.radians(4.0 * math.cos(2 * math.pi * 0.22 * t))
            arm_l.rotation_euler = (0.42 + 0.14 * math.sin(t * 2.0), 0.28, 0.0)
            arm_r.rotation_euler = (0.52 + 0.14 * math.cos(t * 1.8), -0.28, 0.0)
            el_l_rot = (0.55 + 0.12 * math.cos(t * 2.0), 0.0, 0.0)
            el_r_rot = (0.65 + 0.12 * math.sin(t * 1.8), 0.0, 0.0)
            leg_l.rotation_euler.x = 0.18 + 0.16 * math.sin(t * 1.4)
            leg_r.rotation_euler.x = 0.12 - 0.16 * math.sin(t * 1.4)
            kn_l_rot = (-0.38 - 0.12 * math.cos(t * 1.4), 0.0, 0.0)
            kn_r_rot = (-0.32 + 0.12 * math.cos(t * 1.4), 0.0, 0.0)
            head.rotation_euler = (0.05 * math.sin(t * 1.3), 0.0, 0.12 * math.sin(t * 0.8))
        elif action in ("walk", "run"):
            freq = 2.6 if action == "run" else 1.5
            amp = 0.65 if action == "run" else 0.42
            phase = 2 * math.pi * freq * t
            leg_l.rotation_euler.x = amp * math.sin(phase)
            leg_r.rotation_euler.x = -amp * math.sin(phase)
            kn_l_rot = (-max(0.05, 0.55 * math.cos(phase)), 0.0, 0.0)
            kn_r_rot = (-max(0.05, -0.55 * math.cos(phase)), 0.0, 0.0)
            arm_l.rotation_euler = (-0.75 * amp * math.sin(phase), 0.20, 0.0)
            arm_r.rotation_euler = (0.75 * amp * math.sin(phase), -0.20, 0.0)
            el_l_rot = (0.45, 0.0, 0.0)
            el_r_rot = (0.45, 0.0, 0.0)
            cur_z = bz + 0.035 * abs(math.sin(phase))
        elif action == "crouch":
            cur_z = bz - 0.18
            leg_l.rotation_euler.x = 0.45
            leg_r.rotation_euler.x = 0.45
            kn_l_rot = (-0.90, 0.0, 0.0)
            kn_r_rot = (-0.90, 0.0, 0.0)
            arm_r.rotation_euler = (0.6, -0.15, 0.0)
            el_r_rot = (0.65, 0.0, 0.0)
        elif action == "point":
            arm_r.rotation_euler = (1.15, -0.22, 0.0)
            el_r_rot = (0.28, 0.0, 0.0)
            arm_l.rotation_euler = (0.14, 0.22, 0.0)
            el_l_rot = (0.35, 0.0, 0.0)
            head.rotation_euler = (-0.06, 0.0, 0.10 * math.sin(2 * math.pi * 0.4 * t))
        elif action == "talk":
            head.rotation_euler = (0.09 * math.sin(2 * math.pi * 2.1 * t), 0.0, 0.08 * math.sin(2 * math.pi * 0.7 * t))
            arm_r.rotation_euler = (0.32 + 0.16 * math.sin(2 * math.pi * 1.5 * t), -0.24, 0.0)
            el_r_rot = (0.72 + 0.20 * math.sin(2 * math.pi * 1.8 * t), 0.0, 0.0)
            arm_l.rotation_euler = (0.14 + 0.08 * math.cos(2 * math.pi * 1.3 * t), 0.24, 0.0)
            el_l_rot = (0.42, 0.0, 0.0)
            m_scale = (1.05, 1.0, 0.35 + 0.78 * abs(math.sin(2 * math.pi * 2.6 * t)))
        elif action == "react":
            head.rotation_euler = (-0.16, 0.0, 0.05 * math.sin(t * 5.0))
            arm_l.rotation_euler = (0.85, 0.35, 0.0)
            arm_r.rotation_euler = (0.85, -0.35, 0.0)
            el_l_rot = (0.75, 0.0, 0.0)
            el_r_rot = (0.75, 0.0, 0.0)
            cur_z = bz + 0.03 * abs(math.sin(2 * math.pi * 1.2 * t))
            m_scale = (0.72, 1.0, 0.95)
            brow_dz = 0.016
        elif action == "shout":
            head.rotation_euler = (-0.20, 0.0, 0.05 * math.sin(t * 6.0))
            arm_l.rotation_euler = (1.15, 0.30, 0.0)
            arm_r.rotation_euler = (1.15, -0.30, 0.0)
            el_l_rot = (0.50, 0.0, 0.0)
            el_r_rot = (0.50, 0.0, 0.0)
            m_scale = (0.88, 1.0, 1.15)
            brow_dz = 0.018
        elif action == "operate":
            arm_l.rotation_euler = (1.08 + 0.06 * math.sin(t * 3.6), 0.08, 0.0)
            arm_r.rotation_euler = (1.08 + 0.06 * math.cos(t * 3.2), -0.08, 0.0)
            el_l_rot = (0.42 + 0.10 * math.cos(t * 3.6), 0.0, 0.0)
            el_r_rot = (0.42 + 0.10 * math.sin(t * 3.2), 0.0, 0.0)
            head.rotation_euler = (0.16, 0.0, 0.06 * math.sin(t * 1.2))
            brow_dz = -0.006
        elif action == "hold_stopwatch":
            # Hold stopwatch proudly up beside expressive smiling open mouth (qSPLHlrF6DE hq3.jpg)
            head.rotation_euler = (0.06 * math.sin(2 * math.pi * 1.8 * t), 0.0, 0.05 * math.sin(2 * math.pi * 0.7 * t))
            arm_r.rotation_euler = (1.12, -0.22, 0.0)
            el_r_rot = (1.18 + 0.06 * math.sin(2 * math.pi * 1.6 * t), 0.0, 0.0)
            arm_l.rotation_euler = (0.18, 0.24, 0.0)
            el_l_rot = (0.45, 0.0, 0.0)
            m_scale = (1.08, 1.0, 0.85 + 0.25 * abs(math.sin(2 * math.pi * 2.5 * t)))
        elif action == "wipe_face":
            arm_r.rotation_euler = (1.05, 0.25, 0.0)
            el_r_rot = (1.05 + 0.18 * math.sin(2 * math.pi * 1.3 * t), -0.15, 0.0)
            arm_l.rotation_euler = (0.32, -0.14, 0.0)
            el_l_rot = (0.65, 0.0, 0.0)
            head.rotation_euler = (0.04, 0.0, 0.14 * math.sin(2 * math.pi * 0.9 * t))
            m_scale = (0.85, 1.0, 0.35)
        elif action == "hold_pouch":
            arm_l.rotation_euler = (0.52, -0.18, 0.0)
            arm_r.rotation_euler = (0.65, 0.18, 0.0)
            el_l_rot = (0.98, 0.0, 0.0)
            el_r_rot = (0.95 + 0.08 * math.sin(t * 3.0), 0.0, 0.0)
            head.rotation_euler = (0.12, 0.0, -0.06 * math.sin(t * 1.1))
        elif action == "shower":
            arm_l.rotation_euler = (0.75 + 0.15 * math.sin(t * 2.2), -0.28, 0.0)
            arm_r.rotation_euler = (1.05 + 0.15 * math.cos(t * 2.2), 0.28, 0.0)
            el_l_rot = (0.95, 0.20, 0.0)
            el_r_rot = (0.85, -0.20, 0.0)
            head.rotation_euler = (-0.10, 0.0, 0.10 * math.sin(t * 1.1))
            m_scale = (0.90, 1.0, 0.30)
        elif action == "head_turn":
            head.rotation_euler = (0.0, 0.0, 0.35 * math.sin(2 * math.pi * 0.4 * t))
            el_l_rot = (0.25, 0.0, 0.0)
            el_r_rot = (0.25, 0.0, 0.0)
        elif action == "nod":
            head.rotation_euler = (0.14 * math.sin(2 * math.pi * 1.1 * t), 0.0, 0.06 * math.sin(2 * math.pi * 0.5 * t))
            arm_r.rotation_euler = (0.48, -0.22, 0.0)
            el_r_rot = (0.62, 0.0, 0.0)
            arm_l.rotation_euler = (0.18, 0.24, 0.0)
            el_l_rot = (0.35, 0.0, 0.0)
            m_scale = (1.02, 1.0, 0.35 + 0.55 * abs(math.sin(2 * math.pi * 2.2 * t)))
        elif action == "orbit_walk":
            # Lion-tamer analogy: walks along front-right/back-right arc so BOTH face & central Earth post stay unoccluded!
            phase = 2 * math.pi * 1.6 * t
            ang_orb = -0.90 * u - 0.35  # sweeps beside Earth pedestal (-1.35..-0.45) rather than directly behind it!
            rad_orb = 1.45
            cur_x = rad_orb * math.sin(ang_orb)
            cur_y = rad_orb * math.cos(ang_orb)
            # Local +Y forward points toward (0,0) center post -> at (+Y, -X) look inward & forward!
            root.rotation_euler.z = math.pi - ang_orb
            leg_l.rotation_euler.x = 0.40 * math.sin(phase)
            leg_r.rotation_euler.x = -0.40 * math.sin(phase)
            kn_l_rot = (-max(0.05, 0.5 * math.cos(phase)), 0.0, 0.0)
            kn_r_rot = (-max(0.05, -0.5 * math.cos(phase)), 0.0, 0.0)
            arm_l.rotation_euler = (0.35, 0.24, 0.0)
            arm_r.rotation_euler = (0.72, -0.22, 0.0)
            el_l_rot = (0.42, 0.0, 0.0)
            el_r_rot = (0.48, 0.0, 0.0)
            cur_z = bz + 0.03 * abs(math.sin(phase))
            head.rotation_euler = (0.04 * math.sin(t * 2.0), 0.0, 0.0)
            m_scale = (1.0, 1.0, 0.35 + 0.5 * abs(math.sin(2 * math.pi * 2.0 * t)))

        root.location = (cur_x, cur_y, cur_z)
        root.keyframe_insert(data_path="location", frame=f)
        root.keyframe_insert(data_path="rotation_euler", frame=f)
        head.keyframe_insert(data_path="rotation_euler", frame=f)
        arm_l.keyframe_insert(data_path="rotation_euler", frame=f)
        arm_r.keyframe_insert(data_path="rotation_euler", frame=f)
        leg_l.keyframe_insert(data_path="rotation_euler", frame=f)
        leg_r.keyframe_insert(data_path="rotation_euler", frame=f)
        if elbow_l:
            elbow_l.rotation_euler = el_l_rot
            elbow_l.keyframe_insert(data_path="rotation_euler", frame=f)
        if elbow_r:
            elbow_r.rotation_euler = el_r_rot
            elbow_r.keyframe_insert(data_path="rotation_euler", frame=f)
        if knee_l:
            knee_l.rotation_euler = kn_l_rot
            knee_l.keyframe_insert(data_path="rotation_euler", frame=f)
        if knee_r:
            knee_r.rotation_euler = kn_r_rot
            knee_r.keyframe_insert(data_path="rotation_euler", frame=f)
        if mouth:
            mouth.scale = m_scale
            mouth.keyframe_insert(data_path="scale", frame=f)
        show_inside = m_scale[2] > 0.48
        if teeth:
            teeth.scale = (1.0, 1.0, 1.0) if show_inside else (0.001, 0.001, 0.001)
            teeth.keyframe_insert(data_path="scale", frame=f)
        if tongue:
            tongue.scale = (1.0, 1.0, 1.0) if show_inside else (0.001, 0.001, 0.001)
            tongue.keyframe_insert(data_path="scale", frame=f)
        for br in brows:
            br.location.z = 0.068 + brow_dz
            br.keyframe_insert(data_path="location", frame=f)

    # Periodic natural blink every ~3.5 seconds (1.0 = normal half-lid, 2.2 = closed blink!)
    if eyelids:
        blink_frames = [int(start_frame + k * 3.5 * fps) for k in range(1, 5) if start_frame + k * 3.5 * fps < end_frame - 4]
        if not blink_frames and total_f > 35:
            blink_frames = [start_frame + total_f // 2]
        for bf in blink_frames:
            for lid in eyelids:
                lid.scale.z = 1.0
                lid.keyframe_insert(data_path="scale", frame=bf - 2)
                lid.scale.z = 2.2
                lid.keyframe_insert(data_path="scale", frame=bf)
                lid.scale.z = 1.0
                lid.keyframe_insert(data_path="scale", frame=bf + 3)
