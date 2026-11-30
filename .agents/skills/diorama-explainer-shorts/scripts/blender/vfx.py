import bpy
import math
from .common import token_mat, create_primitive

def create_smoke_puff(location=(0, 0, 0), scale_start=0.08, scale_end=0.35, start_frame=1, end_frame=60):
    """Low-poly stylized vapor/steam puff expanding and rising using ToonLit soap_foam."""
    smoke_mat = token_mat("soap_foam", alpha=0.55, roughness=0.9)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.5, location=location)
    puff = bpy.context.active_object
    puff.name = "Vapor_Puff"
    puff.data.materials.append(smoke_mat)
    bpy.ops.object.shade_smooth()

    puff.location = location
    puff.scale = (scale_start, scale_start, scale_start)
    puff.keyframe_insert(data_path="scale", frame=start_frame)
    puff.keyframe_insert(data_path="location", frame=start_frame)

    puff.location = (location[0], location[1], location[2] + 0.65)
    puff.scale = (scale_end, scale_end, scale_end)
    puff.keyframe_insert(data_path="scale", frame=end_frame)
    puff.keyframe_insert(data_path="location", frame=end_frame)
    return puff

def create_instanced_molecules(start_loc=(0, 0, 1.0), end_loc=(0, 1.0, 1.5), count=10, start_frame=1, end_frame=100):
    """Instanced water vapor molecules drifting toward dehumidifier suction fan (FASE F4)."""
    m_water = token_mat("water_bright")
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.028, location=start_loc)
    proto = bpy.context.active_object
    proto.name = "Molecule_Proto"
    proto.data.materials.append(m_water)
    mesh_data = proto.data

    objs = [proto]
    for i in range(1, count):
        inst = bpy.data.objects.new(f"Molecule_Inst_{i:02d}", mesh_data)
        bpy.context.collection.objects.link(inst)
        objs.append(inst)

    for i, obj in enumerate(objs):
        ox = ((i % 3) - 1) * 0.22
        oy = ((i // 3) % 3 - 1) * 0.16
        oz = ((i * 37) % 5 - 2) * 0.10
        p0 = (start_loc[0] + ox, start_loc[1] + oy, start_loc[2] + oz)
        p1 = (end_loc[0] + ox * 0.15, end_loc[1], end_loc[2] + oz * 0.15)
        obj.location = p0
        obj.scale = (1.0, 1.0, 1.0)
        obj.keyframe_insert(data_path="location", frame=start_frame)
        obj.keyframe_insert(data_path="scale", frame=start_frame)

        obj.location = p1
        obj.scale = (0.35, 0.35, 0.35)
        obj.keyframe_insert(data_path="location", frame=end_frame)
        obj.keyframe_insert(data_path="scale", frame=end_frame)
    return objs

def create_flash(location=(0, 0, 0), color=(1.0, 0.45, 0.18), energy=120.0, frame=45, duration_frames=4):
    """2-4 frame short-circuit / ignition flash lighting nearby props (FASE F4)."""
    bpy.ops.object.light_add(type="POINT", location=location)
    light = bpy.context.active_object
    light.name = "Flash_VFX"
    light.data.color = color

    light.data.energy = 0.0
    light.data.keyframe_insert(data_path="energy", frame=max(1, frame - 2))
    light.data.energy = energy
    light.data.keyframe_insert(data_path="energy", frame=frame)
    light.data.energy = 0.0
    light.data.keyframe_insert(data_path="energy", frame=frame + duration_frames)
    return light


def create_flow_arrow(start_loc=(0, 0, 1.0), end_loc=(0, 0, 1.6), token="livery_gold", start_frame=1, end_frame=90, name="Flow_Arrow"):
    """3D in-world infographic arrow (shaft + cone tip) pulsing gently along force/flow direction."""
    import mathutils
    mat = token_mat(token, rim=0.28)
    s = mathutils.Vector(start_loc)
    e = mathutils.Vector(end_loc)
    vec = e - s
    length = max(0.15, vec.length)
    mid = (s + e) * 0.5
    quat = vec.normalized().to_track_quat("Z", "Y")
    rot_e = quat.to_euler()

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=tuple(mid))
    root = bpy.context.active_object
    root.name = name
    root.rotation_euler = rot_e

    shaft = create_primitive(f"{name}_Shaft", "cylinder", size=1.0, location=(0, 0, -length * 0.15), scale=(0.08, 0.08, length * 0.65), parent=root, mat=mat, outline=0.012)
    create_primitive(f"{name}_Head", "cone", size=1.0, location=(0, 0, length * 0.32), scale=(0.26, 0.26, 0.28), parent=root, mat=mat, outline=0.012)

    for f in range(start_frame, end_frame + 1, 8):
        t = (f - start_frame) / 30.0
        step = 0.06 * math.sin(2 * math.pi * 1.4 * t)
        offset = vec.normalized() * step
        root.location = (mid.x + offset.x, mid.y + offset.y, mid.z + offset.z)
        root.keyframe_insert(data_path="location", frame=f)
    return root


def create_shock_ring(location=(0, 0, 0.04), token="emissive_warm", start_frame=30, duration_frames=24, max_scale=2.2):
    """Expanding ground/impact pressure ring triggered on beat_frame."""
    mat = token_mat(token, alpha=0.72, rim=0.25)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.5, minor_radius=0.045, major_segments=24, minor_segments=8, location=location)
    ring = bpy.context.active_object
    ring.name = f"ShockRing_{start_frame}"
    ring.data.materials.append(mat)
    bpy.ops.object.shade_smooth()

    ring.scale = (0.05, 0.05, 0.05)
    ring.keyframe_insert(data_path="scale", frame=max(1, start_frame - 1))
    ring.scale = (max_scale, max_scale, 0.35)
    ring.keyframe_insert(data_path="scale", frame=start_frame + duration_frames)
    ring.scale = (0.01, 0.01, 0.01)
    ring.keyframe_insert(data_path="scale", frame=start_frame + duration_frames + 2)
    return ring


def create_spark_burst(location=(0, 0, 0.12), start_frame=30, count=6):
    """Stylized low-poly thermal spark streaks bursting on high-speed tire contact or ignition."""
    mat = token_mat("emissive_warm", rim=0.3)
    objs = []
    for i in range(count):
        ang = i * (2.0 * math.pi / max(1, count)) + 0.3
        sp = create_primitive(f"Spark_{start_frame}_{i}", "cube", size=0.055, location=location, rotation=(0.2, 0.3, ang), scale=(2.2, 0.45, 0.45), mat=mat)
        sp.scale = (0.01, 0.01, 0.01)
        sp.keyframe_insert(data_path="location", frame=max(1, start_frame - 1))
        sp.keyframe_insert(data_path="scale", frame=max(1, start_frame - 1))

        sp.scale = (2.4, 0.5, 0.5)
        sp.location = (location[0] + 0.25 * math.cos(ang), location[1] + 0.25 * math.sin(ang), location[2] + 0.14)
        sp.keyframe_insert(data_path="location", frame=start_frame + 4)
        sp.keyframe_insert(data_path="scale", frame=start_frame + 4)

        sp.scale = (0.01, 0.01, 0.01)
        sp.location = (location[0] + 0.72 * math.cos(ang), location[1] + 0.72 * math.sin(ang), location[2] + 0.35)
        sp.keyframe_insert(data_path="location", frame=start_frame + 14)
        sp.keyframe_insert(data_path="scale", frame=start_frame + 14)
        objs.append(sp)
    return objs
