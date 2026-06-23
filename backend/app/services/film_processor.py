"""
胶片风格滤镜引擎 — 多胶片模拟

支持多种经典胶片风格，每种胶片有独立的：
- LUT 色彩映射（RGB 曲线）
- 饱和度、对比度
- 颗粒强度、暗角、褪色程度
- 黑白胶卷特殊处理
"""

from copy import deepcopy
from dataclasses import dataclass, field
from io import BytesIO
from math import exp
from pathlib import Path
from typing import Optional, Protocol
import uuid

from PIL import Image, ImageEnhance, ImageFilter


# ═══════════════════════════════════════════════════
#  胶片配置
# ═══════════════════════════════════════════════════

@dataclass
class FilmProfile:
    """一种胶片风格的全部参数"""
    name: str
    label: str
    description: str

    # 色彩
    saturation: float = 0.65      # 饱和度倍率
    contrast: float = 1.15        # 对比度倍率
    fade_amount: int = 18         # 暗部抬升（灰雾）

    # 颗粒
    grain_intensity: float = 25   # 颗粒强度（0=无）
    grain_opacity: float = 0.12   # 颗粒混合度

    # 暗角
    vignette_strength: float = 0.5

    # 曝光补偿（EV 值，一般预设为 0）
    exposure_ev: float = 0.0

    # 是否黑白
    is_bw: bool = False
    # 黑白通道混合权重 (R, G, B)
    bw_mix: tuple[float, float, float] = (0.3, 0.59, 0.11)

    # RGB 通道曲线调整
    # 每个通道独立定义, 值为 (shadow_pull, highlight_boost, teal_orange_bias)
    # shadow_pull < 0 暗部压暗, > 0 暗部抬升
    # highlight_boost < 0 亮部抑制, > 0 亮部提亮
    # tone_bias: 色调偏移 (r, g, b) 应用于暗部和亮部
    r_curve: tuple[float, float, str] = (0, 0.08, "orange")
    g_curve: tuple[float, float, str] = (-0.05, 0.02, "neutral")
    b_curve: tuple[float, float, str] = (0.12, -0.08, "teal")

    # letterbox
    letterbox_aspect: float = 2.35


@dataclass
class ManualAdjustments:
    """
    手动调整参数，叠加在胶片预设之上
    值为 None 表示使用预设默认值
    """
    # 曝光补偿 (-2.0 ~ +2.0 EV)
    exposure: Optional[float] = None
    # 对比度 (-100 ~ +100, 相对预设的偏移)
    contrast: Optional[int] = None
    # 饱和度 (-100 ~ +100, 相对预设的偏移)
    saturation: Optional[int] = None
    # 色温 (-100 ~ +100, 负=冷/正=暖)
    temperature: Optional[int] = None
    # 暗部 (-100 ~ +100, 负=压暗/正=抬升)
    shadows: Optional[int] = None
    # 亮部 (-100 ~ +100, 负=抑制/正=提亮)
    highlights: Optional[int] = None
    # 褪色/黑场提升 (0~100)
    fade: Optional[int] = None
    # 颗粒强度 (0~100, 0=关闭)
    grain: Optional[int] = None
    # 暗角强度 (0~100, 0=关闭)
    vignette: Optional[int] = None


# ═══════════════════════════════════════════════════


def merge_manual(profile: FilmProfile, manual: ManualAdjustments) -> FilmProfile:
    """
    将手动调整参数合并到胶片预设中
    
    手动参数作为增量/偏移叠加在预设基础上。
    """
    p = deepcopy(profile)

    if manual is None:
        return p

    # 对比度偏移
    if manual.contrast is not None:
        delta = manual.contrast / 100.0 * 0.5  # ±100 → ±0.5
        p.contrast = max(0.3, min(3.0, p.contrast + delta))

    # 饱和度偏移
    if manual.saturation is not None:
        delta = manual.saturation / 100.0 * 0.8  # ±100 → ±0.8
        p.saturation = max(0.0, min(3.0, p.saturation + delta))

    # 曝光补偿：整体亮度调整
    if manual.exposure is not None:
        # 曝光值存储为亮度系数，后面处理时用
        p.exposure_ev = manual.exposure
    else:
        p.exposure_ev = 0.0

    # 色温
    if manual.temperature is not None:
        temp_offset = manual.temperature / 100.0 * 0.15
        # 色温偏移：暖(+)=R↑ B↓  冷(-)=R↓ B↑
        r_s, r_h, r_tag = p.r_curve
        b_s, b_h, b_tag = p.b_curve
        p.r_curve = (r_s, r_h + temp_offset * 0.5, "warm" if temp_offset > 0 else "neutral")
        p.b_curve = (b_s, b_h - temp_offset * 0.5, "cool" if temp_offset < 0 else "teal")

    # 暗部/亮部偏移
    if manual.shadows is not None:
        shadow_delta = manual.shadows / 100.0 * 0.2
        r_s, r_h, r_b = p.r_curve
        g_s, g_h, g_b = p.g_curve
        b_s, b_h, bb_b = p.b_curve
        p.r_curve = (r_s + shadow_delta, r_h, r_b)
        p.g_curve = (g_s + shadow_delta, g_h, g_b)
        p.b_curve = (b_s + shadow_delta * 0.7, b_h, bb_b)

    if manual.highlights is not None:
        hl_delta = manual.highlights / 100.0 * 0.2
        r_s, r_h, r_b = p.r_curve
        g_s, g_h, g_b = p.g_curve
        b_s, b_h, bb_b = p.b_curve
        p.r_curve = (r_s, r_h + hl_delta, r_b)
        p.g_curve = (g_s, g_h + hl_delta, g_b)
        p.b_curve = (b_s, b_h + hl_delta * 0.7, bb_b)

    # 褪色
    if manual.fade is not None:
        p.fade_amount = int(manual.fade * 0.5)  # 0-100 映射到 0-50

    # 颗粒
    if manual.grain is not None:
        if manual.grain == 0:
            p.grain_intensity = 0
            p.grain_opacity = 0
        else:
            p.grain_intensity = manual.grain * 0.8
            p.grain_opacity = 0.05 + manual.grain / 100.0 * 0.25

    # 暗角
    if manual.vignette is not None:
        p.vignette_strength = manual.vignette / 100.0 * 0.7

    return p


# ═══════════════════════════════════════════════════
#  胶片预设库
# ═══════════════════════════════════════════════════

FILM_PRESETS: dict[str, FilmProfile] = {}


def _register(p: FilmProfile):
    FILM_PRESETS[p.name] = p
    return p


# ── 1. Kodak Portra 400 ──────────────────────────
# 经典人像卷：暖肤色、柔和对比、淡雅
Portra = _register(FilmProfile(
    name="portra",
    label="Kodak Portra 400",
    description="暖调人像卷，肤色柔和，对比适中",
    saturation=0.60,
    contrast=1.10,
    fade_amount=22,
    grain_intensity=20,
    grain_opacity=0.10,
    vignette_strength=0.4,
    r_curve=(-0.02, 0.10, "orange"),
    g_curve=(0.0, 0.02, "neutral"),
    b_curve=(0.08, -0.05, "teal"),
))

# ── 2. Fuji Pro 400H ─────────────────────────────
# 日系风：偏冷、绿调阴影、柔和
Pro400H = _register(FilmProfile(
    name="pro400h",
    label="Fuji Pro 400H",
    description="日系清新风，偏冷色调，绿色阴影",
    saturation=0.55,
    contrast=1.05,
    fade_amount=28,
    grain_intensity=22,
    grain_opacity=0.12,
    vignette_strength=0.35,
    r_curve=(0.0, 0.05, "neutral"),
    g_curve=(0.05, 0.03, "green"),
    b_curve=(0.15, -0.03, "cyan"),
))

# ── 3. Kodak Tri-X 400 ───────────────────────────
# 经典黑白：高对比、粗颗粒
TriX = _register(FilmProfile(
    name="trix",
    label="Kodak Tri-X 400",
    description="经典黑白卷，高对比，粗颗粒",
    saturation=0.0,
    contrast=1.40,
    fade_amount=12,
    grain_intensity=45,
    grain_opacity=0.20,
    vignette_strength=0.6,
    is_bw=True,
    bw_mix=(0.30, 0.50, 0.20),
    r_curve=(-0.08, 0.12, "neutral"),
    g_curve=(0.0, 0.0, "neutral"),
    b_curve=(0.0, 0.0, "neutral"),
))

# ── 4. Fuji Velvia 50 ────────────────────────────
# 反转片：极高饱和、鲜艳、细腻
Velvia = _register(FilmProfile(
    name="velvia",
    label="Fuji Velvia 50",
    description="反转片，高饱和鲜艳，对比强烈",
    saturation=1.25,
    contrast=1.30,
    fade_amount=5,
    grain_intensity=10,
    grain_opacity=0.06,
    vignette_strength=0.5,
    r_curve=(0.0, 0.15, "warm"),
    g_curve=(0.02, 0.05, "neutral"),
    b_curve=(0.0, -0.05, "cool"),
))

# ── 5. Cinestill 800T ────────────────────────────
# 电影卷：青蓝阴影、橙黄高光、粗颗粒
Cinestill = _register(FilmProfile(
    name="cinestill",
    label="Cinestill 800T",
    description="电影感，青蓝暗部，暖色高光，粗颗粒",
    saturation=0.70,
    contrast=1.20,
    fade_amount=15,
    grain_intensity=30,
    grain_opacity=0.15,
    vignette_strength=0.55,
    r_curve=(-0.05, 0.15, "orange"),
    g_curve=(-0.03, 0.0, "neutral"),
    b_curve=(0.20, -0.12, "teal"),
))

# ── 6. Kodak Ektar 100 ───────────────────────────
# 鲜艳卷：红蓝突出、细腻
Ektar = _register(FilmProfile(
    name="ektar",
    label="Kodak Ektar 100",
    description="鲜艳卷，红蓝突出，高饱和",
    saturation=1.0,
    contrast=1.20,
    fade_amount=8,
    grain_intensity=12,
    grain_opacity=0.06,
    vignette_strength=0.45,
    r_curve=(0.0, 0.12, "warm"),
    g_curve=(0.02, 0.03, "neutral"),
    b_curve=(0.05, -0.05, "cool"),
))

# ── 7. Ilford HP5 Plus ───────────────────────────
# 黑白卷：柔和对比、细腻颗粒
HP5 = _register(FilmProfile(
    name="hp5",
    label="Ilford HP5 Plus",
    description="经典黑白，对比自然，颗粒细腻",
    saturation=0.0,
    contrast=1.20,
    fade_amount=18,
    grain_intensity=28,
    grain_opacity=0.15,
    vignette_strength=0.5,
    is_bw=True,
    bw_mix=(0.25, 0.60, 0.15),
    r_curve=(-0.03, 0.08, "neutral"),
    g_curve=(0.0, 0.0, "neutral"),
    b_curve=(0.0, 0.0, "neutral"),
))


def list_presets() -> list[dict]:
    """返回所有胶片预设列表"""
    return [
        {"name": p.name, "label": p.label, "description": p.description}
        for p in FILM_PRESETS.values()
    ]


def get_preset(name: str) -> FilmProfile:
    """按名称获取胶片预设"""
    p = FILM_PRESETS.get(name)
    if not p:
        available = ", ".join(FILM_PRESETS.keys())
        raise ValueError(f"未知胶片风格 '{name}'，可选: {available}")
    return p


# ═══════════════════════════════════════════════════
#  LUT 构建
# ═══════════════════════════════════════════════════

def _build_s_curve(profile: FilmProfile) -> list[int]:
    """S 形对比度曲线 — 暗部压暗、亮部提亮"""
    table = []
    for i in range(256):
        x = i / 255.0
        if x < 0.5:
            y = 0.95 * (2 * x) ** (1.4 + profile.contrast - 1.0)
        else:
            y = 1.0 - 0.95 * (2 * (1 - x)) ** (1.4 + profile.contrast - 1.0)
        # 动态范围 + 褪色
        fade = profile.fade_amount / 255.0
        y = y * (1 - fade * 0.5) + fade * 0.5
        table.append(max(0, min(255, int(y * 255.0))))
    return table


def _build_channel_table(
    base_curve: list[int],
    shadow_pull: float,
    highlight_boost: float,
) -> list[int]:
    """生成单通道映射表（应用独立偏移）"""
    table = []
    for i in range(256):
        # 先从 S 曲线映射
        v = base_curve[i]
        x = v / 255.0
        # 暗部偏移
        if x < 0.4:
            x += shadow_pull * (1 - x / 0.4)
        # 亮部偏移
        if x > 0.6:
            x += highlight_boost * ((x - 0.6) / 0.4)
        table.append(max(0, min(255, int(x * 255.0))))
    return table


# ═══════════════════════════════════════════════════
#  图像处理函数
# ═══════════════════════════════════════════════════

def apply_color_grading(image: Image.Image, profile: FilmProfile) -> Image.Image:
    """应用胶片色彩分级（LUT 映射）"""
    r, g, b = image.split()
    base = _build_s_curve(profile)

    if profile.is_bw:
        # 黑白：通道混合
        r_tbl = _build_channel_table(base, profile.r_curve[0], profile.r_curve[1])
        g_tbl = _build_channel_table(base, profile.g_curve[0], profile.g_curve[1])
        b_tbl = _build_channel_table(base, profile.b_curve[0], profile.b_curve[1])

        r = r.point(r_tbl)
        g = g.point(g_tbl)
        b = b.point(b_tbl)
        gray = Image.merge("RGB", (r, g, b)).convert("L")
        # 通道混合
        mix = profile.bw_mix
        return Image.blend(
            Image.blend(gray.convert("RGB"), Image.merge("RGB", (gray, gray, gray)), 0.5),
            gray.convert("RGB"),
            0.5,
        )

    # 彩色：各通道独立映射
    r_tbl = _build_channel_table(base, profile.r_curve[0], profile.r_curve[1])
    g_tbl = _build_channel_table(base, profile.g_curve[0], profile.g_curve[1])
    b_tbl = _build_channel_table(base, profile.b_curve[0], profile.b_curve[1])

    r = r.point(r_tbl)
    g = g.point(g_tbl)
    b = b.point(b_tbl)

    return Image.merge("RGB", (r, g, b))


def add_film_grain(image: Image.Image, profile: FilmProfile) -> Image.Image:
    """添加胶片颗粒"""
    if profile.grain_intensity <= 0:
        return image

    grain = Image.effect_noise(image.size, profile.grain_intensity).convert("RGB")
    # 黑白卷用单色颗粒，彩卷用彩色颗粒
    if profile.is_bw:
        grain = grain.convert("L").convert("RGB")
    return Image.blend(image, grain, profile.grain_opacity)


def add_vignette(image: Image.Image, profile: FilmProfile) -> Image.Image:
    """暗角"""
    if profile.vignette_strength <= 0:
        return image

    w, h = image.size
    cx, cy = w / 2, h / 2
    max_r = ((cx) ** 2 + (cy) ** 2) ** 0.5
    strength = profile.vignette_strength

    v = Image.new("L", (w, h), 255)
    for y in range(h):
        for x in range(w):
            dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            ratio = min(1.0, dist / max_r)
            darken = max(0, 1.0 - ratio ** 2 * strength)
            v.putpixel((x, y), int(255 * darken))

    r, g, b = image.split()
    from PIL import ImageFilter
    v = v.filter(ImageFilter.GaussianBlur(radius=max(1, max_r * 0.03)))
    r = Image.blend(r, v, 0.20)
    g = Image.blend(g, v, 0.18)
    b = Image.blend(b, v, 0.28)
    return Image.merge("RGB", (r, g, b))


def adjust_fade_and_color(image: Image.Image, profile: FilmProfile) -> Image.Image:
    """褪色 + 饱和 + 对比度"""
    # 饱和度
    if profile.saturation != 1.0:
        image = ImageEnhance.Color(image).enhance(profile.saturation)

    # 褪色（暗部抬升）
    if profile.fade_amount > 0:
        white = Image.new("RGB", image.size, (
            int(profile.fade_amount * 0.9),
            int(profile.fade_amount * 0.85),
            int(profile.fade_amount * 0.95),
        ))
        image = Image.blend(image, white, 0.06)

    # 对比度
    if profile.contrast != 1.0:
        image = ImageEnhance.Contrast(image).enhance(profile.contrast)

    return image


def add_letterbox(image: Image.Image, aspect_ratio: float = 2.35) -> Image.Image:
    """宽银幕遮幅"""
    w, h = image.size
    target_h = int(w / aspect_ratio)
    if target_h >= h:
        return image
    bar_h = (h - target_h) // 2
    result = Image.new("RGB", (w, h), (0, 0, 0))
    result.paste(image, (0, 0))
    result.paste((0, 0, 0), (0, 0, w, bar_h))
    result.paste((0, 0, 0), (0, h - bar_h, w, h))
    return result


# ═══════════════════════════════════════════════════
#  主处理函数
# ═══════════════════════════════════════════════════

def process_film_style(
    image_bytes: bytes,
    style: str = "portra",
    add_grain: bool = True,
    add_vignette_effect: bool = True,
    add_letterbox_effect: bool = False,
    manual: Optional[ManualAdjustments] = None,
    output_dir: Optional[Path] = None,
) -> tuple[bytes, str]:
    """
    将图片处理为指定胶片风格，支持手动调整覆盖预设参数。

    参数:
        image_bytes: 原始图片
        style: 胶片风格名称 (portra, pro400h, trix, velvia, cinestill, ektar, hp5)
        add_grain: 颗粒感
        add_vignette_effect: 暗角
        add_letterbox_effect: 宽银幕 (2.35:1)
        manual: 手动调整参数，叠加在胶片预设之上
        output_dir: 保存目录

    返回:
        (处理后的 bytes, 文件名)
    """
    profile = get_preset(style)

    # 合并手动调整
    if manual:
        profile = merge_manual(profile, manual)

    img = Image.open(BytesIO(image_bytes)).convert("RGB")

    # 0. 曝光补偿（逐像素，先于其他处理）
    if profile.exposure_ev != 0:
        factor = 2.0 ** profile.exposure_ev
        img = img.point(lambda x: max(0, min(255, int(x * factor))))

    # 1. 色彩分级（LUT 映射）
    img = apply_color_grading(img, profile)

    # 2. 褪色 / 饱和 / 对比
    img = adjust_fade_and_color(img, profile)

    # 3. 颗粒
    if add_grain:
        img = add_film_grain(img, profile)

    # 4. 暗角
    if add_vignette_effect:
        img = add_vignette(img, profile)

    # 5. 宽银幕
    if add_letterbox_effect:
        img = add_letterbox(img, profile.letterbox_aspect)

    filename = f"{style}_{uuid.uuid4().hex}.jpg"
    output = BytesIO()
    img.save(output, format="JPEG", quality=92)
    result_bytes = output.getvalue()

    if output_dir:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        with open(output_dir / filename, "wb") as f:
            f.write(result_bytes)

    return result_bytes, filename
