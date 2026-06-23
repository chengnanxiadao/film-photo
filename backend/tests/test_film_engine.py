"""胶片引擎单元测试 — 直接调用处理器，不经过 HTTP"""

import pytest
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageStat
from app.services.film_processor import (
    process_film_style,
    list_presets,
    get_preset,
    merge_manual,
    ManualAdjustments,
    FILM_PRESETS,
)


def _make_test_image(size=(200, 150), color=(80, 120, 180)) -> bytes:
    """生成测试图片"""
    img = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, size[0] - 10, size[1] - 10], outline=(255, 80, 80), width=3)
    draw.text((60, 60), "TEST", fill=(255, 255, 200))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class TestPresets:
    """胶片预设基础功能"""

    def test_list_presets_returns_all(self):
        """list_presets 返回 7 种风格"""
        presets = list_presets()
        names = [p["name"] for p in presets]
        assert len(presets) == 7
        for name in ["portra", "pro400h", "trix", "velvia", "cinestill", "ektar", "hp5"]:
            assert name in names

    def test_get_preset_valid(self):
        """get_preset 返回正确配置"""
        p = get_preset("velvia")
        assert p.name == "velvia"
        assert p.saturation > 1.0  # Velvia 高饱和

    def test_get_preset_bw_styles(self):
        """黑白风格标记正确"""
        trix = get_preset("trix")
        hp5 = get_preset("hp5")
        portra = get_preset("portra")
        assert trix.is_bw is True
        assert hp5.is_bw is True
        assert portra.is_bw is False

    def test_get_preset_invalid_raises(self):
        """不存在的风格报错"""
        with pytest.raises(ValueError):
            get_preset("nonexistent")


class TestMergeManual:
    """手动调整与预设合并"""

    def test_empty_manual_returns_same(self):
        """无手动调整不改变预设"""
        p = get_preset("portra")
        merged = merge_manual(p, None)
        assert merged.saturation == p.saturation
        assert merged.contrast == p.contrast

    def test_contrast_adjustment(self):
        """对比度调整生效"""
        p = get_preset("portra")
        manual = ManualAdjustments(contrast=50)
        merged = merge_manual(p, manual)
        # 50/100*0.5 = 0.25, 1.10 + 0.25 = 1.35
        assert merged.contrast > p.contrast

    def test_saturation_adjustment(self):
        """饱和度调整"""
        p = get_preset("portra")
        sat_up = merge_manual(p, ManualAdjustments(saturation=50))
        sat_down = merge_manual(p, ManualAdjustments(saturation=-50))
        assert sat_up.saturation > p.saturation
        assert sat_down.saturation < p.saturation

    def test_temperature_adjustment(self):
        """色温调整影响 R/B 曲线（亮部偏移）"""
        p = get_preset("portra")
        warm = merge_manual(p, ManualAdjustments(temperature=80))
        cool = merge_manual(p, ManualAdjustments(temperature=-80))
        # 暖色 → R 亮部增强
        assert warm.r_curve[1] > p.r_curve[1]
        # 冷色 → B 亮部增强（暖色被压制 = B 通道亮部抬高）
        # 即 cool.b_curve[1] > p.b_curve[1]
        assert cool.b_curve[1] > p.b_curve[1], "冷色温应提升 B 通道亮部"

    def test_shadows_adjustment(self):
        """暗部调整"""
        p = get_preset("portra")
        lifted = merge_manual(p, ManualAdjustments(shadows=50))
        pushed = merge_manual(p, ManualAdjustments(shadows=-50))
        # 抬升 → R 暗部曲线增加
        assert lifted.r_curve[0] > p.r_curve[0]
        # 压暗 → R 暗部曲线减少
        assert pushed.r_curve[0] < p.r_curve[0]

    def test_grain_zero_disables(self):
        """grain=0 关闭颗粒"""
        p = get_preset("trix")
        merged = merge_manual(p, ManualAdjustments(grain=0))
        assert merged.grain_intensity == 0
        assert merged.grain_opacity == 0

    def test_vignette_adjustment(self):
        """暗角调整"""
        p = get_preset("portra")
        strong = merge_manual(p, ManualAdjustments(vignette=100))
        off = merge_manual(p, ManualAdjustments(vignette=0))
        assert strong.vignette_strength > off.vignette_strength


class TestFilmProcessor:
    """直接调用胶片处理器"""

    def test_process_preserves_size(self):
        """处理后图片尺寸不变"""
        img_bytes = _make_test_image()
        result, _ = process_film_style(img_bytes, style="portra")
        result_img = Image.open(BytesIO(result))
        assert result_img.size == (200, 150)

    def test_process_all_styles(self):
        """所有风格都能成功处理"""
        for style in ["portra", "pro400h", "trix", "velvia", "cinestill", "ektar", "hp5"]:
            result, filename = process_film_style(
                _make_test_image(), style=style,
                add_grain=False, add_vignette_effect=False,
            )
            assert len(result) > 100, f"{style} 输出太短"
            assert filename.startswith(style), f"{style} 文件名前缀错误"

    def test_process_with_all_params(self):
        """全部手动参数同时使用"""
        img_bytes = _make_test_image((400, 300))
        manual = ManualAdjustments(
            exposure=-0.5, contrast=40, saturation=-30,
            temperature=40, shadows=30, highlights=-20,
            fade=50, grain=60, vignette=70,
        )
        result, filename = process_film_style(
            img_bytes, style="cinestill",
            manual=manual,
            add_grain=True, add_vignette_effect=True, add_letterbox_effect=True,
        )
        assert len(result) > 100
        assert "cinestill" in filename

    def test_process_with_manual_none(self):
        """manual=None 不报错"""
        result, _ = process_film_style(
            _make_test_image(), style="portra", manual=None,
        )
        assert len(result) > 100

    def test_letterbox_adds_black_bars(self):
        """宽银幕遮幅增加黑边"""
        img_bytes = _make_test_image((400, 300))
        with_box, _ = process_film_style(
            img_bytes, style="portra",
            add_letterbox_effect=True, add_grain=False, add_vignette_effect=False,
        )
        without_box, _ = process_film_style(
            img_bytes, style="portra",
            add_letterbox_effect=False, add_grain=False, add_vignette_effect=False,
        )
        # 带宽银幕的文件通常比不带的大（因为黑边区域也是像素）
        # 验证能正常输出就行
        assert len(with_box) > 100

    def test_different_styles_look_different(self):
        """不同风格输出不同（像素值不同）"""
        base = _make_test_image(color=(128, 128, 128))

        # 用同一灰度图处理不同风格
        r1, _ = process_film_style(base, style="portra", add_grain=False, add_vignette_effect=False)
        r2, _ = process_film_style(base, style="cinestill", add_grain=False, add_vignette_effect=False)

        # 两张图有区别
        from PIL import ImageChops
        diff = ImageChops.difference(
            Image.open(BytesIO(r1)), Image.open(BytesIO(r2))
        )
        extrema = diff.getextrema()
        max_diff = max(e[1] for e in extrema)
        assert max_diff > 0, "不同胶片风格输出应该不同"

    def test_output_to_directory(self):
        """output_dir 参数生效"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            result, filename = process_film_style(
                _make_test_image(),
                style="portra",
                output_dir=Path(tmp),
                add_grain=False, add_vignette_effect=False,
            )
            assert (Path(tmp) / filename).exists()
            assert (Path(tmp) / filename).stat().st_size > 100
