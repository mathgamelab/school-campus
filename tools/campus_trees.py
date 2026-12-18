"""Seeded, linked tree meshes. No external assets or per-leaf objects."""
from math import cos, sin, tau, sqrt
from random import Random

import bpy
from mathutils import Vector

from campus_materials import material


def tree_mesh(season, variant, far):
    rng = Random(1577 + variant * 31 + int(far))
    uniform = rng.uniform
    verts, faces, slots = [], [], []
    colors = [
        ('8ab45c', 'bdd779') if variant % 2 else ('edb5be', 'ffdbe0'),
        ('427844', '80a945'), ('b44f25', 'eda22d') if variant % 2 else ('a87929', 'e6c453'),
        ('e2edf1', 'f6f9fa')
    ][season]

    def branch(a, b, base, end, n=5):
        axis = (b-a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        k = len(verts)
        for center, r in ((a, base), (b, end)):
            for j in range(n):
                t = tau*j/n
                verts.append(tuple(center + (u*cos(t) + v*sin(t))*r))
        for j in range(n):
            p, q = k+j, k+(j+1) % n
            faces.append((p, q, q+n, p+n))
            slots.append(0)
        faces.append(tuple(range(k+n, k+2*n)))
        slots.append(0)

    def foliage(center, radius):
        for _ in range(32 if far else 78):
            theta, z = uniform(0, tau), uniform(-1, 1)
            r = radius * rng.random()**.38
            spread = sqrt(1-z*z)
            direction = Vector((cos(theta), sin(theta), 0))
            mid = center + direction*(spread*r) + Vector((0, 0, z*r*.81))
            length = uniform(.065, .132) * (2.55 if far else 1)
            axis = (direction + Vector((0, 0, uniform(-1.1, .82)))).normalized()*length
            side = Vector((-sin(theta), cos(theta), uniform(-.6, .6)))*length*.54
            k = len(verts)
            verts.extend(map(tuple, (mid-axis, mid-side, mid+axis, mid+side)))
            faces.append((k, k+1, k+2, k+3))
            slots.append(1 if rng.random() < .55 else 2)

    # Prototype crown radius ~3.2 m. Each twig grows out from a primary limb.
    base = Vector((0, 0, -.1))
    fork = Vector((uniform(-.14, .14), uniform(-.14, .14), 1.72))
    tip = Vector((uniform(-.32, .32), uniform(-.32, .32), 5.93))
    branch(base, fork, .243, .154, 9)
    branch(fork, tip, .16, .03, 8)
    count = 13 if far else 22
    for i in range(count):
        t = (i+.3)/count
        angle = i*2.39996 + uniform(-.24, .24)
        radius = (2.47 - 1.96*t**2) * uniform(.76, 1.06)
        start = fork.lerp(tip, t*.93)
        delta = Vector((radius*cos(angle), radius*sin(angle), uniform(.67, 1.45)))
        elbow = start + delta*.57
        elbow.z -= .17
        branch(start, elbow, .072-.043*t, .036)
        branch(elbow, start+delta, .039, .013)
        for j in range(4 if far else 7):
            origin = elbow.lerp(start+delta, j/7)
            a = angle + uniform(-1.9, 1.9)
            end = origin + Vector((.58*cos(a), .58*sin(a), uniform(-.14, .78)))
            branch(origin, end, .023, .005, 3)
            if season == 3:
                # Small ridges of snow on the tops of bare branches.
                offset = Vector((0, 0, .021))
                k = len(verts)
                edge = Vector((-sin(a), cos(a), 0))*.016
                verts.extend(map(tuple, (origin+offset-edge, end+offset-edge*.38,
                                         end+offset+edge*.38, origin+offset+edge)))
                faces.append((k, k+1, k+2, k+3))
                slots.append(1)
            else:
                foliage(end, uniform(.53, .95) if not far else 1.06)
    mesh = bpy.data.meshes.new(f'Tree_{season}_{variant}_{"far" if far else "near"}')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material('bark:664937'))
    for c in colors:
        mesh.materials.append(material(('snow:' if season == 3 else 'leaf:') + c))
    mesh.polygons.foreach_set('material_index', slots)
    mesh.update()
    return mesh


def plant(scene, data):
    for far, rows in ((False, data['trees']), (True, data['surroundings']['trees'])):
        if not rows:
            continue
        collection = bpy.data.collections.new('COL_주변 수목' if far else 'COL_조경')
        scene.collection.children.link(collection)
        prototypes = {}
        for i, (x, y, radius) in enumerate(rows):
            variant = i % (3 if far else 5)
            if variant not in prototypes:
                prototypes[variant] = tree_mesh(data['season'], variant, far)
            obj = bpy.data.objects.new(f'Tree_{i:03d}', prototypes[variant])
            obj.location = (x, y, -.16 if far else -.05)
            obj.rotation_euler.z = (i * 2.39996) % tau
            scale = radius/3.2
            height = radius + (1 if far else 4.2) + radius
            obj.scale = (scale, scale*(.93+.065*cos(i)), height/7.4*(1+.07*sin(i)))
            collection.objects.link(obj)
