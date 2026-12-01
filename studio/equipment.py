"""Original, editable slow-bar equipment. All dimensions use the same studio unit."""
import math
import random

import bpy
from mathutils import Vector


TAU = 2.0 * math.pi


def _mesh(name, vertices, faces, material, parent):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    data.materials.append(material)
    for polygon in data.polygons:
        polygon.use_smooth = True
    return obj


def _group(name, parent=None, position=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.empty_display_size = .1
    obj.parent = parent
    obj.location = position
    return obj


def _turn(name, profile, material, parent, segments=96, deform=None):
    """Revolve an outside-to-inside profile, optionally contouring the mouth or flutes."""
    vertices = []
    for radius, height in profile:
        for j in range(segments):
            angle = TAU * j / segments
            r, z = deform(radius, height, angle) if deform else (radius, height)
            vertices.append((r * math.cos(angle), r * math.sin(angle), z))
    faces = []
    for i in range(len(profile) - 1):
        for j in range(segments):
            a, b = i * segments + j, i * segments + (j + 1) % segments
            faces.append((a, b, b + segments, a + segments))
    return _mesh(name, vertices, faces, material, parent)


def _tube(name, points, radii, material, parent, sides=14, smooth=1, caps=True):
    """Variable-width tubular sweep in the XZ plane; smooth joints with subdivision."""
    vertices = []
    for i, (x, y, z) in enumerate(points):
        prev = Vector(points[max(0, i - 1)])
        nex = Vector(points[min(len(points) - 1, i + 1)])
        tangent = (nex - prev).normalized()
        normal = tangent.cross(Vector((0, 1, 0))).normalized()
        binormal = tangent.cross(normal).normalized()
        for j in range(sides):
            theta = TAU * j / sides
            shift = normal * math.cos(theta) + binormal * math.sin(theta)
            vertices.append(Vector((x, y, z)) + shift * radii[i])
    faces = []
    for i in range(len(points) - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    if caps:
        faces.extend([tuple(reversed(range(sides))),
                      tuple(range(len(vertices) - sides, len(vertices)))])
    obj = _mesh(name, vertices, faces, material, parent)
    if smooth:
        sub = obj.modifiers.new("Rounded bends", 'SUBSURF')
        sub.levels = smooth
        sub.render_levels = smooth
    return obj


def _material(name, color, roughness, metallic=0, grain=None, bump=.07):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    if grain:
        axes, scale, contrast = grain
        coords = tree.nodes.new('ShaderNodeTexCoord')
        stretch = tree.nodes.new('ShaderNodeVectorMath')
        stretch.operation = 'MULTIPLY'
        stretch.inputs[1].default_value = axes
        tree.links.new(coords.outputs['Generated'], stretch.inputs[0])
        texture = tree.nodes.new('ShaderNodeTexNoise')
        texture.inputs['Scale'].default_value = scale
        texture.inputs['Detail'].default_value = 2.8
        texture.inputs['Roughness'].default_value = .72
        tree.links.new(stretch.outputs['Vector'], texture.inputs['Vector'])
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        dark, light = ramp.color_ramp.elements
        dark.position, light.position = .24, .76
        dark.color = (*(v * (1 - contrast) for v in color), 1)
        light.color = (*(min(1, v * (1 + contrast)) for v in color), 1)
        tree.links.new(texture.outputs['Fac'], ramp.inputs['Fac'])
        tree.links.new(ramp.outputs['Color'], shader.inputs['Base Color'])
        relief = tree.nodes.new('ShaderNodeBump')
        relief.inputs['Strength'].default_value = bump
        relief.inputs['Distance'].default_value = .006
        tree.links.new(texture.outputs['Fac'], relief.inputs['Height'])
        tree.links.new(relief.outputs[0], shader.inputs['Normal'])
    return material


def _glass():
    """Angle-dependent clear wall with visible highlights; preserves alpha over the HTML type."""
    material = _material('Borosilicate | clear smoke', (.42, .52, .48), .09, .28)
    material.diffuse_color = (.78, .88, .81, .27)
    tree = material.node_tree
    solid = tree.nodes.get('Principled BSDF')
    solid.inputs['Coat Weight'].default_value = .48
    transparent = tree.nodes.new('ShaderNodeBsdfTransparent')
    angle = tree.nodes.new('ShaderNodeLayerWeight')
    angle.inputs['Blend'].default_value = .5
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    a, b = ramp.color_ramp.elements
    a.position, a.color = .25, (.027, .027, .027, 1)
    b.position, b.color = .96, (.88, .88, .88, 1)
    ramp.color_ramp.interpolation = 'EASE'
    tree.links.new(angle.outputs['Facing'], ramp.inputs[0])
    mix = tree.nodes.new('ShaderNodeMixShader')
    tree.links.new(ramp.outputs[0], mix.inputs[0])
    tree.links.new(transparent.outputs[0], mix.inputs[1])
    tree.links.new(solid.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes.get('Material Output').inputs['Surface'])
    return material


def _materials():
    return {
        "steel": _material("Steel | fine spun satin", (.49, .51, .48), .28, .92,
                           ((.3, .3, 42), 7, .13), .04),
        "edge": _material("Steel | polished edge", (.69, .72, .70), .16, .95),
        "black": _material("Graphite | anodized", (.039, .047, .045), .35, .68),
        "bronze": _material("Brass | warm brushed", (.46, .27, .10), .29, .85),
        "wood": _material("Walnut | oiled cross grain", (.19, .066, .026), .36, 0,
                          ((8.4, 8.4, .45), 3.5, .78), .14),
        "glass": _glass(),
        "filter": _material("Filter | unbleached paper", (.89, .75, .55), .86, 0,
                            ((1, 1, 1), 160, .12), .16),
        "bed": _material("Coffee | crushed grounds", (.105, .039, .013), .86, 0,
                         ((1, 1, 1), 38, .84), .35),
        "coffee": _material("Coffee | amber meniscus", (.052, .012, .0027), .16, .03),
        "clay": _material("Stoneware | iron oxide glaze", (.47, .128, .059), .33, 0,
                          ((1, 1, 1), 52, .11), .09),
        "inside": _material("Stoneware | caramel interior glaze", (.62, .24, .10), .24),
        "foot": _material("Stoneware | unglazed foot", (.44, .24, .145), .77, 0,
                          ((1, 1, 1), 70, .2), .18),
        "ink": _material("Fired enamel | ivory", (.89, .81, .66), .49),
    }


def _ring(name, r, z, thickness, height, mat, parent):
    p = [(r-thickness, z), (r-.006, z), (r, z+.006), (r, z+height-.006),
         (r-.006, z+height), (r-thickness, z+height), (r-thickness, z)]
    return _turn(name, p, mat, parent)


def _arm(parent, steel):
    outline = [(-.11,-.09), (.18,-.095), (.53,-.062), (.98,-.071),
               (1.045,-.045), (1.06,0), (1.045,.045), (.98,.071),
               (.53,.062), (.18,.095), (-.11,.09), (-.135,0)]
    def lift(x):
        return .045 + .075 * min(1, max(0, (x-.25)/.36))
    verts = [(x,y,lift(x)+level) for level in (0,.05) for x,y in outline]
    n = len(outline)
    faces = [tuple(reversed(range(n))), tuple(range(n,n*2))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    obj = _mesh("Crank | forged offset lever", verts, faces, steel, parent)
    bevel = obj.modifiers.new("Eased edges", 'BEVEL')
    bevel.width, bevel.segments = .019, 3
    obj.modifiers.new("Flat polished faces", 'WEIGHTED_NORMAL')


def _grinder(m, parts):
    root = parts['grinder'] = _group("01 | hand mill")
    crank = parts['crank'] = _group("Mill | crank pivot", root, (0, 0, 2.48))
    catch = parts['catch'] = _group("Mill | removable receiver")
    _turn("Mill | brushed barrel", [(.01,.715),(.444,.715),(.473,.73),(.482,.77),
          (.478,1.30),(.456,1.34),(.457,2.28),(.475,2.32),(.476,2.415),
          (.465,2.445),(.424,2.446),(.40,2.417),(.40,2.27),(.21,2.1),(.01,2.08)], m['steel'], root)
    _ring("Mill | bottom collar", .48, .729, .033, .083, m['black'], root)
    def fluting(r,z,theta):
        taper = min(1, max(0, min(z-1.17, 2.30-z))/.04)
        return r + .014*taper*(.5+.5*math.cos(52*theta)), z
    _turn("Mill | longitudinal fluted grip",
          [(.45,1.17),(.469,1.18),(.478,1.21),(.479,1.25),(.479,2.22),
           (.478,2.26),(.47,2.29),(.455,2.30)], m['black'], root, 208, fluting)
    _ring("Mill | brass index",.476,1.13,.013,.022,m['bronze'],root)
    _ring("Mill | hopper rim",.478,2.403,.062,.046,m['edge'],root)
    _turn("Mill | axle", [(.001,2.1),(.057,2.1),(.057,2.513),(.001,2.515)],m['edge'],root)
    _arm(crank, m['edge'])
    _turn("Mill | crank bolt", [(.001,.08),(.075,.08),(.08,.11),(.067,.132),(.001,.135)],m['black'],crank)
    stem = _turn("Mill | knob spindle",[(.001,.12),(.048,.12),(.048,.30),(.001,.30)],m['edge'],crank)
    stem.location.x = .971
    knob = _turn("Mill | turned walnut knob",
          [(.001,.24),(.095,.24),(.13,.262),(.158,.31),(.166,.375),
           (.153,.438),(.12,.479),(.075,.498),(.001,.503)],m['wood'],crank)
    knob.location.x=.971
    _turn("Receiver | glass wall", [(.001,.015),(.395,.015),(.432,.027),(.45,.055),
          (.456,.63),(.45,.694),(.428,.715),(.404,.707),(.408,.65),
          (.408,.11),(.39,.081),(.001,.081)],m['glass'],catch)
    _ring("Receiver | nonslip foot",.451,.008,.035,.062,m['black'],catch)
    _ring("Receiver | bayonet collar",.458,.635,.027,.071,m['edge'],catch)
    fill = parts['catch_fill'] = _group("Receiver | grounds height", catch,(0,0,.079))
    _turn("Receiver | collected grounds",[(.001,0),(.394,0),(.398,.014),
          (.40,.345),(.388,.355),(.31,.365),(.18,.381),(.001,.391)],m['bed'],fill)


def _server(m, parts):
    root = parts['server'] = _group("02 | glass serving carafe")
    def beak(r,z,a):
        weight = min(1, max(0, (z-1.45)/.16))
        return r + .17 * weight * max(0,-math.cos(a))**12, z
    profile = [(.001,.012),(.64,.012),(.725,.026),(.782,.073),(.799,.142),
               (.801,.245),(.78,.45),(.733,.67),(.668,.88),(.572,1.12),
               (.469,1.30),(.427,1.405),(.423,1.455),(.454,1.535),(.51,1.603),
               (.522,1.626),(.518,1.643),(.506,1.649),(.491,1.64),(.481,1.617),
               (.427,1.54),(.397,1.457),(.404,1.397),(.446,1.29),(.546,1.108),
               (.64,.868),(.707,.663),(.756,.443),(.773,.245),(.771,.149),
               (.755,.108),(.707,.08),(.625,.066),(.001,.066)]
    _turn("Carafe | pinched pouring lip",profile,m['glass'],root,128,beak)
    _tube("Carafe | hand-bent glass handle",[(.442,0,1.37),(.456,0,1.37),(.55,0,1.405),
          (.812,0,1.447),(1.005,0,1.40),(1.092,0,1.30),(1.085,0,1.14),
          (1.035,0,.948),(.93,0,.725),(.826,0,.615),(.748,0,.61),(.73,0,.61)],
          [.071,.072,.077,.081,.081,.08,.077,.074,.071,.068,.066,.065],m['glass'],root,20,2)
    fill = parts['server_fill'] = _group("Carafe | coffee level",root,(0,0,.065))
    # Shape keys keep the meniscus against the tapered sides as the surface rises.
    levels = [(0,.645),(.06,.755),(.18,.767),(.38,.749),(.58,.71),(.78,.654),(.98,.575),(1.16,.474)]
    _level_carafe(levels,m['coffee'],root,fill)
    for idx,(z,r) in enumerate([(.34,.796),(.49,.775),(.64,.742),(.79,.699),(.94,.645)]):
        width=.145 if idx%2==0 else .08
        angles=[-math.pi/2+width*j/4 for j in range(-4,5)]
        verts=[((r+.006)*math.cos(t),(r+.006)*math.sin(t),z+h) for h in (-.005,.005) for t in angles]
        _mesh("Carafe | enamel graduation",verts,[(j,j+1,j+10,j+9) for j in range(8)],m['ink'],root)


def _transform_driver(obj, prop, index, variables, expression):
    driver=obj.driver_add(prop,index).driver
    for name, source, channel in variables:
        var=driver.variables.new()
        var.name=name
        var.type='SINGLE_PROP'
        target=var.targets[0]
        target.id=source
        target.data_path=channel
    driver.expression=expression


def _level_carafe(levels, mat, server, fill):
    """Intersect the entire inner vessel with a horizontal half-space as the carafe tilts."""
    interior=levels+[(1.24,.441),(1.32,.402),(1.382,.392),(1.468,.421),
                     (1.544,.476),(1.566,.488),(1.579,.503)]
    def inside_lip(r,z,a):
        lip=max(0,min(1,(z+.066-1.45)/.16)) if r>.002 else 0
        return r+.168*lip*max(0,-math.cos(a))**12,z
    obj=_turn("Carafe | brewed coffee",[(0,.003)]+[(r,z+.003) for z,r in interior]+[(0,1.582)],
              mat,server,128,inside_lip)
    obj.location.z=.066
    # Weld the poles into single vertices, making a closed volume for the exact boolean.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
    bm.to_mesh(obj.data)
    bm.free()
    pivot=_group("Carafe | gravity-level surface",server)
    variables=[('level',fill,'scale[2]'),('tilt',server,'rotation_euler[1]')]
    # At low volumes the coffee collects in the lower corner of the tilted shoulder.
    target='(0.066+1.16*level)*cos(tilt)-0.75*max(sin(tilt),-sin(tilt))*(1-level)*(1-level)'
    _transform_driver(pivot,'location',0,variables,f'-sin(tilt)*({target})')
    _transform_driver(pivot,'location',2,variables,f'cos(tilt)*({target})')
    _transform_driver(pivot,'rotation_euler',1,[('tilt',server,'rotation_euler[1]')],'-tilt')
    verts=[(-3,-3,-5),(3,-3,-5),(3,3,-5),(-3,3,-5),(-3,-3,0),(3,-3,0),(3,3,0),(-3,3,0)]
    faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    cutter=_mesh("Carafe | liquid surface cutter",verts,faces,mat,pivot)
    for poly in cutter.data.polygons:
        poly.use_smooth=False
    cutter.display_type='WIRE'
    cutter.hide_render=True
    cutter.hide_set(True)
    clip=obj.modifiers.new("Horizontal meniscus", 'BOOLEAN')
    clip.operation='INTERSECT'
    clip.solver='EXACT'
    clip.object=cutter
    # The lip projects beyond the neck. A thin sheet runs over that crest to the spout.
    # Its outer edge follows the same inside profile as the closed liquid volume.
    path=[(.17,.759),(.25,.766),(.45,.746),(.67,.704),(.88,.641),(1.10,.552),
          (1.29,.446),(1.395,.404),(1.45,.395),(1.48,.432),(1.51,.474),
          (1.54,.519),(1.57,.575),(1.60,.630),(1.622,.647),(1.64,.660),(1.648,.671)]
    verts, faces, centers=[], [], []
    count=16
    for i,(z,r) in enumerate(path):
        prev_z,prev_r=path[max(0,i-1)]
        next_z,next_r=path[min(i+1,len(path)-1)]
        inward=Vector((next_z-prev_z,0,next_r-prev_r)).normalized()
        thick=.008+.012*(i/(len(path)-1))
        width=.025+.026*(i/(len(path)-1))
        center=Vector((-r,0,z))+inward*(thick*.81)
        centers.append(center)
        for j in range(count):
            a=TAU*j/count
            verts.append(center+inward*(thick*math.cos(a))+Vector((0,width*math.sin(a),0)))
    for i in range(len(path)-1):
        for j in range(count):
            a,b=i*count+j,i*count+(j+1)%count
            faces.append((a,a+count,b+count,b))
    film=_mesh("Carafe | thin sheet over pouring lip",verts,faces,mat,server)
    base=film.shape_key_add(name="Dry")
    wet=film.shape_key_add(name="Pouring",from_mix=False)
    for i,v in enumerate(base.data):
        v.co=centers[i//count]
    driver=wet.driver_add("value").driver
    for name, source, channel in variables:
        var=driver.variables.new()
        var.name=name
        var.type='SINGLE_PROP'
        var.targets[0].id=source
        var.targets[0].data_path=channel
    driver.expression='max(0,min(1,(-tilt-0.45)*13,level*42))'


def _filling_volume(name, levels, mat, parent):
    """Liquid cross section follows the inner wall at every animated fill fraction."""
    rings=18
    def radius(z):
        for (za,ra),(zb,rb) in zip(levels,levels[1:]):
            if z <= zb:
                return ra+(rb-ra)*max(0,(z-za)/(zb-za))
        return levels[-1][1]
    full=levels[-1][0]
    profile=[(.001,0)]+[(radius(full*i/rings),full*i/rings) for i in range(rings+1)]
    profile += [(radius(full)-.009,full+.002),(radius(full)-.027,full-.004),(.001,full-.005)]
    obj=_turn(name,profile,mat,parent,72)
    obj.shape_key_add(name="Full profile")
    # Each key corrects horizontal taper while the parent scales the vertical axis.
    for fraction in (.02,.25,.5,.75):
        key=obj.shape_key_add(name=f"Wall profile {fraction:.0%}", from_mix=False)
        for v in key.data:
            x,y,z=v.co
            if x*x+y*y < .00001:
                continue
            factor=radius(min(full,max(0,z))*fraction)/radius(min(full,max(0,z)))
            v.co.x=x*factor
            v.co.y=y*factor
        driver=key.driver_add("value").driver
        variable=driver.variables.new()
        variable.name="level"
        variable.type='TRANSFORMS'
        target=variable.targets[0]
        target.id=parent
        target.transform_type='SCALE_Z'
        target.transform_space='LOCAL_SPACE'
        prev={.02:-1,.25:.02,.5:.25,.75:.5}[fraction]
        nex={.02:.25,.25:.5,.5:.75,.75:1}[fraction]
        driver.expression=f"max(0,min(1,(level-{prev})/{fraction-prev},({nex}-level)/{nex-fraction}))" if prev>=0 else f"max(0,min(1,({nex}-level)/{nex-fraction}))"


def _dripper(m, parts):
    root=parts['dripper']=_group("03 | ribbed dripper")
    _turn("Dripper | glass support flange", [(.108,-.05),(.155,-.055),(.18,-.044),
          (.19,-.005),(.60,.004),(.632,.016),(.636,.036),(.629,.055),(.607,.063),
          (.17,.073),(.126,.106),(.105,.094),(.103,-.032),(.108,-.05)],m['glass'],root)
    def ribs(r,z,theta):
        t=min(1,max(0,(z-.04)/1.01))
        amount=.039*min(1, t/.11, (1-t)/.09)
        return r + amount*(.5+.5*math.cos(28*(theta-.31*t)))**1.8,z
    p=[(.109,.025),(.131,.035)]
    for i in range(25):
        t=i/24
        p.append((.132+.602*t,.05+.993*t))
    p += [(.744,1.054),(.745,1.069),(.735,1.08),(.718,1.081),(.707,1.071),(.704,1.056),
          (.111,.083),(.098,.066),(.098,.033),(.109,.025)]
    _turn("Dripper | 28 helical flutes",p,m['glass'],root,224,ribs)
    _tube("Dripper | loop grip",[(.624,0,.854),(.65,0,.86),(.794,0,.865),(.915,0,.799),
          (.946,0,.684),(.886,0,.527),(.77,0,.415),(.625,0,.349),(.363,0,.322),(.345,0,.317)],
          [.044,.046,.052,.057,.057,.054,.052,.048,.042,.04],m['glass'],root,16,2)
    paper=parts['filter']=_group("04 | folded paper filter")
    def crease(r,z,a):
        t=min(1,max(0,z/.91))
        seam=math.exp(-((math.atan2(math.sin(a+1.6),math.cos(a+1.6))/.075)**2))
        return r+.012*seam*t+.003*t*math.sin(9*a),z+.012*t**8*math.sin(a+.8)
    _turn("Filter | folded cone",[(.035,.011),(.061,.026),(.166,.18),(.340,.44),(.52,.69),
          (.66,.886),(.67,.905),(.67,.913),(.663,.913),(.656,.901),(.513,.70),(.334,.447),
          (.158,.182),(.05,.033),(.035,.019)],m['filter'],paper,112,crease)
    bed=parts['bed']=_group("Filter | blooming bed",paper)
    _turn("Bed | damp coffee grounds",[(.02,.065),(.16,.207),(.48,.674),(.512,.704),
          (.502,.716),(.449,.719),(.35,.706),(.20,.701),(.001,.702)],m['bed'],bed)
    rng=random.Random(272)
    verts,faces=[],[]
    # Deliberately model a thin scatter so it survives soft lighting and small exports.
    for i in range(380):
        a,d=rng.uniform(0,TAU),.484*math.sqrt(rng.random())
        x,y=d*math.cos(a),d*math.sin(a)
        s=rng.uniform(.004,.014)
        z=.703+.012*(d/.48)**3
        offset=len(verts)
        verts.extend([(x-s,y-s*.5,z),(x+s,y-s*.6,z),(x+s*.44,y+s,z),(x-.2*s,y+.24*s,z+s*rng.uniform(.4,1.15))])
        faces.extend(tuple(offset+j for j in f) for f in ((0,1,3),(1,2,3),(2,0,3)))
    _mesh("Bed | hand-ground particles",verts,faces,m['bed'],bed)


def _kettle(m,parts):
    root=parts['kettle']=_group("05 | gooseneck kettle")
    _turn("Kettle | graphite spun shell",[(.001,.016),(.49,.016),(.565,.037),(.588,.087),
          (.588,.16),(.566,.37),(.521,.62),(.46,.84),(.395,1.015),(.36,1.055),
          (.305,1.068),(.30,1.05),(.001,1.05)],m['black'],root)
    _ring("Kettle | polished heel",.587,.064,.021,.036,m['steel'],root)
    _turn("Kettle | fitted lid",[(.001,1.056),(.31,1.056),(.348,1.066),(.356,1.082),
          (.345,1.096),(.306,1.099),(.227,1.116),(.093,1.135),(.001,1.135)],m['black'],root)
    _turn("Kettle | lid knob",[(.001,1.124),(.071,1.124),(.078,1.141),(.061,1.16),
          (.067,1.204),(.091,1.229),(.091,1.247),(.079,1.263),(.001,1.267)],m['wood'],root)
    spout=[(-.48,0,.26),(-.52,0,.265),(-.69,0,.302),(-.825,0,.375),(-.919,0,.514),
           (-.974,0,.696),(-1.004,0,.902),(-1.044,0,1.094),(-1.102,0,1.241),
           (-1.188,0,1.333),(-1.281,0,1.366),(-1.342,0,1.357),(-1.37,0,1.35)]
    _tube("Kettle | tapered gooseneck",spout,[.127,.126,.113,.098,.082,.069,.061,.056,.051,.046,.043,.042,.041],
          m['steel'],root,24,2,caps=False)
    _tube("Kettle | hollow spout mouth",[(-1.37,0,1.35),(-1.367,0,1.351),(-1.34,0,1.357)],
          [.0408,.036,.033],m['black'],root,24,0)
    handle=[(.405,0,.884),(.431,0,.90),(.52,0,.951),(.691,0,1.015),(.858,0,1.008),
            (.974,0,.94),(1.014,0,.835),(1.006,0,.634),(.955,0,.427),(.881,0,.273),
            (.792,0,.209),(.71,0,.212),(.584,0,.242),(.545,0,.251)]
    _tube("Kettle | formed handle",handle,[.044,.047,.051,.058,.061,.063,.064,.064,.063,.06,.055,.053,.049,.047],
          m['black'],root,20,2)
    _tube("Kettle | oiled walnut grip",handle[4:12],[.06,.076,.081,.083,.081,.076,.069,.05],m['wood'],root,24,2)


def _cup(m,parts):
    root=parts['cup']=_group("06 | terracotta tasting cup")
    _turn("Cup | unglazed foot",[(.001,.006),(.292,.006),(.311,.017),
          (.319,.056),(.323,.084),(.001,.084)],m['foot'],root)
    _turn("Cup | thrown stoneware",[(.001,.055),(.291,.055),(.326,.071),(.352,.099),(.382,.176),
          (.418,.33),(.456,.54),(.474,.701),(.475,.745),(.472,.763),(.465,.772),
          (.455,.773),(.445,.762),(.442,.741)],m['clay'],root)
    _turn("Cup | interior glaze",[(.442,.741),(.436,.682),(.417,.52),(.38,.321),
          (.344,.189),(.316,.139),(.28,.118),(.001,.118)],m['inside'],root)
    _tube("Cup | pulled ear",[(.414,0,.584),(.439,0,.594),(.515,0,.629),(.623,0,.647),
          (.712,0,.611),(.758,0,.542),(.755,0,.453),(.709,0,.351),(.62,0,.264),
          (.526,0,.219),(.414,0,.211),(.378,0,.221)],[.063,.066,.069,.072,.073,.073,.071,.07,.066,.063,.058,.052],
          m['clay'],root,20,2)
    fill=parts['cup_fill']=_group("Cup | coffee level",root,(0,0,.12))
    _filling_volume("Cup | fresh brew",[(0,.278),(.07,.34),(.18,.37),(.39,.409),(.555,.433)],m['coffee'],fill)


def build_equipment():
    materials=_materials()
    parts={}
    _grinder(materials,parts)
    _server(materials,parts)
    _dripper(materials,parts)
    _kettle(materials,parts)
    _cup(materials,parts)
    for vessel in ('catch','server','cup'):
        parts[vessel+'_liquid']=parts[vessel+'_fill']
    return parts


build=build_equipment
