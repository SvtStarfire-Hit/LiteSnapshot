"""生成 S截图 的应用图标：assets/app.png 与 assets/app.ico。

用法：.venv\\Scripts\\python.exe scripts\\make_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
SIZE = 1024


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("seguibl.ttf", "segoeuib.ttf", "arialbd.ttf"):
        path = Path("C:/Windows/Fonts") / name
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def _lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    scale = 2
    size = SIZE * scale
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    margin = round(size * 0.055)
    radius = round(size * 0.235)
    left, top = margin, margin
    right, bottom = size - margin, size - margin

    # 深蓝渐变底：逐行插值，再裁圆角。
    gradient = Image.new("RGBA", (size, size))
    gd = ImageDraw.Draw(gradient)
    c1, c2 = (13, 20, 38), (32, 61, 112)
    for y in range(size):
        gd.line([(0, y), (size, y)], fill=(*_lerp(c1, c2, y / size), 255))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (left, top, right, bottom), radius=radius, fill=255
    )
    image.paste(gradient, (0, 0), mask)

    # 内描边 + 顶部高光。
    draw = ImageDraw.Draw(image)
    inset = round(size * 0.018)
    draw.rounded_rectangle(
        (left + inset, top + inset, right - inset, bottom - inset),
        radius=max(1, radius - inset),
        outline=(120, 174, 255, 90),
        width=max(1, round(size * 0.006)),
    )
    draw.arc(
        (left, top, right, bottom),
        start=200,
        end=340,
        fill=(180, 215, 255, 80),
        width=max(1, round(size * 0.012)),
    )

    # 四角取景框，暗示截图。
    corner = round(size * 0.105)
    pad = round(size * 0.145)
    width = max(2, round(size * 0.022))
    accent = (96, 196, 255, 220)
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        x = pad if sx == 1 else size - pad
        y = pad if sy == 1 else size - pad
        draw.line(
            [(x, y + sy * corner), (x, y), (x + sx * corner, y)],
            fill=accent,
            width=width,
            joint="curve",
        )

    # 字母 S：白色主体 + 右下阴影。
    font = _font(round(size * 0.57))
    box = draw.textbbox((0, 0), "S", font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    tx = (size - tw) / 2 - box[0]
    ty = (size - th) / 2 - box[1] - round(size * 0.005)
    shadow = round(size * 0.012)
    draw.text((tx + shadow, ty + shadow), "S", font=font, fill=(0, 0, 0, 95))
    draw.text((tx, ty), "S", font=font, fill=(247, 250, 255, 255))

    # 底部一个截图快门点。
    r = round(size * 0.024)
    cx, cy = size // 2, round(size * 0.805)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(88, 220, 160, 235))

    final = image.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    png_path = ASSETS / "app.png"
    ico_path = ASSETS / "app.ico"
    final.save(png_path, format="PNG")
    final.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"written: {png_path}")
    print(f"written: {ico_path}")


if __name__ == "__main__":
    main()
