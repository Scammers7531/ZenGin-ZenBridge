import sys, struct, zlib
def tga2png(src, dst):
    d = open(src, 'rb').read()
    w = d[12] | (d[13] << 8); h = d[14] | (d[15] << 8)
    px = d[18:18 + w * h * 4]
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = px[y * w * 4:(y + 1) * w * 4]
        for x in range(w):
            b, g, r, a = row[x*4], row[x*4+1], row[x*4+2], 255
            raw += bytes((r, g, b))
    def chunk(t, data):
        c = struct.pack('>I', len(data)) + t + data
        return c + struct.pack('>I', zlib.crc32(t + data) & 0xffffffff)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b'')
    open(dst, 'wb').write(png)
tga2png(sys.argv[1], sys.argv[2])
