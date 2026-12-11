import bpy
import json
import math
import os

_BIBLE_CACHE = None

def get_style_bible():
    """Load Style Bible JSON (CWD assets/ -> repo assets/ -> skill bundled assets/)."""
    global _BIBLE_CACHE
    if _BIBLE_CACHE is None:
        here = os.path.dirname(os.path.abspath(__file__))
        skill_root = os.path.abspath(os.path.join(here, "..", ".."))
        repo_root = os.path.abspath(os.path.join(here, "..", "..", "..", "..", ".."))
        candidates = [
            os.path.abspath(os.path.join("assets", "style_bible.json")),
            os.path.join(repo_root, "assets", "style_bible.json"),
            os.path.join(skill_root, "assets", "style_bible.json"),
        ]
        bible_path = next((p for p in candidates if os.path.exists(p)), candidates[-1])
        with open(bible_path, "r", encoding="utf-8") as f:
            _BIBLE_CACHE = json.load(f)
    return _BIBLE_CACHE

def hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip('#')
    if len(hex_str) == 6:
        r, g, b = tuple(int(hex_str[i:i+2], 16) / 255.0 for i in (0, 2, 4))
        # sRGB to Linear conversion
        return (r**2.2, g**2.2, b**2.2, 1.0)
    return (1.0, 1.0, 1.0, 1.0)

def clear_default_materials():
    """Remove unused default Blender materials so only Style Bible materials exist."""
    for m in list(bpy.data.materials):
        if m.name in ("Material", "Dots Stroke") or m.users == 0:
            bpy.data.materials.remove(m)

def get_or_create_toonlit_group():
    """Single shared ToonLit shader node group: 2-tone stepped ramp + thin rim + optional emissive/alpha."""
    grp = bpy.data.node_groups.get("ToonLit")
    if grp is not None:
        return grp

    grp = bpy.data.node_groups.new("ToonLit", "ShaderNodeTree")
    iface = grp.interface
    iface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    def add_in(name, stype, default):
        s = iface.new_socket(name=name, in_out="INPUT", socket_type=stype)
        s.default_value = default
        return s

    add_in("Lit Color", "NodeSocketColor", (0.8, 0.7, 0.6, 1.0))
    add_in("Shadow Color", "NodeSocketColor", (0.4, 0.3, 0.25, 1.0))
    add_in("Roughness", "NodeSocketFloat", 0.85)
    add_in("Rim Strength", "NodeSocketFloat", 0.14)
    add_in("Emissive Color", "NodeSocketColor", (0.0, 0.0, 0.0, 1.0))
    add_in("Emissive Strength", "NodeSocketFloat", 0.0)
    add_in("Alpha", "NodeSocketFloat", 1.0)

    nodes = grp.nodes
    links = grp.links

    n_in = nodes.new("NodeGroupInput")
    n_out = nodes.new("NodeGroupOutput")

    # Crisp noise-free diffuse cel receiver (Specular=0 eliminates EEVEE speckle grain on spherical faces!)
    bsdf = nodes.new("ShaderNodeBsdfDiffuse")
    bsdf.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.90

    s2rgb = nodes.new("ShaderNodeShaderToRGB")
    links.new(bsdf.outputs["BSDF"], s2rgb.inputs["Shader"])

    lum = nodes.new("ShaderNodeRGBToBW")
    links.new(s2rgb.outputs["Color"], lum.inputs["Color"])

    # Clean 2-tone cel ramp matching Story Motion crisp comic diorama shadows
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.16
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.22
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    links.new(lum.outputs["Val"], ramp.inputs["Fac"])

    mix_tone = nodes.new("ShaderNodeMix")
    mix_tone.data_type = "RGBA"
    links.new(ramp.outputs["Color"], mix_tone.inputs["Factor"])
    links.new(n_in.outputs["Shadow Color"], mix_tone.inputs[6])  # A
    links.new(n_in.outputs["Lit Color"], mix_tone.inputs[7])     # B

    # Thin silhouette rim
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.22
    rim_pow = nodes.new("ShaderNodeMath")
    rim_pow.operation = "POWER"
    rim_pow.inputs[1].default_value = 4.0
    links.new(lw.outputs["Facing"], rim_pow.inputs[0])

    rim_mul = nodes.new("ShaderNodeMath")
    rim_mul.operation = "MULTIPLY"
    links.new(rim_pow.outputs["Value"], rim_mul.inputs[0])
    links.new(n_in.outputs["Rim Strength"], rim_mul.inputs[1])

    mix_rim = nodes.new("ShaderNodeMix")
    mix_rim.data_type = "RGBA"
    mix_rim.blend_type = "ADD"
    mix_rim.inputs[7].default_value = (1.0, 0.95, 0.85, 1.0)
    links.new(rim_mul.outputs["Value"], mix_rim.inputs["Factor"])
    links.new(mix_tone.outputs[2], mix_rim.inputs[6])

    # Add optional emissive color * strength
    em_vec = nodes.new("ShaderNodeVectorMath")
    em_vec.operation = "SCALE"
    links.new(n_in.outputs["Emissive Color"], em_vec.inputs[0])
    links.new(n_in.outputs["Emissive Strength"], em_vec.inputs["Scale"])

    add_em = nodes.new("ShaderNodeVectorMath")
    add_em.operation = "ADD"
    links.new(mix_rim.outputs[2], add_em.inputs[0])
    links.new(em_vec.outputs["Vector"], add_em.inputs[1])

    em_shader = nodes.new("ShaderNodeEmission")
    em_shader.inputs["Strength"].default_value = 1.0
    links.new(add_em.outputs["Vector"], em_shader.inputs["Color"])

    # Alpha transparency mix (for clear glass helmet / liquid highlights)
    transp = nodes.new("ShaderNodeBsdfTransparent")
    mix_alpha = nodes.new("ShaderNodeMixShader")
    links.new(n_in.outputs["Alpha"], mix_alpha.inputs["Fac"])
    links.new(transp.outputs["BSDF"], mix_alpha.inputs[1])
    links.new(em_shader.outputs["Emission"], mix_alpha.inputs[2])

    links.new(mix_alpha.outputs["Shader"], n_out.inputs["Shader"])
    return grp

def token_mat(token_name, mat_name=None, alpha=1.0, rim=0.14, roughness=0.85):
    """Create or fetch a ToonLit material driven exclusively by Style Bible hex tokens."""
    bible = get_style_bible()
    pal = bible["palette"]
    entry = pal.get(token_name)
    if entry is None:
        raise ValueError(f"Style Bible token '{token_name}' does not exist in palette!")

    if isinstance(entry, str):
        lit_hex = entry
        c = hex_to_rgb(lit_hex)
        shad_c = (c[0] * 0.48, c[1] * 0.42, c[2] * 0.38, 1.0)
        is_em = False
        em_str = 0.0
    else:
        lit_hex = entry["lit"]
        shad_c = hex_to_rgb(entry.get("shadow", lit_hex))
        is_em = bool(entry.get("emissive", False))
        em_str = float(entry.get("strength", 3.0)) if is_em else 0.0

    mname = mat_name or f"TL_{token_name}_{alpha:.2f}"
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat

    mat = bpy.data.materials.new(name=mname)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    grp_node = nodes.new("ShaderNodeGroup")
    grp_node.node_tree = get_or_create_toonlit_group()
    lit_c = hex_to_rgb(lit_hex)
    grp_node.inputs["Lit Color"].default_value = lit_c
    grp_node.inputs["Shadow Color"].default_value = shad_c
    grp_node.inputs["Roughness"].default_value = roughness
    grp_node.inputs["Rim Strength"].default_value = 0.0 if is_em else rim
    grp_node.inputs["Emissive Color"].default_value = lit_c if is_em else (0, 0, 0, 1)
    grp_node.inputs["Emissive Strength"].default_value = em_str
    grp_node.inputs["Alpha"].default_value = alpha

    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(grp_node.outputs["Shader"], out.inputs["Surface"])

    if alpha < 0.99 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat

def get_outline_mat():
    """Backface-culled dark outline material for character heads only (Style Bible B5)."""
    mname = "TL_Head_Outline"
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat
    bible = get_style_bible()
    col = hex_to_rgb(bible["palette"]["outline_dark"])
    mat = bpy.data.materials.new(name=mname)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = col
    em.inputs["Strength"].default_value = 1.0
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat

def get_contact_shadow_mat():
    """Smooth radial gradient neutral black alpha plane material (no brown/gold tint, zero noise)."""
    mname = "TL_Contact_Shadow"
    mat = bpy.data.materials.get(mname)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=mname)
    mat.use_nodes = True
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    tex = nodes.new("ShaderNodeTexCoord")
    grad = nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    links.new(tex.outputs["Object"], grad.inputs["Vector"])

    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.72
    links.new(grad.outputs["Fac"], mul.inputs[0])

    transp = nodes.new("ShaderNodeBsdfTransparent")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    mix_sh = nodes.new("ShaderNodeMixShader")
    links.new(mul.outputs["Value"], mix_sh.inputs["Fac"])
    links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    links.new(em.outputs["Emission"], mix_sh.inputs[2])

    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat

def add_ink_outline(obj, thickness=0.007):
    """Apply uniform scale-invariant comic ink outline (Story Motion cel-diorama look)."""
    if not obj or obj.type != "MESH" or thickness <= 0.0:
        return
    outline_mat = get_outline_mat()
    if len(obj.data.materials) == 0:
        return
    # Bake non-uniform object scale into vertices first so Solidify thickness is true uniform meters!
    if any(abs(s - 1.0) > 1e-4 for s in obj.scale):
        prev_active = bpy.context.view_layer.objects.active
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.select_set(False)
        if prev_active:
            bpy.context.view_layer.objects.active = prev_active
    obj.data.materials.append(outline_mat)
    mod = obj.modifiers.new(name="InkOutline", type="SOLIDIFY")
    mod.thickness = float(thickness)
    mod.offset = 1.0
    mod.use_rim = False
    mod.use_flip_normals = True
    mod.material_offset = len(obj.data.materials) - 1

def add_head_outline(head_obj, thickness=0.009):
    """Apply thin flipped-normal dark outline to character head."""
    add_ink_outline(head_obj, thickness=thickness)

def create_contact_shadow(name, location=(0, 0, 0.004), scale_xy=(0.52, 0.36), parent=None):
    """Create a noise-free radial gradient contact shadow plane."""
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (scale_xy[0], scale_xy[1], 1.0)
    obj.data.materials.append(get_contact_shadow_mat())
    if parent:
        obj.parent = parent
    return obj

def make_mat(name, color=None, roughness=0.85, metallic=0.0, emissive=None, emissive_strength=0.0, transmission=0.0, token=None):
    """Compatibility wrapper mapping legacy calls onto ToonLit Style Bible tokens."""
    if token:
        return token_mat(token, mat_name=name, alpha=max(0.15, 1.0 - transmission), roughness=roughness)
    # Map ad-hoc colors to nearest Style Bible token when legacy callers exist
    if emissive_strength > 0:
        return token_mat("emissive_cyan", mat_name=name)
    return token_mat("metal_hull", mat_name=name, alpha=max(0.15, 1.0 - transmission), roughness=roughness)

def create_primitive(name, prim_type, size=1.0, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), parent=None, mat=None, smooth=True, bevel=0.0, outline=0.0):
    if prim_type == 'cube':
        bpy.ops.mesh.primitive_cube_add(size=size, location=location, rotation=rotation, scale=scale)
    elif prim_type == 'cylinder':
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=size/2.0, depth=size, location=location, rotation=rotation, scale=scale)
    elif prim_type == 'sphere':
        bpy.ops.mesh.primitive_uv_sphere_add(radius=size/2.0, segments=36, ring_count=24, location=location, rotation=rotation, scale=scale)
    elif prim_type == 'cone':
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=size/2.0, depth=size, location=location, rotation=rotation, scale=scale)
    elif prim_type == 'plane':
        bpy.ops.mesh.primitive_plane_add(size=size, location=location, rotation=rotation, scale=scale)
    elif prim_type == 'torus':
        bpy.ops.mesh.primitive_torus_add(major_radius=size*0.5, minor_radius=size*0.18, major_segments=44, minor_segments=18, location=location, rotation=rotation)
        bpy.context.active_object.scale = scale

    obj = bpy.context.active_object
    obj.name = name
    if smooth and prim_type in ('cylinder', 'sphere', 'cone', 'torus'):
        bpy.ops.object.shade_smooth()
    if bevel > 0.0 and prim_type == 'cube':
        b = obj.modifiers.new(name="Bevel", type="BEVEL")
        b.width = bevel
        b.segments = 2
    if mat:
        obj.data.materials.append(mat)
    if outline > 0.0:
        add_ink_outline(obj, thickness=outline)
    if parent:
        obj.parent = parent
    return obj
