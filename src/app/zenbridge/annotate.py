"""Rysowanie danych świata na klatce z silnika: linie i znaczniki 3D oraz podpisy. Bez zewnętrznych bibliotek."""
from . import imaging, spatial

# BGR, jak piksele klatki
WHITE, YELLOW, RED, GREEN = (255, 255, 255), (0, 230, 255), (60, 60, 255), (80, 255, 80)
CYAN, BLUE, PINK, ORANGE, VIOLET = (255, 230, 0), (255, 120, 40), (220, 120, 255), (0, 150, 255), (255, 80, 200)
NEAR = 5.0  # płaszczyzna przycinania przed kamerą

# Font 3x5: wiersze od góry, bit 2 = lewa kolumna.
_FONT = {c: tuple(int(r) for r in rows) for c, rows in {
    "A": "25755", "B": "65656", "C": "34443", "D": "65556", "E": "74647", "F": "74644", "G": "34553", "H": "55755", "I": "72227", "J": "11152", "K": "55655",
    "L": "44447", "M": "57755", "N": "65555", "O": "25552", "P": "65644", "Q": "25563", "R": "65655", "S": "34216", "T": "72222", "U": "55557", "V": "55552",
    "W": "55775", "X": "55255", "Y": "55222", "Z": "71247", "0": "75557", "1": "26227", "2": "71747", "3": "71317", "4": "55711", "5": "74717", "6": "74757",
    "7": "71122", "8": "75757", "9": "75717", "_": "00007", "-": "00700", ":": "02020", ".": "00002", " ": "00000"}.items()}


class Canvas:
    def __init__(self, width, height, bgra, camera):
        self.width, self.height, self.pixels, self.camera = width, height, bytearray(bgra), camera
        self._labels = []

    def _dot(self, x, y, colour):
        if 0 <= x < self.width and 0 <= y < self.height:
            at = (y * self.width + x) * 4
            self.pixels[at:at + 3] = bytes(colour)

    def _segment(self, ax, ay, bx, by, colour):
        """Odcinek przycięty do obrazu (Liang-Barsky), potem rasteryzacja."""
        dx, dy, t0, t1 = bx - ax, by - ay, 0.0, 1.0
        for p, q in ((-dx, ax), (dx, self.width - 1 - ax), (-dy, ay), (dy, self.height - 1 - ay)):
            if p == 0:
                if q < 0:
                    return False
                continue
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
        if t0 > t1:
            return False
        ax, ay, bx, by = ax + dx * t0, ay + dy * t0, ax + dx * t1, ay + dy * t1
        steps = int(max(abs(bx - ax), abs(by - ay))) + 1
        for i in range(steps + 1):
            x, y = round(ax + (bx - ax) * i / steps), round(ay + (by - ay) * i / steps)
            self._dot(x, y, colour)
            self._dot(x + 1, y, colour)
        return True

    def line(self, a, b, colour):
        """Odcinek w świecie; część za kamerą jest obcinana. Zwraca True, gdy coś narysowano."""
        f, eye = self.camera.forward, self.camera.position
        da, db = (sum((p[k] - eye[k]) * f[k] for k in range(3)) for p in (a, b))
        if da < NEAR and db < NEAR:
            return False
        if da < NEAR or db < NEAR:
            t = (NEAR - da) / (db - da)
            cut = [a[k] + (b[k] - a[k]) * t for k in range(3)]
            a, b = (cut, b) if da < NEAR else (a, cut)
        pa, pb = self.camera.project(a), self.camera.project(b)
        return bool(pa and pb) and self._segment(pa[0], pa[1], pb[0], pb[1], colour)

    def marker(self, point, colour, label=None):
        p = self.camera.project(point)
        if not p or p[2] < NEAR or not (0 <= p[0] < self.width and 0 <= p[1] < self.height):
            return 0
        x, y = round(p[0]), round(p[1])
        for d in range(-4, 5):
            for e in (0, 1):
                self._dot(x + d, y + e, colour)
                self._dot(x + e, y + d, colour)
        if label:
            self._labels.append((x + 7, y - 4, label, colour))
        return 1

    def box(self, lo, hi, colour, label=None):
        c = spatial.box_corners([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], lo, hi)
        edges = [(i, i | bit) for bit in (1, 2, 4) for i in range(8) if not i & bit]
        drawn = [self.line(c[i], c[j], colour) for i, j in edges]
        if not any(drawn):
            return 0
        if label:
            shown = [p for p in map(self.camera.project, c) if p and 0 <= p[0] < self.width and 0 <= p[1] < self.height]
            if shown:
                top = min(shown, key=lambda p: p[1])
                self._labels.append((round(top[0]), round(top[1]) - 12, label, colour))
        return 1

    def sphere(self, centre, radius, colour):
        import math
        drawn = False
        for axis in range(3):
            points = []
            for k in range(33):
                a = 2 * math.pi * k / 32
                offset = [radius * math.cos(a), radius * math.sin(a)]
                offset.insert(axis, 0.0)
                points.append([c + o for c, o in zip(centre, offset)])
            drawn = any([self.line(p, q, colour) for p, q in zip(points, points[1:])]) or drawn
        return int(drawn)

    def text(self, x, y, text, colour, size=2):
        text = "".join(ch if ch in _FONT else "-" for ch in text.upper())[:48]
        for py in range(y - size, y + 6 * size):  # ciemne tło, żeby napis był czytelny na każdym kadrze
            for px in range(x - size, x + len(text) * 4 * size):
                self._dot(px, py, (0, 0, 0))
        for i, ch in enumerate(text):
            for row, bits in enumerate(_FONT[ch]):
                for col in range(3):
                    if bits & (4 >> col):
                        for a in range(size):
                            for b in range(size):
                                self._dot(x + (i * 4 + col) * size + a, y + row * size + b, colour)

    def png(self):
        taken = []
        for x, y, label, colour in self._labels:  # podpisy na końcu; zachodzące na siebie są pomijane, a nie zamazywane
            box = (x, y, x + len(label) * 8, y + 12)
            if any(box[0] < t[2] and t[0] < box[2] and box[1] < t[3] and t[1] < box[3] for t in taken):
                continue
            taken.append(box)
            self.text(x, y, label, colour)
        return imaging.tga_to_png(imaging.bgra_to_tga(self.width, self.height, bytes(self.pixels)))
