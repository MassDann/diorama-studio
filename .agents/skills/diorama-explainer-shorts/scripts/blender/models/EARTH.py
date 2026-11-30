import bpy
from ..common import get_style_bible, hex_to_rgb, get_or_create_toonlit_group, create_primitive, token_mat

def _build_earth_toon_mat():
    """Procedural 2-tone ToonLit Earth material using 3D Noise for continents & clouds (zero image textures)."""
    mname = "TL_EARTH_PROCEDURAL"
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat

    bible = get_style_bible()
    pal = bible["palette"]
    mat = bpy.data.materials.new(name=mname)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    tex = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.22
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.48
    links.new(tex.outputs["Object"], noise.inputs["Vector"])

    # Land mask
    land_ramp = nodes.new("ShaderNodeValToRGB")
    land_ramp.color_ramp.elements[0].position = 0.49
    land_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    land_ramp.color_ramp.elements[1].position = 0.52
    land_ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(noise.outputs["Fac"], land_ramp.inputs["Fac"])

    # Cloud swirl noise (broad sweeping clouds)
    c_noise = nodes.new("ShaderNodeTexNoise")
    c_noise.inputs["Scale"].default_value = 0.34
    c_noise.inputs["Detail"].default_value = 2.5
    links.new(tex.outputs["Object"], c_noise.inputs["Vector"])
    c_ramp = nodes.new("ShaderNodeValToRGB")
    c_ramp.color_ramp.elements[0].position = 0.59
    c_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    c_ramp.color_ramp.elements[1].position = 0.65
    c_ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(c_noise.outputs["Fac"], c_ramp.inputs["Fac"])

    def mix_cols(lit_a, lit_b, fac_sock):
        m = nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.inputs[6].default_value = lit_a
        m.inputs[7].default_value = lit_b
        links.new(fac_sock, m.inputs["Factor"])
        return m

    lit_ocean_land = mix_cols(hex_to_rgb(pal["earth_ocean"]["lit"]), hex_to_rgb(pal["earth_land"]["lit"]), land_ramp.outputs["Color"])
    lit_final = mix_cols(lit_ocean_land.outputs[2] if False else (0,0,0,1), hex_to_rgb(pal["earth_cloud"]["lit"]), c_ramp.outputs["Color"])
    links.new(lit_ocean_land.outputs[2], lit_final.inputs[6])

    sh_ocean_land = mix_cols(hex_to_rgb(pal["earth_ocean"]["shadow"]), hex_to_rgb(pal["earth_land"]["shadow"]), land_ramp.outputs["Color"])
    sh_final = mix_cols((0,0,0,1), hex_to_rgb(pal["earth_cloud"]["shadow"]), c_ramp.outputs["Color"])
    links.new(sh_ocean_land.outputs[2], sh_final.inputs[6])

    grp = nodes.new("ShaderNodeGroup")
    grp.node_tree = get_or_create_toonlit_group()
    links.new(lit_final.outputs[2], grp.inputs["Lit Color"])
    links.new(sh_final.outputs[2], grp.inputs["Shadow Color"])
    grp.inputs["Rim Strength"].default_value = 0.25

    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(grp.outputs["Shader"], out.inputs["Surface"])
    return mat

def build(name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=1.0, **kwargs):
    """Low-poly orbital Earth (<=500 tris) with procedural continents, clouds, and translucent blue atmosphere rim."""
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
    root = bpy.context.active_object
    root.name = name or "Asset_EARTH"
    root.rotation_euler = rotation
    root.scale = (scale, scale, scale)

    # 16 segments x 10 rings = 288 tris + atmosphere rim 12 x 8 = 168 tris -> total 456 tris <= 500 bg budget
    bpy.ops.mesh.primitive_uv_sphere_add(radius=10.0, segments=16, ring_count=10, location=(0, 0, 0))
    sphere = bpy.context.active_object
    sphere.name = "Earth_Body"
    sphere.parent = root
    bpy.ops.object.shade_smooth()
    sphere.data.materials.append(_build_earth_toon_mat())

    # Translucent sky-blue atmospheric Fresnel halo shell
    m_atmos = token_mat("water_bright", mat_name="TL_Earth_Atmos", alpha=0.14, rim=0.95, roughness=0.2)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=10.35, segments=12, ring_count=8, location=(0, 0, 0))
    atmo = bpy.context.active_object
    atmo.name = "Earth_Atmosphere"
    atmo.parent = root
    bpy.ops.object.shade_smooth()
    atmo.data.materials.append(m_atmos)

    return {"root": root, "anim_parts": {"planet": sphere, "atmosphere": atmo}}
