"""Оживляет статичное фото в бесшовную MP4-«гифку» для Telegram.

Эффекты (все зациклены, первый и последний кадр совпадают):
  • медленное «дыхание» камеры: наезд + лёгкий сдвиг (параллакс-ощущение)
  • тёплое мерцание света, как от ламп Эдисона
  • мягкий световой блик, проходящий по кадру
  • пылинки, плавающие в лучах света
  • виньетка

Пример:
  python animate.py фото.png выход.mp4 --seconds 6 --dust 70
"""
import argparse
import math

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageFilter


def cover(img: Image.Image, w: int, h: int, scale: float) -> Image.Image:
    """Масштабирует фото с запасом `scale`, чтобы при движении не было пустых краёв."""
    tw, th = int(w * scale), int(h * scale)
    r = max(tw / img.width, th / img.height)
    img = img.resize((math.ceil(img.width * r), math.ceil(img.height * r)), Image.LANCZOS)
    left, top = (img.width - tw) // 2, (img.height - th) // 2
    return img.crop((left, top, left + tw, top + th))


def make_dust(n: int, w: int, h: int, seed: int):
    rng = np.random.default_rng(seed)
    return {
        "x": rng.uniform(0, w, n),
        "y": rng.uniform(0, h, n),
        "amp": rng.uniform(4, 18, n),
        "phase": rng.uniform(0, 2 * math.pi, n),
        "cycles": rng.integers(1, 3, n),  # сколько раз пылинка проходит кадр за цикл
        "size": rng.uniform(0.8, 2.4, n),
        "alpha": rng.uniform(0.25, 0.8, n),
    }


FONT = "C:/Windows/Fonts/bahnschrift.ttf"  # строгий DIN-шрифт с кириллицей — хорошо ложится на брутализм
BRASS = (201, 162, 96)


def _font(size: int, weight: str):
    from PIL import ImageFont

    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def text_layer(w: int, h: int, title: str, subtitle: str, kicker: str):
    """Готовит слой с текстом (RGBA) и параметры латунной линии. Текст — слева сверху."""
    from PIL import ImageDraw

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = int(w * 0.06), int(h * 0.09)
    if kicker:
        fk = _font(int(h * 0.040), "SemiBold")
        d.text((x, y), kicker.upper(), font=fk, fill=BRASS + (255,))
        y += int(h * 0.065)
    ft = _font(int(h * 0.105), "Bold")
    for line in title.split("\n"):
        d.text((x, y), line, font=ft, fill=(250, 246, 238, 255))
        y += int(h * 0.115)
    line_y = y + int(h * 0.012)
    y += int(h * 0.045)
    if subtitle:
        fs = _font(int(h * 0.046), "Light")
        for line in subtitle.split("\n"):
            d.text((x, y), line, font=fs, fill=(236, 228, 214, 235))
            y += int(h * 0.06)
    text_w = max(int(ft.getlength(t)) for t in title.split("\n")) if title else 0
    return np.asarray(layer, dtype=np.float32) / 255.0, (x, line_y, min(text_w, int(w * 0.35)))


def _ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def render(src: str, out: str, w: int, h: int, seconds: float, fps: int, dust_n: int, zoom: float, sweep: bool, seed: int,
           title: str = "", subtitle: str = "", kicker: str = "", static: bool = False):
    if static:  # статичная картинка: без движения камеры, пыли, бликов и мерцания — анимируется только текст
        zoom, dust_n, sweep = 0.0, 0, False
    base = cover(Image.open(src).convert("RGB"), w, h, 1.0 + zoom * 2 + 0.04)
    txt, (lx, ly, lw) = text_layer(w, h, title, subtitle, kicker) if (title or subtitle) else (None, (0, 0, 0))
    bw, bh = base.size
    frames = int(seconds * fps)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # виньетка
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vignette = np.clip(1.0 - 0.35 * np.clip(d - 0.55, 0, None) ** 1.6, 0.55, 1.0)[..., None]
    warm = np.array([1.0, 0.82, 0.55], dtype=np.float32)  # цвет тёплого света
    dust = make_dust(dust_n, w, h, seed)
    # мягкое затемнение левого верха, чтобы текст читался на любом фото
    shade = (np.clip(1 - (xx / (w * 0.75)), 0, 1) ** 1.3 * np.clip(1 - (yy / (h * 0.85)), 0, 1) ** 1.1 * 0.62)[..., None]

    writer = imageio_ffmpeg.write_frames(
        out, (w, h), fps=fps, codec="libx264", pix_fmt_out="yuv420p", quality=None, macro_block_size=2,
        output_params=["-crf", "22", "-preset", "slow", "-movflags", "+faststart", "-an"],
    )
    writer.send(None)
    for i in range(frames):
        t = i / frames  # 0..1, ровно один цикл
        a = 2 * math.pi * t

        # камера: наезд и сдвиг по окружности — бесшовно
        z = 1.0 + zoom * (1 - math.cos(a)) / 2
        cw, ch = (bw / (1.0 + zoom * 2 + 0.04)) / z * (1.0 + 0.0), (bh / (1.0 + zoom * 2 + 0.04)) / z
        move = 0.0 if static else 1.0
        cx = bw / 2 + math.sin(a) * (bw - cw) * 0.22 * move
        cy = bh / 2 + math.sin(a * 2 + 0.6) * (bh - ch) * 0.12 * move
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        frame = np.asarray(base.resize((w, h), Image.BICUBIC, box=box), dtype=np.float32) / 255.0

        # мерцание тёплого света
        flicker = 1.0 if static else 1.0 + 0.025 * math.sin(a * 3) + 0.012 * math.sin(a * 7 + 1.3)
        frame = frame * flicker

        # световой блик по диагонали: заходит из-за края и уходит за край
        if sweep:
            pos = -0.4 + 1.8 * t
            band = np.exp(-(((xx / w) * 0.8 + (yy / h) * 0.35 - pos) ** 2) / 0.012)[..., None]
            frame = frame + band * warm * 0.10

        # пылинки
        layer = np.zeros((h, w), dtype=np.float32)
        px = (dust["x"] + dust["amp"] * np.sin(a + dust["phase"])) % w
        py = (dust["y"] - t * h * dust["cycles"] * 0.6) % h
        tw = 0.6 + 0.4 * np.sin(a * 2 + dust["phase"] * 3)  # мерцание пылинок
        for x, y, s, al, k in zip(px, py, dust["size"], dust["alpha"], tw):
            x0, x1 = int(max(x - 4, 0)), int(min(x + 5, w))
            y0, y1 = int(max(y - 4, 0)), int(min(y + 5, h))
            if x1 <= x0 or y1 <= y0:
                continue
            gx, gy = xx[y0:y1, x0:x1] - x, yy[y0:y1, x0:x1] - y
            layer[y0:y1, x0:x1] += al * k * np.exp(-(gx ** 2 + gy ** 2) / (2 * s ** 2))
        # пыль видна сильнее там, где светло
        lum = frame.mean(axis=2, keepdims=True)
        frame = frame + layer[..., None] * warm * (0.35 + 0.65 * np.clip(lum, 0, 1)) * 0.55

        frame = np.clip(frame * vignette, 0, 1)

        # текст: затемнение под ним, выезд снизу + проявление, латунная линия прорисовывается
        if txt is not None:
            appear = _ease((t * seconds - 0.15) / 0.8)
            fade_out = _ease((seconds - t * seconds) / 0.45)  # к концу цикла текст мягко гаснет → бесшовно
            vis = min(appear, fade_out)
            frame = frame * (1 - shade * vis)
            dy = int((1 - appear) * h * 0.04)
            shifted = np.zeros_like(txt)
            shifted[dy:, :] = txt[: h - dy, :] if dy else txt
            al = shifted[..., 3:4] * vis
            frame = frame * (1 - al) + shifted[..., :3] * al
            grow = _ease((t * seconds - 0.55) / 0.9) * fade_out
            if grow > 0:
                x1 = lx + int(lw * grow)
                frame[ly:ly + 3, lx:x1] = np.array(BRASS, dtype=np.float32) / 255.0

        writer.send((frame * 255).astype(np.uint8).tobytes())
    writer.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--width", type=int, default=720)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--seconds", type=float, default=6)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--dust", type=int, default=60)
    p.add_argument("--zoom", type=float, default=0.06)
    p.add_argument("--no-sweep", action="store_true")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--title", default="", help="заголовок; перенос строки — \\n")
    p.add_argument("--subtitle", default="")
    p.add_argument("--kicker", default="", help="маленькая надпись над заголовком")
    p.add_argument("--static", action="store_true", help="картинка стоит на месте, анимируется только текст")
    a = p.parse_args()
    fix = lambda s: s.replace("\\n", "\n")  # noqa: E731
    render(a.src, a.out, a.width, a.height, a.seconds, a.fps, a.dust, a.zoom, not a.no_sweep, a.seed,
           fix(a.title), fix(a.subtitle), fix(a.kicker), a.static)
    print("готово:", a.out)


if __name__ == "__main__":
    main()
