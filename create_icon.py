#!/usr/bin/env python3
"""
Gera o icone multi-resolucao (app_icon.ico) do UHDPaper Wallpaper Downloader
usando apenas Pillow, sem depender de fontes externas.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
ICON_PATH = BASE_DIR / "app_icon.ico"
ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int, int]:
    r = int(c1[0] + (c2[0] - c1[0]) * t)
    g = int(c1[1] + (c2[1] - c1[1]) * t)
    b = int(c1[2] + (c2[2] - c1[2]) * t)
    return (r, g, b, 255)


def generate_app_icon(output_path: Path = ICON_PATH) -> Path:
    """Renderiza o icone 512x512 RGBA e salva o .ico multi-resolucao."""
    size = 512
    margin = 24
    radius = 96

    # Gradiente vertical de azul-meia-noite para azul-ceu
    gradient = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(gradient)
    top_color = (15, 23, 42)
    mid_color = (29, 78, 216)
    bot_color = (14, 165, 233)

    for y in range(size):
        t = y / (size - 1)
        if t < 0.6:
            color = _lerp_color(top_color, mid_color, t / 0.6)
        else:
            color = _lerp_color(mid_color, bot_color, (t - 0.6) / 0.4)
        grad_draw.line([(0, y), (size, y)], fill=color)

    # Mascara de cantos arredondados
    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=255,
    )

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(gradient, (0, 0), mask)

    # Cena interna (sol e montanhas estilizadas)
    scene = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(scene)

    # Halo e sol ambar
    sun_cx, sun_cy = 344, 168
    draw.ellipse(
        [sun_cx - 72, sun_cy - 72, sun_cx + 72, sun_cy + 72],
        fill=(251, 191, 36, 70),
    )
    draw.ellipse(
        [sun_cx - 46, sun_cy - 46, sun_cx + 46, sun_cy + 46],
        fill=(253, 224, 71, 255),
    )

    # Montanha traseira
    draw.polygon(
        [(20, 405), (175, 228), (305, 345), (395, 255), (500, 395), (500, 500), (20, 500)],
        fill=(30, 58, 138, 235),
    )
    # Montanha frontal
    draw.polygon(
        [(20, 440), (140, 310), (265, 420), (365, 330), (500, 445), (500, 500), (20, 500)],
        fill=(15, 23, 42, 248),
    )

    # Recorta a cena dentro do tile arredondado
    canvas.paste(scene, (0, 0), mask)

    # Borda ciano nitida ao redor do tile
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)
    ov_draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        outline=(56, 189, 248, 240),
        width=16,
    )

    # Seta de download estilizada no canto inferior direito
    badge_cx, badge_cy, badge_r = 376, 376, 92
    ov_draw.ellipse(
        [badge_cx - badge_r, badge_cy - badge_r, badge_cx + badge_r, badge_cy + badge_r],
        fill=(14, 165, 233, 245),
        outline=(240, 249, 255, 255),
        width=12,
    )
    # Haste da seta
    ov_draw.rounded_rectangle(
        [badge_cx - 16, badge_cy - 48, badge_cx + 16, badge_cy + 12],
        radius=8,
        fill=(255, 255, 255, 255),
    )
    # Ponta da seta
    ov_draw.polygon(
        [
            (badge_cx - 42, badge_cy + 2),
            (badge_cx + 42, badge_cy + 2),
            (badge_cx, badge_cy + 50),
        ],
        fill=(255, 255, 255, 255),
    )

    final_icon = Image.alpha_composite(canvas, overlay)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final_icon.save(output_path, format="ICO", sizes=ICON_SIZES)
    return output_path


if __name__ == "__main__":
    generated = generate_app_icon()
    print(f"Icone gerado com sucesso: {generated} ({generated.stat().st_size} bytes)")
