import bpy
import sys
import os
import json
import math
import glob

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.dirname(HERE)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import blender as B
from blender.common import clear_default_materials, token_mat, create_primitive
from blender.models import build_asset


def _create_cloud_cluster(name, loc, scale, mat, end_frame):
    """Build lush layered flat-bottomed stylized cumulonimbus cloud banks (Story Motion horizon look)."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    root = bpy.context.active_object
    root.name = name
    for idx, (ox, oy, oz, sx, sz) in enumerate([
        (0.0, 0.0, 0.30, 1.85, 1.10),
        (-1.45, 0.15, 0.02, 1.45, 0.88),
        (1.48, -0.12, 0.05, 1.52, 0.92),
        (-0.65, -0.20, 0.65, 1.25, 0.95),
        (0.72, 0.18, 0.58, 1.18, 0.90),
        (-2.55, 0.25, -0.18, 1.05, 0.65),
        (2.60, -0.22, -0.15, 1.10, 0.68),
    ]):
        create_primitive(
            f"{name}_P{idx}", "sphere", size=1.0,
            location=(ox * scale, oy * scale, oz * scale),
            scale=(sx * scale * 1.55, scale * 1.10, sz * scale * 0.95),
            parent=root, mat=mat,
        )
    root.keyframe_insert(data_path="location", frame=1)
    root.location = (loc[0] + 1.4, loc[1], loc[2] + 0.06)
    root.keyframe_insert(data_path="location", frame=end_frame)
    return root


def dress_environment(shot, assets_list, mood, total_frames):
    """Add clustered low-poly clouds, domain-specific ocean/volcanic/lab terrain, or wide studio apron."""
    assets_list = assets_list or []
    aids = {a.get("id", "").upper() for a in assets_list}
    archs = {(a.get("kwargs") or {}).get("archetype", "").upper() for a in assets_list if a.get("id", "").upper() == "PROCEDURAL_PROP"}
    is_flying = any(a.get("id", "").upper() == "AIRLINER" and (a.get("kwargs") or {}).get("flying") for a in assets_list)
    has_suburb = any(k in (shot.get("narration", "") + " " + shot.get("label_events", [{}])[0].get("text", "")).lower() for k in ("pemukiman", "kota", "penduduk", "warga", "perumahan", "darat"))

    is_dry_dock = any((a.get("kwargs") or {}).get("dry_dock") for a in assets_list)
    if "SUBMARINE" in archs and not is_dry_dock:
        # Deep ocean seabed + rising stylized air bubbles (zero airport tarmac!)
        m_sea = token_mat("anchor_dark_teal")
        m_bub = token_mat("water_bright", mat_name="TL_OceanBubble", alpha=0.45, rim=0.15)
        create_primitive("Env_SeaFloor", "cube", size=1.0, location=(0, 6.0, -0.15), scale=(95.0, 95.0, 0.30), mat=m_sea)
        for bi, (bx, by, bz, bs) in enumerate([(-2.2, 2.0, 1.4, 0.16), (2.4, 1.5, 1.8, 0.22), (0.8, 3.2, 2.1, 0.18), (-1.4, 4.0, 2.4, 0.14)]):
            bub = create_primitive(f"Env_Bubble_{bi}", "sphere", size=1.0, location=(bx, by, bz), scale=(bs, bs, bs), mat=m_bub)
            bub.keyframe_insert(data_path="location", frame=1)
            bub.location = (bx + 0.08, by, bz + 0.85)
            bub.keyframe_insert(data_path="location", frame=total_frames)
        return

    # Lush horizon cloud banks + upper cumulus wisps (Story Motion sunset/daylight horizon)
    if mood in ("day", "dawn", "dusk") and "STARFIELD" not in aids and "SPACE_STATION" not in aids and not any((a.get("kwargs") or {}).get("mode") == "console" for a in assets_list):
        c_mat = token_mat("anchor_cream_1" if mood in ("dawn", "dusk") else "aircraft_white", rim=0.10)
        spots = [
            (-16.0, 44.0, 3.8, 2.1),
            (-2.5, 48.0, 4.6, 2.5),
            (13.5, 45.0, 4.1, 2.2),
            (-7.8, 30.0, 9.2, 1.35),
            (8.2, 33.0, 10.2, 1.45),
        ]
        if is_flying:
            spots += [(-6.0, 14.0, -3.5, 1.6), (6.5, 18.0, -4.2, 1.8)]
        for ci, (cx, cy, cz, cs) in enumerate(spots):
            _create_cloud_cluster(f"Env_Cloud_{ci}", (cx, cy, cz), cs, c_mat, total_frames)

    if is_flying:
        m_ground = token_mat("earth_land")
        m_road = token_mat("iss_floor_slate")
        create_primitive("Env_AerialTerrain", "cube", size=1.0, location=(0, 35.0, -22.0), scale=(280.0, 280.0, 0.5), mat=m_ground)
        create_primitive("Env_AerialRoad", "cube", size=1.0, location=(0, 35.0, -21.68), scale=(5.0, 260.0, 0.08), mat=m_road)
        if has_suburb:
            m_house = token_mat("iss_wall_cream")
            m_roof = token_mat("livery_red")
            for hx, hy in [(-6.5, 8.0), (-3.8, 12.5), (4.2, 9.5), (7.0, 14.0), (-5.0, 16.5), (5.5, 18.5)]:
                create_primitive(f"Env_House_{hx}_{hy}", "cube", size=1.0, location=(hx, hy, -21.0), scale=(1.7, 1.5, 1.3), mat=m_house)
                create_primitive(f"Env_Roof_{hx}_{hy}", "cone", size=1.0, location=(hx, hy, -19.95), rotation=(0, 0, 0.785), scale=(1.5, 1.5, 0.8), mat=m_roof)
    elif "VOLCANO" in archs:
        m_basalt = token_mat("anchor_dark_2")
        create_primitive("Env_BasaltPlain", "cube", size=1.0, location=(0, 8.0, -0.08), scale=(95.0, 95.0, 0.16), mat=m_basalt)
    elif "ROCKET_BOOSTER" in archs:
        m_pad = token_mat("iss_floor_slate")
        m_dark = token_mat("metal_dark")
        m_gold = token_mat("livery_gold")
        create_primitive("Env_LaunchApron", "cube", size=1.0, location=(0, 8.0, -0.06), scale=(95.0, 95.0, 0.12), mat=m_pad)
        create_primitive("Env_FlameDeck", "cube", size=1.0, location=(0, 0, 0.08), scale=(3.4, 2.8, 0.16), mat=m_dark)
        create_primitive("Env_PadStripe", "cube", size=1.0, location=(0, -1.48, 0.02), scale=(3.5, 0.22, 0.04), mat=m_gold)
    elif not (aids & {"RUNWAY", "HANGAR_BAY", "MISSION_CONTROL", "ISS_HYGIENE_BAY", "SPACE_STATION", "EARTH", "MOON", "EARTH_MOON_SYSTEM", "STARFIELD", "CARRIER_DECK"}):
        # Seamless wide studio ground deck (gold strip ONLY on outdoor aviation assets!)
        m_pad = token_mat("iss_floor_slate")
        create_primitive("Env_ApronDeck", "cube", size=1.0, location=(0, 8.0, -0.06), scale=(95.0, 95.0, 0.12), mat=m_pad)
        if aids & {"AIRLINER", "LANDING_GEAR", "AIRCRAFT_TIRE", "NITROGEN_CART"}:
            m_trim = token_mat("livery_gold")
            create_primitive("Env_ApronLine", "cube", size=1.0, location=(0, 8.0, -0.002), scale=(0.24, 80.0, 0.012), mat=m_trim)
    elif (aids & {"MOON", "EARTH_MOON_SYSTEM"}) and shot.get("actors") and not any((a.get("kwargs") or {}).get("mode") == "lions_analogy" for a in assets_list):
        # Balanced twilight-blue cosmic presentation stage floor beneath guide + Moon hero
        m_pad = token_mat("moon_mare")
        create_primitive("Env_CosmicStageFloor", "cylinder", size=1.0, location=(0, 0.0, -0.05), scale=(7.2, 7.2, 0.10), mat=m_pad)

def adapt_v1_to_v2(sb):
    """Adapts a v1 storyboard (scenes[]) to v2 format (shots[])."""
    if "shots" in sb and sb["shots"]:
        return sb["shots"]
    shots = []
    for idx, sc in enumerate(sb.get("scenes", [])):
        shots.append({
            "id": f"shot_{idx+1:02d}",
            "duration": sc.get("duration", 4.5),
            "set": sc.get("set", "sky"),
            "palette": sc.get("palette", "day"),
            "narration": sc.get("narration", ""),
            "camera": {"preset": sc.get("camera", "wide_high_angle")},
            "actors": sc.get("actors", []),
            "props": sc.get("props", []),
            "label_events": [{"at": 0.0, "text": sc.get("label", sc.get("title", ""))[:30]}],
        })
    return shots

def animate_registry_asset(asset_res, anim_cfg, start_frame, end_frame):
    """Animate registry asset & its sub-parts cleanly across shot duration."""
    if not anim_cfg:
        return
    root = asset_res["root"]
    parts = asset_res.get("anim_parts", {})
    fps = 30.0

    # 1. Root movement / rotation
    move = anim_cfg.get("move")
    if move and len(move) >= 2:
        p0 = move[0] if len(move[0]) == 3 else (move[0][0], move[0][1], root.location.z)
        p1 = move[1] if len(move[1]) == 3 else (move[1][0], move[1][1], root.location.z)
        root.location = tuple(p0)
        root.keyframe_insert(data_path="location", frame=start_frame)
        root.location = tuple(p1)
        root.keyframe_insert(data_path="location", frame=end_frame)

    rot = anim_cfg.get("rotate")
    if rot and len(rot) >= 2:
        root.rotation_euler.z = math.radians(rot[0])
        root.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        root.rotation_euler.z = math.radians(rot[1])
        root.keyframe_insert(data_path="rotation_euler", frame=end_frame)

    # 2. Named microgravity / mechanism animations
    kind = anim_cfg.get("type")
    if kind == "spin_fan" and "fan" in parts:
        fan = parts["fan"]
        fan.rotation_euler.y = 0.0
        fan.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        fan.rotation_euler.y = math.radians(360.0 * 4.0)
        fan.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    elif kind == "orbit_drops" and "orbit" in parts:
        orb = parts["orbit"]
        bx, by, bz = tuple(root.location)
        for f in range(start_frame, end_frame + 1, 6):
            t = (f - start_frame) / fps
            orb.rotation_euler = (0.3 * math.sin(t * 2.0), 0.2 * math.cos(t * 1.5), t * 1.6)
            orb.keyframe_insert(data_path="rotation_euler", frame=f)
            if not move:
                root.location = (bx, by, bz + 0.04 * math.sin(t * 2.4))
                root.keyframe_insert(data_path="location", frame=f)
    elif kind == "flow_down" and "stream" in parts:
        st = parts["stream"]
        for f in range(start_frame, end_frame + 1, 4):
            t = (f - start_frame) / fps
            st.location.z = -0.18 * ((t * 3.0) % 1.0)
            st.keyframe_insert(data_path="location", frame=f)
    elif kind == "float_bob":
        bx, by, bz = tuple(root.location)
        for f in range(start_frame, end_frame + 1, 6):
            t = (f - start_frame) / fps
            if not move:
                root.location = (bx, by, bz + 0.045 * math.sin(t * 1.8))
                root.keyframe_insert(data_path="location", frame=f)
            root.rotation_euler.y = math.radians(4.0 * math.sin(t * 1.4))
            root.keyframe_insert(data_path="rotation_euler", frame=f)
    elif kind == "wheel_spin":
        targets = parts.get("wheels") or ([parts["wheel"]] if "wheel" in parts else ([parts["tire"]] if "tire" in parts else []))
        for w in targets:
            w.rotation_euler.x = 0.0
            w.keyframe_insert(data_path="rotation_euler", frame=start_frame)
            w.rotation_euler.x = math.radians(-360.0 * 6.0)
            w.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    elif kind in ("touchdown", "gear_compress"):
        bf = max(start_frame + 6, min(end_frame - 8, int(anim_cfg.get("beat_frame") or (start_frame + (end_frame - start_frame) // 2))))
        bogie = parts.get("bogie")
        if bogie:
            bogie.location.z = 0.24
            bogie.keyframe_insert(data_path="location", frame=start_frame)
            bogie.location.z = 0.0
            bogie.keyframe_insert(data_path="location", frame=bf)
            bogie.location.z = -0.09
            bogie.keyframe_insert(data_path="location", frame=bf + 4)
            bogie.location.z = 0.0
            bogie.keyframe_insert(data_path="location", frame=bf + 10)
            bogie.keyframe_insert(data_path="location", frame=end_frame)
        needle = parts.get("needle")
        if needle:
            needle.rotation_euler.z = 0.5
            needle.keyframe_insert(data_path="rotation_euler", frame=start_frame)
            needle.rotation_euler.z = -1.25
            needle.keyframe_insert(data_path="rotation_euler", frame=bf + 6)
        for w in (parts.get("wheels") or []):
            w.rotation_euler.x = 0.0
            w.keyframe_insert(data_path="rotation_euler", frame=bf)
            w.rotation_euler.x = math.radians(-360.0 * 5.0)
            w.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    elif kind == "explode_layers":
        for idx_p, pname in enumerate(("ply_steel", "ply_nylon", "ply_bead")):
            obj = parts.get(pname)
            if obj:
                x0 = obj.location.x
                obj.location.x = x0 + 0.14
                obj.keyframe_insert(data_path="location", frame=start_frame)
                obj.location.x = x0 - 0.10 * (idx_p + 1)
                obj.keyframe_insert(data_path="location", frame=start_frame + max(12, (end_frame - start_frame) // 2))
                obj.keyframe_insert(data_path="location", frame=end_frame)

    # AIRLINER turbofan spinners & wingtip fuel-dump vapor trail animation
    for sp in (parts.get("spinners") or []):
        sp.rotation_euler.y = 0.0
        sp.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        sp.rotation_euler.y = math.radians(360.0 * 6.0)
        sp.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    for idx_v, vp in enumerate(parts.get("vapor_plumes") or []):
        bx, by, bz = tuple(vp.location)
        bsc = tuple(vp.scale)
        for f in range(start_frame, end_frame + 1, 5):
            t = (f - start_frame) / fps
            phase = ((t * 1.8 + (idx_v % 5) * 0.2) % 1.0)
            vp.location = (bx, by - 0.55 * phase, bz - 0.06 * phase)
            vp.scale = (bsc[0] * (0.85 + 0.35 * phase), bsc[1] * (0.9 + 0.3 * phase), bsc[2] * (0.85 + 0.35 * phase))
            vp.keyframe_insert(data_path="location", frame=f)
            vp.keyframe_insert(data_path="scale", frame=f)

    # Modular PROCEDURAL_PROP named part tags (spin / pulse / bob)
    if "spin" in parts:
        sp = parts["spin"]
        sp.rotation_euler.y = 0.0
        sp.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        sp.rotation_euler.y = math.radians(360.0 * 5.0)
        sp.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    if "bob" in parts:
        bb = parts["bob"]
        bx, by, bz = tuple(bb.location)
        for f in range(start_frame, end_frame + 1, 6):
            bb.location = (bx, by, bz + 0.06 * math.sin(2 * math.pi * 1.2 * (f - start_frame) / fps))
            bb.keyframe_insert(data_path="location", frame=f)
    if "pulse" in parts:
        pl = parts["pulse"]
        base_sc = tuple(pl.scale)
        for f in range(start_frame, end_frame + 1, 6):
            k = 1.0 + 0.14 * math.sin(2 * math.pi * 2.0 * (f - start_frame) / fps)
            pl.scale = (base_sc[0] * k, base_sc[1] * k, base_sc[2] * k)
            pl.keyframe_insert(data_path="scale", frame=f)

    # Lunar & Earth-Moon orbital animations (continuous movement every <= 3s!)
    if "libration" in parts:
        lb = parts["libration"]
        for f in range(start_frame, end_frame + 1, 4):
            t = (f - start_frame) / fps
            lb.rotation_euler = (
                math.radians(6.7 + 7.5 * math.sin(2 * math.pi * 0.45 * t)),
                math.radians(4.0 * math.cos(2 * math.pi * 0.45 * t)),
                math.radians(9.0 * math.sin(2 * math.pi * 0.60 * t)),
            )
            lb.keyframe_insert(data_path="rotation_euler", frame=f)
    elif "moon" in parts and "orbit_pivot" not in parts:
        mn = parts["moon"]
        base_rz = mn.rotation_euler.z
        spin_deg = float(anim_cfg.get("spin_deg", 18.0))
        mn.rotation_euler.z = base_rz
        mn.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        mn.rotation_euler.z = base_rz + math.radians(spin_deg)
        mn.keyframe_insert(data_path="rotation_euler", frame=end_frame)

    if "chaos" in parts:
        ch = parts["chaos"]
        for f in range(start_frame, end_frame + 1, 4):
            t = (f - start_frame) / fps
            ch.rotation_euler = (2.1 * t, 1.5 * math.sin(t * 2.2), 2.8 * t)
            ch.keyframe_insert(data_path="rotation_euler", frame=f)
            ch.location.z = 1.55 + 0.12 * math.sin(t * 2.4)
            ch.keyframe_insert(data_path="location", frame=f)

    if "laser" in parts:
        ls = parts["laser"]
        bsc = tuple(ls.scale)
        for f in range(start_frame, end_frame + 1, 4):
            t = (f - start_frame) / fps
            k = 0.75 + 0.45 * abs(math.sin(2 * math.pi * 2.5 * t))
            ls.scale = (bsc[0] * k, bsc[1] * k, bsc[2])
            ls.keyframe_insert(data_path="scale", frame=f)

    if "orbit_pivot" in parts:
        piv = parts["orbit_pivot"]
        ang0 = float(anim_cfg.get("orbit_start_deg", -32.0))
        ang1 = float(anim_cfg.get("orbit_end_deg", 62.0))
        piv.rotation_euler.z = math.radians(ang0)
        piv.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        piv.rotation_euler.z = math.radians(ang1)
        piv.keyframe_insert(data_path="rotation_euler", frame=end_frame)
        if parts.get("earth"):
            eb = parts["earth"]
            eb.rotation_euler.z = 0.0
            eb.keyframe_insert(data_path="rotation_euler", frame=start_frame)
            eb.rotation_euler.z = math.radians(180.0)
            eb.keyframe_insert(data_path="rotation_euler", frame=end_frame)

    if "pivot_sync" in parts and "pivot_norot" in parts:
        ps, pn = parts["pivot_sync"], parts["pivot_norot"]
        ms, mn = parts["moon_sync"], parts["moon_norot"]
        for p_obj in (ps, pn):
            p_obj.rotation_euler.z = math.radians(-30.0)
            p_obj.keyframe_insert(data_path="rotation_euler", frame=start_frame)
            p_obj.rotation_euler.z = math.radians(110.0)
            p_obj.keyframe_insert(data_path="rotation_euler", frame=end_frame)
        # Non-rotating moon counter-rotates against orbit pivot so its red flag keeps pointing fixed +Y!
        mn.rotation_euler.z = math.radians(30.0)
        mn.keyframe_insert(data_path="rotation_euler", frame=start_frame)
        mn.rotation_euler.z = math.radians(-110.0)
        mn.keyframe_insert(data_path="rotation_euler", frame=end_frame)

def assemble_shot_scene(shot, shot_idx, total_frames):
    """Assemble a shot purely from Style Bible lighting, Cast Bible characters, Registry assets, and VFX."""
    mood = shot.get("palette", "day")
    B.setup_lighting(mood=mood)

    # E1: Registry assets list (preferred over legacy set/props)
    beat_f = shot.get("beat_frame")
    assets_list = shot.get("assets")
    dress_environment(shot, assets_list, mood, total_frames)
    if assets_list is not None:
        for idx_a, a in enumerate(assets_list):
            aid = a["id"]
            pos = tuple(a.get("pos", (0, 0, 0)))
            rot_raw = a.get("rot", (0, 0, 0))
            rot = (0, 0, math.radians(rot_raw)) if isinstance(rot_raw, (int, float)) else tuple(math.radians(v) for v in rot_raw)
            sc = float(a.get("scale", 1.0))
            extra = {k: v for k, v in (a.get("kwargs") or {}).items() if k not in ("name", "location", "rotation", "scale", "pos", "rot")}
            res = build_asset(aid, name=f"Asset_{shot_idx}_{idx_a}_{aid}", location=pos, rotation=rot, scale=sc, **extra)
            if "anim" in a:
                anim_cfg = dict(a["anim"])
                if beat_f and "beat_frame" not in anim_cfg:
                    anim_cfg["beat_frame"] = beat_f
                animate_registry_asset(res, anim_cfg, 1, total_frames)
    else:
        # Backward compatibility fallback for legacy v2 storyboards
        B.build_set(set_name=shot.get("set", "airfield"), palette=mood)
        for p in shot.get("props", []):
            ptype = p.get("type", "tire")
            pos = p.get("pos", (0, 0, 0))
            if len(pos) == 2:
                pos = (pos[0], pos[1], 0.0)
            rot = p.get("rot", (0, 0, 0))
            if isinstance(rot, (int, float)):
                rot = (0, 0, math.radians(rot))
            prop_obj = B.create_prop(prop_type=ptype, location=pos, rotation=rot, scale=float(p.get("scale", 1.0)))
            if "anim" in p:
                B.animate_prop(prop_obj, p["anim"], start_frame=1, end_frame=total_frames)

    # Spawn Cast Bible Actors
    for a_idx, a in enumerate(shot.get("actors", [])):
        role = a.get("role", "ASTRONAUT_IVA")
        pos = a.get("pos", (0.0, 0.0, 0.0))
        if len(pos) == 2:
            pos = (pos[0], pos[1], 0.0)
        rot_z = float(a.get("rot", 180.0))
        scale = float(a.get("scale", 1.0))
        hprop = a.get("prop")
        nar_low = shot.get("narration", "").lower()
        act_name = a.get("action", "idle")
        if not hprop and any(k in nar_low for k in ("detik", "kecepatan", "waktu", "sekon")) and act_name in ("talk", "react", "hold_stopwatch"):
            hprop = "stopwatch"
        elif not hprop and role in ("CONTROLLER", "CAPTAIN", "ATC") and act_name in ("operate", "talk"):
            hprop = "tablet"
        if hprop == "stopwatch" and act_name in ("talk", "react"):
            act_name = "hold_stopwatch"
        char_obj = B.create_character(
            name=f"Actor_{shot_idx}_{a_idx}",
            role=role,
            location=pos,
            rotation_z=rot_z,
            scale=scale,
            prop_in_hand=hprop,
        )
        B.animate_character(
            char_obj,
            action=act_name,
            start_frame=1,
            end_frame=total_frames,
            move=a.get("move"),
            beat_frame=beat_f,
            beat_action=a.get("beat_action"),
        )

    # Optional 3D In-World Infographics & beat-synced impacts
    for ig_idx, ig in enumerate(shot.get("infographics", [])):
        itype = ig.get("type", "flow_arrow")
        if itype == "flow_arrow":
            B.vfx.create_flow_arrow(
                start_loc=tuple(ig.get("start", (0, -0.4, 1.5))),
                end_loc=tuple(ig.get("end", (0, 0.3, 1.8))),
                token=ig.get("token", "livery_gold"),
                start_frame=1, end_frame=total_frames,
                name=f"InfoArrow_{shot_idx}_{ig_idx}",
            )
        elif itype == "shock_ring":
            B.vfx.create_shock_ring(
                location=tuple(ig.get("pos", (0, 0, 0.04))),
                token=ig.get("token", "emissive_warm"),
                start_frame=int(ig.get("frame", beat_f or max(8, total_frames // 2))),
            )

    if beat_f and assets_list and any(a.get("id") in ("LANDING_GEAR", "AIRCRAFT_TIRE") for a in assets_list):
        if any((a.get("anim") or {}).get("type") in ("touchdown", "gear_compress", "wheel_spin") for a in assets_list):
            B.vfx.create_shock_ring(location=(0, 0, 0.04), start_frame=int(beat_f), max_scale=1.9)
            B.vfx.create_spark_burst(location=(0, 0, 0.08), start_frame=int(beat_f), count=6)

    # Optional VFX cues
    for vx in shot.get("vfx", []):
        vtype = vx.get("type")
        if vtype == "molecules":
            B.vfx.create_instanced_molecules(
                start_loc=tuple(vx.get("start", (0, -0.3, 1.3))),
                end_loc=tuple(vx.get("end", (0.24, 0.35, 1.54))),
                count=int(vx.get("count", 10)),
                start_frame=1, end_frame=total_frames
            )
        elif vtype == "flash":
            B.vfx.create_flash(
                location=tuple(vx.get("pos", (-1.0, 1.15, 1.5))),
                color=tuple(vx.get("color", (1.0, 0.45, 0.18))),
                energy=float(vx.get("energy", 140.0)),
                frame=int(vx.get("frame", max(5, total_frames // 2))),
                duration_frames=int(vx.get("dur", 4)),
            )
        elif vtype == "vapor":
            for k in range(int(vx.get("count", 3))):
                p0 = vx.get("pos", (0, 0, 1.2))
                B.vfx.create_smoke_puff(
                    location=(p0[0] + (k - 1) * 0.14, p0[1], p0[2] + k * 0.08),
                    start_frame=1 + k * 10, end_frame=min(total_frames, 45 + k * 14)
                )

    # Setup Camera (restricted to Style Bible lenses 28/35/50/85mm)
    cam_cfg = shot.get("camera", {})
    preset = cam_cfg.get("preset", "wide_high_angle") if isinstance(cam_cfg, dict) else str(cam_cfg)
    dolly = cam_cfg.get("dolly") if isinstance(cam_cfg, dict) else None
    target = cam_cfg.get("target") if isinstance(cam_cfg, dict) else None
    lens_mm = cam_cfg.get("lens_mm") if isinstance(cam_cfg, dict) else None
    shake_f = beat_f if (beat_f and any((a.get("anim") or {}).get("type") in ("touchdown", "gear_compress") for a in (assets_list or []))) else cam_cfg.get("shake_frame") if isinstance(cam_cfg, dict) else None
    B.setup_camera(preset=preset, start_frame=1, end_frame=total_frames, custom_pos=dolly, custom_target=target, lens_mm=lens_mm, shake_frame=shake_f)

    clear_default_materials()

def render_shot(shot, shot_idx, out_dir, width, height, fps=30):
    version = bpy.app.version
    eevee_engine = "BLENDER_EEVEE_NEXT" if version >= (4, 2, 0) else "BLENDER_EEVEE"

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = eevee_engine
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    if hasattr(scene, "eevee_next"):
        scene.eevee_next.taa_render_samples = 24
    elif hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = 24

    dur = float(shot.get("duration", 4.0))
    total_frames = max(1, int(round(dur * fps)))
    scene.frame_start = 1
    scene.frame_end = total_frames

    shot_dir = os.path.join(out_dir, f"shot_{shot_idx:02d}")
    os.makedirs(shot_dir, exist_ok=True)
    scene.render.filepath = os.path.join(shot_dir, "frame_")

    assemble_shot_scene(shot, shot_idx, total_frames)

    print(f"\n>>> RENDERING SHOT {shot_idx} ({shot.get('id')}): {shot.get('palette')} | {total_frames} frames ({dur:.2f}s)...")
    bpy.ops.render.render(animation=True)
    print(f">>> SHOT {shot_idx} COMPLETED -> {shot_dir}")

def main():
    argv = sys.argv
    if "--" not in argv:
        print("Usage: blender -b -P build_scene.py -- <storyboard_json> <out_frames_dir> <resolution: 540x960> <fps: 30> [shot_idx]")
        return
    args = argv[argv.index("--") + 1:]
    if len(args) < 2:
        print("Missing required arguments.")
        return

    sb_path = os.path.abspath(args[0])
    out_frames_dir = os.path.abspath(args[1])
    res_str = args[2] if len(args) > 2 else "540x960"
    fps = int(args[3]) if len(args) > 3 else 30
    single_shot_idx = int(args[4]) if len(args) > 4 else None

    w, h = [int(x) for x in res_str.split("x")]
    with open(sb_path, "r", encoding="utf-8") as f:
        sb = json.load(f)

    shots = adapt_v1_to_v2(sb)
    print(f"Loaded storyboard with {len(shots)} shots. Target resolution: {w}x{h} @ {fps}fps")

    for idx, shot in enumerate(shots, 1):
        if single_shot_idx is not None and idx != single_shot_idx:
            continue
        shot_dir = os.path.join(out_frames_dir, f"shot_{idx:02d}")
        dur = float(shot.get("duration", 4.0))
        total_frames = max(1, int(round(dur * fps)))
        existing_frames = len(glob.glob(os.path.join(shot_dir, "frame_*.png")))
        if existing_frames >= total_frames:
            print(f"Shot {idx} already fully rendered ({existing_frames}/{total_frames} frames). Skipping.")
            continue
        render_shot(shot, idx, out_frames_dir, w, h, fps)

    print("\nALL 3D SHOTS RENDERED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
