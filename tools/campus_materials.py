"""Shared Blender shaders for both the editable scene and local stills. One unit = 1 m."""
import bpy
from mathutils import Vector


def linear(hexcolor):
    rgb = [v / 255 for v in bytes.fromhex(hexcolor)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb) + (1,)


def shade(rgb, factor):
    return tuple(c * factor for c in rgb[:3]) + (1,)


# texture frequency per metre, relief (m), central roughness, albedo variation
FINISH = {
    'concrete': (38, .0018, .80, .24), 'paint': (190, .00032, .54, .10),
    'brick': (82, .0016, .83, .26), 'metal': (105, .00013, .33, .07),
    'frame': (210, .00006, .29, .045), 'asphalt': (135, .0023, .89, .43),
    'granite': (86, .0038, .91, .55), 'sand': (340, .0017, .95, .32),
    'turf': (92, .007, .78, .51), 'rubber': (205, .0012, .71, .34),
    'court': (155, .00046, .5, .16), 'line': (180, .00028, .64, .09),
    'snow': (22, .005, .94, .09), 'bark': (11, .006, .85, .50),
    'leaf': (5, .0004, .50, .42), 'paving': (76, .001, .79, .19),
}
CACHE = {}


def material(key):
    if key in CACHE:
        return CACHE[key]
    role, _, color = key.partition(':')
    rgb = linear(color)
    mat = CACHE[key] = bpy.data.materials.new('M_' + role + '_' + color)
    mat.diffuse_color = rgb
    mat.use_nodes = True
    graph = mat.node_tree
    graph.nodes.clear()

    def node(kind, x, y):
        item = graph.nodes.new('ShaderNode' + kind)
        item.location = (x, y)
        return item

    def set_input(target, value):
        if isinstance(value, bpy.types.NodeSocket):
            graph.links.new(value, target)
        else:
            target.default_value = value

    def mix(first, second, fac, x, y, mode='MIX'):
        item = node('MixRGB', x, y)
        item.blend_type = mode
        for sock, value in enumerate((fac, first, second)):
            set_input(item.inputs[sock], value)
        return item.outputs[0]

    def math(op, a, b, x, y, add=0):
        item = node('Math', x, y)
        item.operation = op
        for i, value in enumerate((a, b, add)):
            set_input(item.inputs[i], value)
        return item.outputs[0]

    def noise(coords, scale, x, y):
        tex = node('TexNoise', x, y)
        set_input(tex.inputs['Vector'], coords)
        tex.inputs['Scale'].default_value = scale
        tex.inputs['Detail'].default_value = 3
        tex.inputs['Roughness'].default_value = .63
        return tex.outputs['Fac']

    def bump(height, distance, x, previous=None, invert=False):
        item = node('Bump', x, -500)
        item.invert = invert
        item.inputs['Strength'].default_value = .62
        item.inputs['Distance'].default_value = distance
        set_input(item.inputs['Height'], height)
        if previous is not None:
            set_input(item.inputs['Normal'], previous)
        return item.outputs['Normal']

    out = node('OutputMaterial', 1080, 250)
    bsdf = node('BsdfPrincipled', 440, 250)
    shader = bsdf.outputs[0]
    sockets = bsdf.inputs
    sockets['Base Color'].default_value = rgb
    if role == 'glass':
        # A thin dielectric pane over a separate opaque privacy backing.
        sockets['IOR'].default_value = 1.51
        sockets['Roughness'].default_value = .075
        sockets['Transmission Weight'].default_value = .88
    elif role in ('lit', 'shadow', 'distant'):
        sockets['Roughness'].default_value = .52 if role == 'shadow' else .34
        if role == 'lit':
            sockets['Emission Color'].default_value = rgb
            sockets['Emission Strength'].default_value = 1.2
    else:
        freq, relief, roughness, variation = FINISH[role]
        if role in ('metal', 'frame'):
            sockets['Metallic'].default_value = .69 if role == 'metal' else .44
        pos = node('NewGeometry', -1680, 150).outputs['Position']
        coords = pos
        if role in ('turf', 'bark'):
            stretch = node('VectorMath', -1420, 0)
            stretch.operation = 'MULTIPLY'
            set_input(stretch.inputs[0], pos)
            stretch.inputs[1].default_value = (1, .18, 1) if role == 'turf' else (3, 3, .28)
            coords = stretch.outputs[0]
        grain = noise(coords, freq, -1110, -170)
        base, normal = rgb, None
        if role in ('brick', 'metal', 'paving'):
            # Keep rows horizontal on both axes of rectangular buildings.
            tile = node('TexBrick', -860, 620)
            if role == 'paving':
                set_input(tile.inputs['Vector'], pos)
            else:
                axes = node('SeparateXYZ', -1450, 640)
                set_input(axes.inputs[0], pos)
                horizontal = math('ADD', axes.outputs['X'], axes.outputs['Y'], -1260, 640)
                plane = node('CombineXYZ', -1050, 640)
                set_input(plane.inputs['X'], horizontal)
                set_input(plane.inputs['Y'], axes.outputs['Z'])
                set_input(tile.inputs['Vector'], plane.outputs[0])
            width, row, gap, depth = {
                'brick': (.20, .067, .0045, .006),
                'metal': (1.20, .60, .003, .006),
                'paving': (.30, .15, .0025, .003)
            }[role]
            tile.offset = .5 if role == 'brick' else 0
            tile.offset_frequency = 2
            tile.squash = 1
            for name, value in [('Scale', 1), ('Brick Width', width), ('Row Height', row),
                                ('Mortar Size', gap), ('Mortar Smooth', .48),
                                ('Color1', shade(rgb, .78 if role == 'brick' else .9)),
                                ('Color2', shade(rgb, 1.12)),
                                ('Mortar', linear('afa693' if role == 'brick' else '515457'))]:
                tile.inputs[name].default_value = value
            base = tile.outputs['Color']
            normal = bump(tile.outputs['Fac'], depth, -565, invert=True)
        if role == 'turf':
            # Alternating four-metre nap, plus a finer directional fibre texture.
            bands = node('TexWave', -850, 680)
            bands.wave_type = 'BANDS'
            bands.bands_direction = 'X'
            bands.inputs['Scale'].default_value = .5
            bands.inputs['Distortion'].default_value = .13
            set_input(bands.inputs['Vector'], pos)
            base = mix(shade(rgb, .87), shade(rgb, 1.08), bands.outputs['Fac'], -545, 630)
        if role in ('turf', 'granite', 'sand', 'concrete', 'asphalt', 'bark'):
            clouds = noise(pos, .65, -850, 180)
            tint = mix((.73, .73, .73, 1), (1.24, 1.24, 1.24, 1), clouds, -545, 180)
            base = mix(base, tint, .75, -310, 440, 'MULTIPLY')
        grain_factor = math('MULTIPLY_ADD', grain, 2*variation, -540, -120, 1-variation)
        albedo = mix(base, grain_factor, 1, -70, 430, 'MULTIPLY')
        set_input(sockets['Base Color'], albedo)
        set_input(sockets['Roughness'], math('MULTIPLY_ADD', grain, .16, -260, -100, roughness-.08))
        set_input(sockets['Normal'], bump(grain, relief, -130, normal))
        if role == 'leaf':
            translucent = node('BsdfTranslucent', 445, 620)
            set_input(translucent.inputs['Color'], albedo)
            blend = node('MixShader', 840, 240)
            blend.inputs[0].default_value = .22
            set_input(blend.inputs[1], shader)
            set_input(blend.inputs[2], translucent.outputs[0])
            shader = blend.outputs[0]
    set_input(out.inputs['Surface'], shader)
    return mat


def illuminate(scene, night, winter):
    world = scene.world = bpy.data.worlds.new('Campus Sky')
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    nodes.clear()
    bg = nodes.new('ShaderNodeBackground')
    out = nodes.new('ShaderNodeOutputWorld')
    out.location = (270, 0)
    link(bg.outputs[0], out.inputs['Surface'])
    tex = nodes.new('ShaderNodeTexCoord')
    tex.location = (-1000, 0)
    axis = nodes.new('ShaderNodeSeparateXYZ')
    axis.location = (-800, 0)
    link(tex.outputs['Generated'], axis.inputs[0])
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-560, 0)
    colors = ('7188af', '172953') if night else ('fff2dc', '83b9ed' if not winter else 'aec9e9')
    for stop, value in zip(ramp.color_ramp.elements, colors):
        stop.color = linear(value)
    link(axis.outputs['Z'], ramp.inputs['Fac'])
    link(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = .42 if night else .78
    sun = bpy.data.lights.new('Moon' if night else 'Sun', 'SUN')
    sun.energy = .24 if night else (2.05 if winter else 3.1)
    sun.angle = .09 if night else .036
    sun.color = (.62, .76, 1) if night else (1, .91, .79)
    lamp = bpy.data.objects.new(sun.name, sun)
    lamp.rotation_euler = Vector((.58, .78, -.7 if winter else -1.25)).to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(lamp)
