"""Siatka źródłowa generatorów: wypukłe ściany z materiałem i UV, zapis do OBJ, który czyta warsztat ZenBridge (geometry_import_obj).

`facing` to strona widoczna. W siatce ZenGin iloczyn (b-a)x(c-a) wskazuje przeciwnie do strony widocznej.
"""
import math


def newell(points):
    x = y = z = 0.0
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        x += (a[1] - b[1]) * (a[2] + b[2])
        y += (a[2] - b[2]) * (a[0] + b[0])
        z += (a[0] - b[0]) * (a[1] + b[1])
    return x, y, z


def planar_uv(points, normal, scale):
    ax, ay, az = (abs(c) for c in normal)
    if ay >= ax and ay >= az:
        return [(p[0] / scale, p[2] / scale) for p in points]
    if ax >= az:
        return [(p[2] / scale, -p[1] / scale) for p in points]
    return [(p[0] / scale, -p[1] / scale) for p in points]


class Mesh:
    def __init__(self):
        self.faces = []  # (materiał, punkty, uv)

    def poly(self, material, points, facing, scale=400.0, uv=None):
        n = newell(points)
        size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if size < 1e-3:
            return
        if n[0] * facing[0] + n[1] * facing[1] + n[2] * facing[2] > 0:  # normalna widoczna = -newell
            points = points[::-1]
            uv = uv[::-1] if uv else None
        self.faces.append((material, [tuple(p) for p in points], uv or planar_uv(points, n, scale)))

    def extend(self, other, origin=(0.0, 0.0, 0.0), yaw=0.0):
        s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
        for material, points, uv in other.faces:
            self.faces.append((material, [(origin[0] + p[0] * c + p[2] * s, origin[1] + p[1], origin[2] - p[0] * s + p[2] * c) for p in points], uv))

    def fit_walls(self, material, bottom, height):
        """Ściany z tego materiału dostają teksturę raz na wysokość kondygnacji, liczoną od posadzki: bez szwu w połowie muru."""
        for index, (name, points, uv) in enumerate(self.faces):
            n = newell(points)
            if name == material and abs(n[1]) < 0.2 * math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2):
                along = 2 if abs(n[0]) >= abs(n[2]) else 0
                self.faces[index] = (name, points, [(p[along] / height, (bottom + height - p[1]) / height) for p in points])

    def write_obj(self, path, textures=None):
        """Wspólne wierzchołki są zapisywane raz. textures: materiał -> plik tekstury (domyślnie NAZWA.TGA, dla portali brak)."""
        index, order = {}, sorted(self.faces, key=lambda f: f[0])
        materials = sorted({f[0] for f in order})
        with open(path.with_suffix(".mtl"), "w", encoding="ascii", newline="\n") as out:
            for m in materials:
                texture = (textures or {}).get(m, "" if m.startswith("P:") else m + ".TGA")
                out.write(f"newmtl {m}\nKd 1 1 1\n" + (f"map_Kd {texture}\n" if texture else ""))
        with open(path, "w", encoding="ascii", newline="\n") as out:
            out.write(f"mtllib {path.with_suffix('.mtl').name}\n")
            current, t = None, 1
            for material, points, uv in order:
                if material != current:
                    out.write(f"usemtl {material}\n")
                    current = material
                corners = []
                for p, q in zip(points, uv):
                    key = tuple(round(c, 3) for c in p)
                    if key not in index:
                        index[key] = len(index) + 1
                        out.write(f"v {key[0]:.3f} {key[1]:.3f} {key[2]:.3f}\n")
                    out.write(f"vt {q[0]:.5f} {1.0 - q[1]:.5f}\n")
                    corners.append(f"{index[key]}/{t}")
                    t += 1
                out.write("f " + " ".join(corners) + "\n")
        return len(order)


def clip(points, uv, plane, keep_inside):
    """Przycięcie wypukłej ściany półprzestrzenią. plane: (nx, ny, nz, d), wewnątrz = n·p <= d. Zwraca (punkty, uv) albo None."""
    nx, ny, nz, d = plane
    side = [nx * p[0] + ny * p[1] + nz * p[2] - d for p in points]
    if not keep_inside:
        side = [-s for s in side]
    if all(s <= 0.01 for s in side):
        return points, uv
    if all(s >= -0.01 for s in side):
        return None
    out, tex = [], []
    for i, p in enumerate(points):
        j = (i + 1) % len(points)
        if side[i] <= 0:
            out.append(p)
            tex.append(uv[i])
        if (side[i] < 0 < side[j]) or (side[j] < 0 < side[i]):
            u = side[i] / (side[i] - side[j])
            out.append(tuple(p[a] + u * (points[j][a] - p[a]) for a in range(3)))
            tex.append(tuple(uv[i][a] + u * (uv[j][a] - uv[i][a]) for a in (0, 1)))
    return (out, tex) if len(out) >= 3 else None


def footprint_planes(cx, cz, half_w, half_d, yaw):
    """Cztery płaszczyzny pionowe obróconego prostokąta (obrót jak w Mesh.extend)."""
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    out = []
    for ax, az, h in ((c, -s, half_w), (-c, s, half_w), (s, c, half_d), (-s, -c, half_d)):
        out.append((ax, 0.0, az, ax * cx + az * cz + h))
    return out


def subtract_prism(mesh, planes, only=None):
    """Wycina z siatki wszystko wewnątrz graniastosłupa wypukłego; ściany przecięte dzielą się na wypukłe kawałki. Zwraca liczbę zmienionych ścian."""
    result, touched = [], 0
    for material, points, uv in mesh.faces:
        if (only and not only(material, points)) or any(min(p[0] * a + p[1] * b + p[2] * c for p in points) >= d - 0.01 for a, b, c, d in planes):
            result.append((material, points, uv))
            continue
        touched += 1
        rest = (points, uv)
        for plane in planes:
            outside = clip(*rest, plane, keep_inside=False)
            if outside:
                n = newell(outside[0])
                if n[0] ** 2 + n[1] ** 2 + n[2] ** 2 > 1e-4:
                    result.append((material, *outside))
            rest = clip(*rest, plane, keep_inside=True)
            if rest is None:
                break
    mesh.faces = result
    return touched


class Edges:
    """Krawędzie siatki w rzucie XZ. Silnik gubi podłoże pod punktem leżącym na wierzchołku albo krawędzi: postać spada pod teren, a zwykła gra
    kończy się wtedy awarią przy rysowaniu nieba (zmierzone bez wtyczki, ziarno 21)."""

    def __init__(self, faces, cell=400.0):
        self.cell, self.grid = cell, {}
        for _, points, _ in faces:
            for a, b in zip(points, points[1:] + points[:1]):
                for i in range(int(min(a[0], b[0]) // cell), int(max(a[0], b[0]) // cell) + 1):
                    for k in range(int(min(a[2], b[2]) // cell), int(max(a[2], b[2]) // cell) + 1):
                        self.grid.setdefault((i, k), []).append((a[0], a[2], b[0], b[2]))

    def distance(self, x, z):
        least = self.cell * self.cell
        i, k = int(x // self.cell), int(z // self.cell)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                for ax, az, bx, bz in self.grid.get((i + u, k + v), ()):
                    dx, dz = bx - ax, bz - az
                    l2 = dx * dx + dz * dz
                    px, pz = x - ax, z - az
                    t = (px * dx + pz * dz) / l2 if l2 else 0.0
                    if t > 0.0:
                        t = min(t, 1.0)
                        px, pz = px - t * dx, pz - t * dz
                    d = px * px + pz * pz
                    if d < least:
                        least = d
        return math.sqrt(least)

    def clear_spot(self, x, z, need=14.0, reach=90.0):
        """Najbliższe (x, z) odległe o need od każdej krawędzi; gdy w zasięgu takiego nie ma, najlepsze znalezione."""
        best = (self.distance(x, z), x, z)
        radius = 10.0
        while best[0] < need and radius <= reach:
            for step in range(16):
                a = step * math.pi / 8
                p = (x + radius * math.cos(a), z + radius * math.sin(a))
                d = self.distance(*p)
                if d > best[0]:
                    best = (d, *p)
            radius += 10.0
        return best[1], best[2]


def paint_strip(mesh, line, width, material, scale):  # width: liczba albo lista szerokości w punktach łamanej
    """Maluje pas wzdłuż łamanej XZ: trójkąty terenu są przecinane na krawędzi pasa, więc droga ma dokładną szerokość mimo rzadkiej siatki."""
    widths = list(width) if isinstance(width, (list, tuple)) else [width] * len(line)
    offsets = []
    for i, p in enumerate(line):
        a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        dx, dz = b[0] - a[0], b[1] - a[1]
        size = math.hypot(dx, dz) or 1.0
        half = widths[i] / 2
        offsets.append(((p[0] - dz / size * half, p[1] + dx / size * half), (p[0] + dz / size * half, p[1] - dx / size * half)))
    painted = 0
    grid = {}
    cell = 1000.0
    for index, (_, points, _) in enumerate(mesh.faces):
        xs, zs = [p[0] for p in points], [p[2] for p in points]
        for i in range(int(min(xs) // cell), int(max(xs) // cell) + 1):
            for k in range(int(min(zs) // cell), int(max(zs) // cell) + 1):
                grid.setdefault((i, k), []).append(index)
    faces = {i: [f] for i, f in enumerate(mesh.faces)}  # numer pierwotnego trójkąta -> jego kawałki
    travelled = 0.0
    for number, ((a, b), (d, c)) in enumerate(zip(offsets, offsets[1:])):
        quad = [a, b, c, d]
        sx, sz, ex, ez = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (c[0] + d[0]) / 2, (c[1] + d[1]) / 2
        length = math.hypot(ex - sx, ez - sz) or 1.0
        ux, uz, start = (ex - sx) / length, (ez - sz) / length, travelled
        travelled += length
        w0, w1 = widths[number], widths[number + 1]

        def along(p):  # tekstury ścieżek Gothica mają pobocze na obu brzegach, więc U biegnie w poprzek drogi, a V wzdłuż
            forward = (p[0] - sx) * ux + (p[2] - sz) * uz
            wide = w0 + (w1 - w0) * min(1.0, max(0.0, forward / length))  # noqa: B023
            return ((p[0] - sx) * -uz + (p[2] - sz) * ux) / wide + 0.5, (start + forward) / scale  # noqa: B023
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(quad, quad[1:] + quad[:1]))
        if area < 0:
            quad.reverse()
        planes = []
        for p, q in zip(quad, quad[1:] + quad[:1]):
            nx, nz = q[1] - p[1], p[0] - q[0]
            size = math.hypot(nx, nz)
            if size > 1e-6:
                planes.append((nx / size, 0.0, nz / size, (nx * p[0] + nz * p[1]) / size))
        xs, zs = [p[0] for p in quad], [p[1] for p in quad]
        near = {n for i in range(int(min(xs) // cell), int(max(xs) // cell) + 1) for k in range(int(min(zs) // cell), int(max(zs) // cell) + 1) for n in grid.get((i, k), ())}
        for index in near:
            pieces = Mesh()
            keep = [f for f in faces[index] if f[0] == material]
            pieces.faces = [f for f in faces[index] if f[0] != material]
            inside = []
            for _, points, uv in pieces.faces:
                rest = (points, uv)
                for plane in planes:
                    rest = clip(*rest, plane, keep_inside=True)
                    if rest is None:
                        break
                if rest:
                    n = newell(rest[0])
                    if n[0] ** 2 + n[1] ** 2 + n[2] ** 2 > 1e-4:
                        inside.append((material, rest[0], [along(p) for p in rest[0]]))
            if inside:
                subtract_prism(pieces, planes)
                faces[index] = keep + pieces.faces + inside
                painted += len(inside)
    mesh.faces = [f for i in sorted(faces) for f in faces[i]]
    return painted
