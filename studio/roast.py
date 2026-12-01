"""Sculpted, seam-forward Arabica bean with an editable procedural roast shader."""

import math

import bpy
from mathutils import Vector, noise


def roast_material():
    mat = bpy.data.materials.new("Roast · toasted skin and chaff")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.42
    coords = nodes.new("ShaderNodeTexCoord")

    def texture(name, scale, detail, distortion):
        tex = nodes.new("ShaderNodeTexNoise")
        tex.name = name
        tex.inputs["Scale"].default_value = scale
        tex.inputs["Detail"].default_value = detail
        tex.inputs["Roughness"].default_value = 0.71
        tex.inputs["Distortion"].default_value = distortion
        links.new(coords.outputs["Generated"], tex.inputs["Vector"])
        return tex

    clouds = texture("Uneven roast", 5.6, 4, 0.32)
    grain = texture("Roasted cell walls", 61, 3.5, 0.9)
    pore = texture("Pinprick pores", 208, 2.5, 0.3)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.024, 0.006, 0.0025, 1)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.165, 0.052, 0.018, 1)
    ramp.color_ramp.elements.new(0.52).color = (0.067, 0.017, 0.006, 1)
    links.new(clouds.outputs["Fac"], ramp.inputs["Fac"])
    seam = nodes.new("ShaderNodeAttribute")
    seam.attribute_name = "silver_skin"
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[2].default_value = (0.37, 0.175, 0.061, 1)
    links.new(seam.outputs["Fac"], mix.inputs[0])
    links.new(ramp.outputs["Color"], mix.inputs[1])
    links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    fine = nodes.new("ShaderNodeBump")
    fine.inputs["Strength"].default_value = 0.24
    fine.inputs["Distance"].default_value = 0.005
    links.new(pore.outputs["Fac"], fine.inputs["Height"])
    relief = nodes.new("ShaderNodeBump")
    relief.inputs["Strength"].default_value = 0.37
    relief.inputs["Distance"].default_value = 0.019
    links.new(grain.outputs["Fac"], relief.inputs["Height"])
    links.new(fine.outputs["Normal"], relief.inputs["Normal"])
    pores = nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 23
    links.new(coords.outputs["Generated"], pores.inputs["Vector"])
    cavities = nodes.new("ShaderNodeValToRGB")
    cavities.color_ramp.interpolation = "EASE"
    cavities.color_ramp.elements[0].position = .17
    cavities.color_ramp.elements[1].position = .44
    links.new(pores.outputs["Distance"], cavities.inputs[0])
    dents = nodes.new("ShaderNodeBump")
    dents.inputs["Strength"].default_value = .28
    dents.inputs["Distance"].default_value = .009
    links.new(cavities.outputs[0],dents.inputs["Height"])
    links.new(relief.outputs["Normal"],dents.inputs["Normal"])
    links.new(dents.outputs[0],bsdf.inputs["Normal"])
    roughness = nodes.new("ShaderNodeMapRange")
    roughness.inputs["To Min"].default_value = 0.28
    roughness.inputs["To Max"].default_value = 0.56
    links.new(grain.outputs["Fac"], roughness.inputs["Value"])
    links.new(roughness.outputs[0], bsdf.inputs["Roughness"])
    return mat


def build_bean():
    rings, steps = 112, 224
    vertices, weights, faces = [], [], []
    for j in range(1, rings):
        latitude = math.pi * j / rings
        t = math.cos(latitude)
        r = math.sin(latitude) ** 0.87
        split_noise = noise.fractal(Vector((t*13.1,3.4,1.7)), 1.2, 2.0, 3)
        seam_axis = .12*math.sin(t*4.1+.3)+.032*math.sin(t*8.3)+.036*split_noise
        for i in range(steps):
            angle = math.tau * (i / steps - 0.5)
            a = angle - seam_axis
            # Two asymmetric lips, with an actual recessed fold down their center.
            groove_width = .105 + .032*math.cos(t*5) + .026*split_noise
            fold = math.exp(-((a / groove_width) ** 2))
            cheek = math.exp(-((a - 0.23) / 0.17) ** 2)
            cheek += 0.70 * math.exp(-((a + 0.18) / 0.15) ** 2)
            x = r * (0.657 + 0.035 * t) * math.sin(angle) + 0.043 * math.sin(t * 2.6)
            y = -r * (0.49 * math.cos(angle) + 0.065 * cheek - 0.32 * fold)
            z = 1.025 * t + 0.042 * r * math.sin(angle + 0.8)
            pos = Vector((x, y, z))
            normal = Vector((x / 0.43, y / 0.24, z)).normalized()
            wrinkle = noise.fractal(pos * 6.4, 1.1, 2.15, 4)
            pitting = noise.fractal(pos * 27, 1.18, 2.03, 3)
            pos += normal * (0.0135 * wrinkle + 0.0045 * pitting)
            vertices.append(pos)
            # Patches of dry silver skin remain caught along the ragged inner wall.
            chaff = max(0, .04 + 1.6*noise.fractal(Vector((t*5.3,1.8,5.1)),1.1,2.1,3))
            sliver = math.exp(-((a+.07+.023*split_noise)/.055)**2)
            weights.append(min(1,chaff)*sliver)
    for j in range(rings - 2):
        for i in range(steps):
            n = (i + 1) % steps
            faces.append((j * steps + i, (j + 1) * steps + i,
                          (j + 1) * steps + n, j * steps + n))
    top, bottom = len(vertices), len(vertices) + 1
    vertices.extend([(0.022, 0, 1.025), (-0.022, 0, -1.025)])
    weights.extend([0, 0])
    last = (rings - 2) * steps
    for i in range(steps):
        n = (i + 1) % steps
        faces.extend([(top, i, n), (bottom, last + n, last + i)])
    mesh = bpy.data.meshes.new("Arabica · twin endosperm lobes")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    attribute = mesh.attributes.new("silver_skin", "FLOAT", "POINT")
    attribute.data.foreach_set("value", weights)
    bean = bpy.data.objects.new("01 · Single origin", mesh)
    bpy.context.collection.objects.link(bean)
    bean.data.materials.append(roast_material())
    return bean
