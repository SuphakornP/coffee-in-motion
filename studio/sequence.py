"""Create the editable Coffee in Motion scene and render its two camera passes.

Blender --background --factory-startup --python sequence.py -- --build --render
Use --frames 0,32,58,89,115 to render selected frames only.
"""

import argparse
import math
import platform
import random
import shutil
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

STUDIO = Path(__file__).resolve().parent
PUBLIC = STUDIO.parent / "public"
sys.dont_write_bytecode = True
sys.path.insert(0, str(STUDIO))
from roast import build_bean

SCENE_FILE = STUDIO / "Coffee in Motion.blend"
CHAPTERS = {"beans": 0, "grind": 33, "prepare": 53, "drip": 88, "sip": 117}
PROFILES = {"desktop": (1000, 750), "portrait": (702, 780)}
Y_AXIS = (0, 1, 0)


def smooth(f, start, finish):
    t = min(1, max(0, (f - start) / (finish - start)))
    return t * t * (3 - 2 * t)


def between(first, second, t):
    return first + (second - first) * t


def track(timeline, f):
    result = timeline[0][1]
    for (start, first), (end, second) in zip(timeline, timeline[1:]):
        result += (second - first) * smooth(f, start, end)
    return result


def set_pose(obj, f, loc=None, rot=None, size=None):
    for field, value in (("location", loc), ("rotation_euler", rot), ("scale", size)):
        if value is not None:
            setattr(obj, field, value)
            obj.keyframe_insert(data_path=field, frame=f, group=obj.name)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, pos, aim, energy, color, width, height):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape = "RECTANGLE"
    lamp.size, lamp.size_y = width, height
    lamp.energy, lamp.color = energy, color
    obj = bpy.data.objects.new(name, lamp)
    bpy.context.collection.objects.link(obj)
    obj.location = pos
    look_at(obj, aim)


def configure_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, 119
    scene.render.fps = 24
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 7
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.transmission_bounces = 5
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.film_transparent = True
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.quality = 88
    scene.view_settings.view_transform = "AgX"
    world = scene.world = bpy.data.worlds.new("Warm studio daylight")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.73, 0.64, 0.52, 1)
    bg.inputs[1].default_value = 0.42
    area("West-facing window", (-4, -4.5, 7), (0, 0, 1.6), 575, (1, .84, .66), 4.5, 3.7)
    area("Tall white card", (3.7, -.7, 5.7), (0, 0, 2), 320, (.91, .94, 1), 1.3, 4.8)
    area("Sunlit rim", (-2.7, 3.5, 5.5), (0, 0, 2), 690, (1, .79, .56), 2.9, 2.2)
    area("Front bounce", (1.2, -6.2, 2.3), (0, 0, 2), 68, (1, .90, .77), 4, 2)
    for frame, name in [(0, "Beans"), (22, "Grind"), (44, "Prepare"), (68, "Drip"), (101, "Sip")]:
        scene.timeline_markers.new(name, frame=frame)
    return scene


def camera_pass(profile):
    data = bpy.data.cameras.new(profile.title() + " studio lens")
    data.type = "ORTHO"
    obj = bpy.data.objects.new(profile.title() + " camera", data)
    bpy.context.collection.objects.link(obj)
    portrait = profile == "portrait"
    for f in range(120):
        vertical = track([(0, 3.36), (5, 3.36), (20, 1.86), (26, 1.54), (39, 1.52),
                          (45, 1.57), (52, 2.19), (64, 1.58), (72, 1.82), (97, 1.79),
                          (105, 1.22), (112, 1.05), (119, 1.31)], f)
        horizontal = track([(0, 0), (40, 0), (48, -.08), (61, -.18),
                            (69, 0), (79, .73), (96, .73), (105, -.55), (119, -1.54)], f)
        size = track([(0, 2.70), (4, 2.70), (13, 3.68), (24, 4.6), (39, 4.35),
                      (48, 5.8), (52, 6.40), (67, 4.95), (77, 5.95), (95, 5.95),
                      (105, 4.85), (112, 4.25), (119, 2.3)], f)
        if portrait:
            size *= track([(0, .91), (20, .78), (53, .79), (73, .90), (98, .94),
                           (112, .88), (119, .95)], f)
            horizontal -= .04 * smooth(f, 69, 80)
        elevation = track([(0, .205), (21, .33), (39, .25), (55, .29), (74, .39),
                           (97, .34), (109, .285), (119, .29)], f)
        yaw = track([(0, .13), (40, .22), (65, .16), (100, .12), (119, .05)], f)
        target = Vector((horizontal, -.10 * smooth(f, 104, 119), vertical))
        obj.location = target + Vector((yaw, -1.0, elevation)).normalized() * 15
        look_at(obj, target)
        obj.keyframe_insert(data_path="location", frame=f)
        obj.keyframe_insert(data_path="rotation_euler", frame=f)
        data.ortho_scale = size
        data.keyframe_insert(data_path="ortho_scale", frame=f)
    return obj


def animate_beans():
    bean = build_bean()
    for f in range(120):
        t = smooth(f, 4, 19)
        z = track([(0, 3.36), (6, 3.39), (13, 3.55), (21, 2.10)], f)
        size = between(1, .12, t) * (1 - smooth(f, 19, 21))
        set_pose(bean, f, (0, -.03, z), (.03 + .8 * t, .93 + .64 * t, -.08 + .68 * t), (size,) * 3)
    # Smaller beans instance the same sculpt. Each follows a different arc into the hopper.
    rng = random.Random(84)
    for i in range(23):
        obj = bpy.data.objects.new(f"Dose · bean {i + 1:02d}", bean.data)
        bpy.context.collection.objects.link(obj)
        start = 8.0 + i * .38
        x, y = rng.uniform(-.56, .56), rng.uniform(-.27, .23)
        offset = rng.uniform(.0, .48)
        spin = tuple(rng.uniform(-3, 3) for _ in range(3))
        size = rng.uniform(.072, .116)
        for f in range(0, 31):
            a = min(1, max(0, (f-start)/9))
            visibility = smooth(f, start, start+2.1) * (1-smooth(f, start+7.8, start+9))
            z = 3.92 + offset - (1.56 + offset) * a * a
            set_pose(obj, f, (x * (1-.7*a), y * (1-.65*a), z),
                     (spin[0]+2*a, spin[1]-.8*a, spin[2]+2.9*a), (size*visibility,) * 3)


def water_material(name, color, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = .19
    bsdf.inputs["Transmission Weight"].default_value = .14
    return mat


def flowing_curve(name, radius, material):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 6
    data.bevel_depth = radius
    data.bevel_resolution = 3
    data.use_fill_caps = True
    spline = data.splines.new("POLY")
    spline.points.add(11)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    data.materials.append(material)
    return obj, spline.points


def stream_frame(curve, f, start, end, strength, radius, sideways=.09):
    obj, points = curve
    obj.data.bevel_depth = radius * max(.00001, strength)
    obj.data.keyframe_insert(data_path="bevel_depth", frame=f)
    obj.hide_render = strength < .001
    obj.keyframe_insert(data_path="hide_render", frame=f)
    for i, point in enumerate(points):
        t = i / (len(points)-1)
        point.co = (start.x + (end.x-start.x)*t - sideways*math.sin(math.pi*t),
                    start.y + (end.y-start.y)*t, start.z + (end.z-start.z)*t,1)
        point.radius = 1.20 - .30*t
        point.keyframe_insert(data_path="co", frame=f)


def tip_world(position, rotation, local):
    return Vector(position) + Euler(rotation).to_matrix() @ Vector(local)


def dose_particles():
    rng = random.Random(22)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
    prototype = bpy.context.object
    prototype.name = "Dose · ground 01"
    mat = water_material("Ground coffee particles", (.072, .021, .008), 0)
    prototype.data.materials.append(mat)
    for i in range(64):
        obj = prototype if i == 0 else bpy.data.objects.new(f"Dose · ground {i+1:02d}", prototype.data)
        if i:
            bpy.context.collection.objects.link(obj)
        start = rng.uniform(62, 65.2)
        start_x, start_y = rng.uniform(-.24, -.12), rng.uniform(-.10,.10)
        end_x, end_y = rng.uniform(-.29, .29), rng.uniform(-.24,.24)
        size = rng.uniform(.012,.031)
        for f in range(61, 70):
            t = min(1, max(0, (f-start)/2.6))
            visible = smooth(f,start-.7,start+.4) * (1-smooth(f,start+2.0,start+2.7))
            set_pose(obj, f, (between(start_x,end_x,t), between(start_y,end_y,t),
                              between(2.91,2.48,t*t)), size=(size*visible,)*3)


def contact_shadows():
    """Soft, alpha-safe studio-floor contacts for the transparent web composite."""
    mat = bpy.data.materials.new("Soft occlusion on cream sweep")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    tex = nodes.new("ShaderNodeTexCoord")
    distance = nodes.new("ShaderNodeVectorMath")
    distance.operation = "DISTANCE"
    distance.inputs[1].default_value = (.5,.5,0)
    links.new(tex.outputs["UV"],distance.inputs[0])
    falloff = nodes.new("ShaderNodeValToRGB")
    falloff.color_ramp.interpolation = "EASE"
    a,b = falloff.color_ramp.elements
    a.position, a.color = 0, (.36,.36,.36,1)
    b.position, b.color = .50, (0,0,0,1)
    falloff.color_ramp.elements.new(.29).color=(.09,.09,.09,1)
    links.new(distance.outputs["Value"],falloff.inputs["Fac"])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(falloff.outputs[0],mix.inputs[0])
    links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
    ink = nodes.new("ShaderNodeEmission")
    ink.inputs["Color"].default_value = (.051,.028,.014,1)
    links.new(ink.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes.get("Material Output").inputs["Surface"])
    result=[]
    for name in ("mill","server","cup"):
        bpy.ops.mesh.primitive_plane_add(size=2)
        obj = bpy.context.object
        obj.name = "Sweep · " + name + " contact"
        obj.data.materials.append(mat)
        obj.visible_shadow = False
        result.append(obj)
    return result


def brew(e):
    water = water_material("Water · pale specular", (.48,.32,.16), .22)
    coffee = water_material("Brew · backlit amber", (.14,.036,.006), .12)
    pour = flowing_curve("Kettle to bloom", .024, water)
    filtered = flowing_curve("Dripper to server", .015, coffee)
    serving = flowing_curve("Server to cup", .040, coffee)
    dose_particles()
    mill_shadow,server_shadow,cup_shadow=contact_shadows()
    for f in range(120):
        # Grind, then move the body aside while keeping the catch cup in view.
        g_z = -6.3 * (1-smooth(f, 5, 19))
        g_x = -5.8 * smooth(f, 41, 53)
        set_pose(e["grinder"], f, (g_x, .02, g_z))
        mill_ground = smooth(f,15,20)*(1-smooth(f,41,49))
        set_pose(mill_shadow,f,(g_x+.12,.12,.001),size=(.91*mill_ground,.78*mill_ground,1))
        set_pose(e["crank"], f, rot=(0,0, -.40 + math.tau*2.4*smooth(f,20,45)))
        cx = track([(0,0),(41,0),(47,-1.22),(54,-1.5),(60,-.92),(64,-.76),(68,-.84),(74,-5.5)],f)
        cz = track([(0,0),(41,0),(47,.16),(53,1.56),(60,2.77),(63,3.2),(70,3.22)],f) + g_z
        catch_angle = track([(0,0),(57,0),(63,1.78),(67,1.97),(71,1.04)],f)
        catch_sz = 1 - smooth(f,68,74)
        set_pose(e["catch"], f, (cx,-.10,cz), (0,catch_angle,0), (catch_sz,)*3)
        level = max(.003, smooth(f,22,41) * (1-smooth(f,61,67)))
        set_pose(e["catch_fill"], f, size=(1,1,level))

        # The receiver enters while the glass cone and paper descend along the same axis.
        sx = 4.9*(1-smooth(f,40,50))
        dz = track([(0,5.5),(43,5.5),(51,2.46),(55,2.36),(61,1.65),(99,1.65),
                    (105,3.42),(111,7.3)],f)
        filter_z = track([(0,6.7),(43,6.7),(51,3.43),(54,3.36),(62,1.77),
                          (99,1.77),(105,3.54),(111,7.42)],f)
        # Before their chapter, slide all components off camera together.
        rx = sx + 5.0*(1-smooth(f,42,51)) - 3.9*smooth(f,100,110)
        set_pose(e["dripper"],f,(rx,0,dz))
        set_pose(e["filter"],f,(rx,0,filter_z))
        amount = smooth(f,62,68)
        bloom = .08 * smooth(f,76,82) * (1-smooth(f,82,88))
        set_pose(e["bed"], f, size=(amount,amount,amount+bloom))

        # The free end of the water stream meets the ground bed throughout the circular pour.
        flow = smooth(f,74,77) * (1-smooth(f,96,99))
        phase = (f-77)*.54
        krot = (0,-.19*flow,0)
        spout_x = .15+.095*math.cos(phase)*flow + 4.9*(1-smooth(f,68,76)) + 5*smooth(f,97,104)
        spout_y = .07 + .11*math.sin(phase)*flow
        spout_z = 3.45 + .06*math.cos(phase*.7)*flow
        spout = Vector((spout_x,spout_y,spout_z))
        kpos = spout - Euler(krot).to_matrix() @ Vector((-1.37,0,1.35))
        set_pose(e["kettle"],f,kpos,krot)
        stream_frame(pour,f,spout,Vector((spout_x-.14,spout_y-.02,filter_z+.71+bloom*.71)),flow,.025)

        filled = max(.002, smooth(f,77,99)*(1-smooth(f,105,114)))
        # The lower lip and horizontal meniscus coincide whenever coffee is flowing.
        tip_angle = math.atan2(1.584-1.16*filled,.68-.75*(1-filled)**2)
        tilt = -tip_angle*smooth(f,100,105)*(1-smooth(f,114,119))
        srot = (0,tilt,0)
        lip_z = .68*math.sin(tilt) + 1.65*math.cos(tilt)
        pour_height = 1.65-.57*smooth(f,100,105)+.10*smooth(f,110,114)
        s_pos = (sx+.16*smooth(f,101,109)+4*smooth(f,113,119), 0,
                 pour_height-lip_z+.85*smooth(f,114,119))
        set_pose(e["server"],f,s_pos,srot)
        server_ground = 1-smooth(f,100,107)
        set_pose(server_shadow,f,(s_pos[0]+.17,.12,.002),size=(1.27*server_ground,1.07*server_ground,1))
        set_pose(e["server_fill"],f,size=(1,1,filled))
        drip = smooth(f,77,82)*(1-smooth(f,97,99))
        stream_frame(filtered, f, Vector((0,0,1.63)), Vector((.005,0,.055+1.16*filled)), drip,.014,.012)

        u_x = -1.52 - 4.3*(1-smooth(f,95,104))
        lift = .90*smooth(f,112,119)
        u_y = -.12 - .35*smooth(f,112,119)
        u_rot = (.18*smooth(f,115,119),-.08*smooth(f,115,119),-.18)
        set_pose(e["cup"],f,(u_x,u_y,lift),u_rot)
        cup_ground = 1-smooth(f,112,118)
        set_pose(cup_shadow,f,(u_x+.12,u_y+.09,.001),size=(.77*cup_ground,.62*cup_ground,1))
        cup_level = max(.003,.93*smooth(f,105,114))
        set_pose(e["cup_fill"],f,size=(1,1,cup_level))
        server_tip = tip_world(s_pos,srot,(-.68,0,1.65))
        into_cup = smooth(f,104.5,107)*(1-smooth(f,111.5,114))
        stream_frame(serving,f,server_tip, Vector((u_x+.05,u_y,lift+.09+.54*cup_level)), into_cup,.044,.09)


def enable_device(cpu=False):
    scene = bpy.context.scene
    if cpu or platform.system() != "Darwin":
        scene.cycles.device = "CPU"
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices()
    gpu = [device for device in prefs.devices if device.type == "METAL"]
    for device in prefs.devices:
        device.use = device in gpu
    scene.cycles.device = "GPU" if gpu else "CPU"


def open_in_camera_view():
    bpy.ops.object.select_all(action="DESELECT")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.overlay.show_extras = False
                space.overlay.show_floor = False
                space.overlay.show_cursor = False
                space.shading.color_type = "MATERIAL"
                space.shading.background_type = "VIEWPORT"
                space.shading.background_color = (.31,.27,.23)
    for camera in bpy.data.cameras:
        camera.passepartout_alpha = .95


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build",action="store_true")
    ap.add_argument("--hero-only",action="store_true")
    ap.add_argument("--render",action="store_true")
    ap.add_argument("--cpu",action="store_true")
    ap.add_argument("--profile",default="both",choices=["desktop","portrait","both"])
    ap.add_argument("--frames")
    args = ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if args.build or args.hero_only:
        scene = configure_scene()
        animate_beans()
        scene.camera = camera_pass("desktop")
        camera_pass("portrait")
        if not args.hero_only:
            import equipment
            brew(equipment.build_equipment())
            for filename in ("sequence.py","roast.py","equipment.py"):
                bpy.data.texts.load(str(STUDIO / filename), internal=True)
            scene.frame_set(0)
            scene.render.resolution_x,scene.render.resolution_y = PROFILES["desktop"]
            scene.render.resolution_percentage = 100
            open_in_camera_view()
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=str(SCENE_FILE), compress=True)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(SCENE_FILE))
        scene = bpy.context.scene
    if not args.render:
        return
    enable_device(args.cpu)
    frames = []
    for span in (args.frames or "0-119").split(","):
        if "-" in span:
            start, end = map(int,span.split("-"))
            frames.extend(range(start,end+1))
        else:
            frames.append(int(span))
    for profile in PROFILES if args.profile == "both" else [args.profile]:
        scene.camera = bpy.data.objects[profile.title()+" camera"]
        scene.render.resolution_x,scene.render.resolution_y = PROFILES[profile]
        scene.render.resolution_percentage = 100
        directory = PUBLIC / "frames" / profile
        directory.mkdir(exist_ok=True,parents=True)
        (PUBLIC / "posters").mkdir(exist_ok=True,parents=True)
        for frame in frames:
            scene.frame_set(frame)
            output = directory / f"{frame:03}.webp"
            scene.render.filepath = str(output)
            bpy.ops.render.render(write_still=True)
            for name,index in CHAPTERS.items():
                if index == frame:
                    shutil.copyfile(output,PUBLIC / "posters" / f"{profile}-{name}.webp")


if __name__ == "__main__":
    main()
