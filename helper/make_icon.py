"""Draw the project's icon (a USB stick with a down arrow) and the images made from it.

    python make_icon.py

writes
    helper/icon.ico            the helper's window and the Open with launcher
    assets/icon.png            256 px, the logo at the top of the README
    assets/social_preview.png  1280 x 640, for GitHub's Settings > General > Social preview

Rerun this after changing the drawing. The icon is drawn with the standard library only: the shapes are
tested per pixel with supersampling for smooth edges, on a 64 x 64 design grid. In icon.ico, 16-64 px
images are 32-bit bitmaps and 256 px is PNG (what Windows expects). The social preview's text is set
with Windows' own System.Drawing (through PowerShell), since Python has no font renderer built in.
"""
import os
import struct
import subprocess
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
SOCIAL_TITLE = "Orca Slicer → Prusa"
SOCIAL_LINES = ["Binary G-code, USB stick and PrusaLink", "for Orca Slicer on Windows"]
SIZES = (16, 20, 24, 32, 40, 48, 64, 256)


def rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


def rounded_rect(x, y, w, h, r):
    def inside(px, py):
        if not (x <= px <= x + w and y <= py <= y + h):
            return False
        cx = min(max(px, x + r), x + w - r)
        cy = min(max(py, y + r), y + h - r)
        return (px - cx) ** 2 + (py - cy) ** 2 <= r * r
    return inside


def capsule(x1, y1, x2, y2, r):
    """A line from (x1, y1) to (x2, y2) drawn r wide on each side, with round ends."""
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy

    def inside(px, py):
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
        return (px - x1 - t * dx) ** 2 + (py - y1 - t * dy) ** 2 <= r * r
    return inside


def union(*shapes):
    return lambda px, py: any(s(px, py) for s in shapes)


# Back to front, on the 64 x 64 grid.
LAYERS = [
    (rounded_rect(22, 44, 20, 16, 2), rgb("#B4B2A9")),   # connector
    (rounded_rect(26, 49, 4, 5, 0), rgb("#5F5E5A")),     # its two holes
    (rounded_rect(34, 49, 4, 5, 0), rgb("#5F5E5A")),
    (rounded_rect(16, 4, 32, 42, 7), rgb("#2C2C2A")),    # body
    (union(capsule(32, 12, 32, 32, 3), capsule(23, 25, 32, 34, 3), capsule(32, 34, 41, 25, 3)),
     rgb("#EF7A27")),                                     # arrow
]


def render(size):
    """size x size RGBA rows, top row first."""
    n = 8 if size <= 64 else 3  # samples per pixel side
    scale = 64 / size
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            r = g = b = a = 0.0
            for sy in range(n):
                for sx in range(n):
                    px, py = (x + (sx + 0.5) / n) * scale, (y + (sy + 0.5) / n) * scale
                    for inside, color in reversed(LAYERS):  # front-most shape that covers the sample
                        if inside(px, py):
                            r, g, b, a = r + color[0], g + color[1], b + color[2], a + 1
                            break
            k = n * n
            row += bytes((round(r / a) if a else 0, round(g / a) if a else 0, round(b / a) if a else 0,
                          round(255 * a / k)))
        rows.append(bytes(row))
    return rows


def bmp_entry(size, rows):
    """An icon image as a 32-bit DIB: header (double height for the mask), BGRA bottom-up, AND mask."""
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    pixels = b"".join(bytes(v for i in range(0, len(row), 4) for v in (row[i + 2], row[i + 1], row[i], row[i + 3]))
                      for row in reversed(rows))
    mask = bytes(((size + 31) // 32) * 4 * size)  # all zero: the alpha channel decides
    return header + pixels + mask


def png_entry(size, rows):
    return png(size, size, rows)


def png(width, height, rows):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    images = []
    for size in SIZES:
        rows = render(size)
        images.append((size, png_entry(size, rows) if size >= 256 else bmp_entry(size, rows)))
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for size, data in images:
        out += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    out += b"".join(data for _, data in images)
    path = os.path.join(HERE, "icon.ico")
    with open(path, "wb") as f:
        f.write(out)
    print(f"wrote {path} ({len(out)} bytes, sizes {', '.join(map(str, SIZES))})")

    os.makedirs(ASSETS, exist_ok=True)
    path = os.path.join(ASSETS, "icon.png")
    with open(path, "wb") as f:
        f.write(png_entry(256, render(256)))
    print("wrote", path)
    social_preview(os.path.join(ASSETS, "social_preview.png"))


# The icon on the left, the text on the right, on a light warm gray; the text is shrunk to fit if needed.
SOCIAL_SCRIPT = r"""
Add-Type -AssemblyName System.Drawing
$W, $H = 1280, 640
$bmp = New-Object System.Drawing.Bitmap $W, $H
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAliasGridFit'; $g.InterpolationMode = 'HighQualityBicubic'
$g.Clear([System.Drawing.ColorTranslator]::FromHtml('#F1EFE8'))
$icon = [System.Drawing.Image]::FromFile($env:ICON_PNG)
$g.DrawImage($icon, 90, 100, 440, 440)
$left, $right = 560, ($W - 80)
function Fit($text, $style, $size) {
    do { $f = New-Object System.Drawing.Font 'Segoe UI', $size, $style, 'Pixel'; $size -= 2 }
    while ($g.MeasureString($text, $f).Width -gt ($right - $left) -and $size -gt 10)
    return $f
}
$title = Fit $env:SOCIAL_TITLE 'Bold' 76
$lines = $env:SOCIAL_LINES -split "`n"
$body = Fit ($lines | Sort-Object Length -Descending | Select-Object -First 1) 'Regular' 38
$titleH = $g.MeasureString($env:SOCIAL_TITLE, $title).Height
$lineH = $body.GetHeight($g) * 1.15
$y = ($H - ($titleH + 24 + $lineH * $lines.Count)) / 2
$g.DrawString($env:SOCIAL_TITLE, $title, (New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml('#2C2C2A'))), $left, $y)
$y += $titleH + 24
$brush = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml('#5F5E5A'))
foreach ($l in $lines) { $g.DrawString($l, $body, $brush, $left, $y); $y += $lineH }
$accent = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml('#EF7A27'))
$g.FillRectangle($accent, 0, ($H - 16), $W, 16)
$bmp.Save($env:OUT_PNG, [System.Drawing.Imaging.ImageFormat]::Png)
$icon.Dispose(); $g.Dispose(); $bmp.Dispose()
"""


def social_preview(path):
    with tempfile.TemporaryDirectory() as tmp:
        icon = os.path.join(tmp, "icon.png")
        with open(icon, "wb") as f:
            f.write(png_entry(440, render(440)))
        env = dict(os.environ, ICON_PNG=icon, OUT_PNG=path, SOCIAL_TITLE=SOCIAL_TITLE, SOCIAL_LINES="\n".join(SOCIAL_LINES))
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SOCIAL_SCRIPT], env=env, check=True)
    print("wrote", path)


if __name__ == "__main__":
    main()
