"""生成 S截图 的应用图标，遵循本机统一图标规范。

规范来源：E:\\AigcWorkbench\\scripts\\make-icons.py
- 1024 主图：圆角方形对角渐变 + 左上柔光 + 居中白色大写字母
- 圆角半径 = 22%，字母字号 = 68%，按字形包围盒光学居中
- 同时产出多尺寸 ICO（16/24/32/48/64/128/256）、512/128 PNG 与 SVG
- 同一几何供 exe、桌面快捷方式、托盘共用

S截图的配色避开已有 A 紫 / C 橙 / D 蓝 / S 青绿，使用翠绿。
用法：.venv\\Scripts\\python.exe scripts\\make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SIZE = 1024
SIZES = [16, 24, 32, 48, 64, 128, 256]

# S截图：翠绿渐变。白字在 16px 仍可辨认，且与 A/C/D 三色区分。
PALETTE = ((22, 163, 74), (74, 222, 128))  # #16A34A -> #4ADE80
LETTER = "S"

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def gradient(size: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = (
                int(c1[0] + (c2[0] - c1[0]) * t),
                int(c1[1] + (c2[1] - c1[1]) * t),
                int(c1[2] + (c2[2] - c1[2]) * t),
            )
    return img


def build_master() -> Image.Image:
    c1, c2 = PALETTE
    bg = gradient(SIZE, c1, c2)

    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, SIZE - 1, SIZE - 1], radius=int(SIZE * 0.22), fill=255
    )

    # 左上柔光，和 A/C/D 三套图标保持同一光照。
    glow = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(glow).ellipse(
        [-SIZE * 0.25, -SIZE * 0.35, SIZE * 0.75, SIZE * 0.55], fill=70
    )
    glow = glow.filter(ImageFilter.GaussianBlur(SIZE * 0.06))
    bg = Image.composite(
        Image.new("RGB", (SIZE, SIZE), (255, 255, 255)),
        bg,
        glow.point(lambda v: int(v * 0.5)),
    )

    card = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    card.paste(bg, (0, 0), mask)

    # 按字形实际包围盒居中，避免不同字母上下留白不一致。
    draw = ImageDraw.Draw(card)
    font = load_font(int(SIZE * 0.68))
    box = draw.textbbox((0, 0), LETTER, font=font)
    width = box[2] - box[0]
    height = box[3] - box[1]
    x = (SIZE - width) / 2 - box[0]
    y = (SIZE - height) / 2 - box[1]
    draw.text((x, y), LETTER, font=font, fill=(255, 255, 255, 255))
    return card


def write_svg(path: Path) -> None:
    c1, c2 = PALETTE
    hex1 = "#%02X%02X%02X" % c1
    hex2 = "#%02X%02X%02X" % c2
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{hex1}"/>
      <stop offset="1" stop-color="{hex2}"/>
    </linearGradient>
  </defs>
  <rect width="512" height="512" rx="112" fill="url(#bg)"/>
  <text x="256" y="256" text-anchor="middle" dominant-baseline="central"
        font-family="Segoe UI, Arial, sans-serif" font-weight="700"
        font-size="318" fill="#fff">{LETTER}</text>
</svg>
'''
    path.write_text(svg, encoding="utf-8")


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    master = build_master()

    master.save(ASSETS / "app.png", format="PNG")
    master.resize((512, 512), Image.LANCZOS).save(ASSETS / "app-512.png")
    master.resize((128, 128), Image.LANCZOS).save(ASSETS / "app-128.png")

    frames = [master.resize((s, s), Image.LANCZOS) for s in SIZES]
    ico = ASSETS / "app.ico"
    frames[-1].save(
        ico,
        format="ICO",
        sizes=[(s, s) for s in SIZES],
        append_images=frames[:-1],
    )
    write_svg(ASSETS / "app.svg")
    print(f"written: {ico} ({ico.stat().st_size} bytes, {len(SIZES)} sizes)")
    print(f"written: {ASSETS / 'app.png'}, app-512.png, app-128.png, app.svg")
    print(f"palette: #{PALETTE[0][0]:02X}{PALETTE[0][1]:02X}{PALETTE[0][2]:02X} -> "
          f"#{PALETTE[1][0]:02X}{PALETTE[1][1]:02X}{PALETTE[1][2]:02X}")


if __name__ == "__main__":
    main()
