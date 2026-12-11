import bpy
import math
from .common import get_style_bible, hex_to_rgb

def setup_compositor(scene, mood="day"):
    """Apply balanced ToonLit grading targeting sat [0.36-0.48], lum [0.30-0.42], p5<=0.11, p95 [0.62-0.75] (B-012)."""
    scene.use_nodes = True
    tree = scene.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    rl = nodes.new("CompositorNodeRLayers")
    cb = nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.94, 0.94, 0.94)
    cb.gamma = (1.16, 1.15, 1.14)
    cb.gain = (1.03, 1.01, 0.99)

    hs = nodes.new("CompositorNodeHueSat")
    hs.inputs["Hue"].default_value = 0.5
    hs.inputs["Saturation"].default_value = 0.96 if mood in ("day", "dusk", "dawn", "interior") else 0.72
    hs.inputs["Value"].default_value = 1.05

    curves = nodes.new("CompositorNodeCurveRGB")
    # Keep dark anchor p5<=0.11 without crushing blue sky R-channel, hold lum~0.35 and p95 in [0.62, 0.75]
    c_comb = curves.mapping.curves[3]
    c_comb.points[0].location = (0.0, 0.0)
    c_comb.points.new(0.14, 0.068)
    c_comb.points.new(0.30, 0.42)
    c_comb.points.new(0.68, 0.53)
    c_comb.points[-1].location = (1.0, 0.59)
    curves.mapping.update()

    comp = nodes.new("CompositorNodeComposite")
    links.new(rl.outputs["Image"], cb.inputs["Image"])
    links.new(cb.outputs["Image"], hs.inputs["Image"])
    links.new(hs.outputs["Image"], curves.inputs["Image"])
    links.new(curves.outputs["Image"], comp.inputs["Image"])

def setup_lighting(mood="day"):
    """Fixed Style Bible lighting rig per mood with horizon-only haze <= 25%."""
    bible = get_style_bible()
    rigs = bible["moods"]
    cfg = rigs.get(mood, rigs["day"])
    render_cfg = bible["render"]

    scene = bpy.context.scene
    scene.view_settings.view_transform = render_cfg["view_transform"]
    scene.view_settings.look = render_cfg["look"]
    scene.view_settings.exposure = float(render_cfg.get("exposure", -0.15))

    # Clean shadow quality in EEVEE Next
    if hasattr(scene, "eevee"):
        if hasattr(scene.eevee, "shadow_resolution_scale"):
            scene.eevee.shadow_resolution_scale = 1.0
        if hasattr(scene.eevee, "use_shadows"):
            scene.eevee.use_shadows = True

    if render_cfg.get("compositor_warm_shadows", True):
        setup_compositor(scene, mood=mood)

    # World background with soft horizon gradient (haze_mix <= 0.25, never washing out scene)
    world = scene.world
    if not world:
        world = bpy.data.worlds.new("World")
        scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()

    tex = wnodes.new("ShaderNodeTexCoord")
    sep = wnodes.new("ShaderNodeSeparateXYZ")
    wlinks.new(tex.outputs["Generated"], sep.inputs["Vector"])

    # Crisp horizon gradient band (sky zenith -> rich warm horizon glow like Story Motion sunset/daylight)
    mr = wnodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.02
    mr.inputs["From Max"].default_value = 0.28
    mr.inputs["To Min"].default_value = float(cfg.get("haze_mix", 0.35))
    mr.inputs["To Max"].default_value = 0.0
    mr.clamp = True
    wlinks.new(sep.outputs["Z"], mr.inputs["Value"])

    mix = wnodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = hex_to_rgb(cfg["sky"])
    mix.inputs[7].default_value = hex_to_rgb(cfg["horizon_haze"])
    wlinks.new(mr.outputs["Result"], mix.inputs["Factor"])

    bg = wnodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.85
    wlinks.new(mix.outputs[2], bg.inputs["Color"])

    out = wnodes.new("ShaderNodeOutputWorld")
    wlinks.new(bg.outputs["Background"], out.inputs["Surface"])

    # Warm Key Sun (low-angle crisp directional shadow)
    bpy.ops.object.light_add(type="SUN", location=(10, -10, 12))
    sun = bpy.context.active_object
    sun.name = "Key_Sun"
    sun.data.energy = float(cfg["sun_energy"])
    sun.data.color = hex_to_rgb(cfg["sun_color"])[:3]
    sun.data.angle = math.radians(float(cfg.get("sun_angle_deg", 2.2)))
    rot_deg = cfg["sun_rot_deg"]
    sun.rotation_euler = tuple(math.radians(d) for d in rot_deg)

    # Subtle Cool/Balanced Fill Sun (kept low so shadows remain deep)
    bpy.ops.object.light_add(type="SUN", location=(-10, 10, 10))
    fill = bpy.context.active_object
    fill.name = "Fill_Sun"
    fill.data.energy = float(cfg["fill_energy"])
    fill.data.color = hex_to_rgb(cfg["fill_color"])[:3]
    fill.data.angle = math.radians(8.0)
    fill.rotation_euler = (
        math.radians(rot_deg[0] + 20),
        math.radians(-rot_deg[1]),
        math.radians(rot_deg[2] + 160),
    )

    # Warm 2700K Pendant Point Light for interior / dusk / night
    pend_energy = float(cfg.get("pendant_energy", 0.0))
    if pend_energy > 0.0:
        bpy.ops.object.light_add(type="POINT", location=(0, 0, 2.55))
        pend = bpy.context.active_object
        pend.name = "Pendant_Warm"
        pend.data.energy = pend_energy
        pend.data.color = hex_to_rgb("#FFB866")[:3]
        pend.data.shadow_soft_size = 0.35

    # Silhouette Back-Rim Accent (unshadowed so diorama heroes pop off background)
    bpy.ops.object.light_add(type="POINT", location=(-2.4, 3.4, 2.6))
    rim = bpy.context.active_object
    rim.name = "Rim_Accent"
    rim.data.energy = 110.0 if mood in ("night", "space", "dusk") else 75.0
    rim.data.color = hex_to_rgb("#7BE8FF" if mood in ("space", "night") else "#FFD68A")[:3]
    rim.data.use_shadow = False
