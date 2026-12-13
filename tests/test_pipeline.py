# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
import numpy as np
import pytest

from phosphor_photo.core import lut as L
from phosphor_photo.core import pipeline as P
from phosphor_photo.core.edits import EditState, HSL_BANDS


def lum(img):
    return img @ P.LUMA


def test_default_state_is_just_the_display_transform(gradient):
    out = P.render(gradient, EditState())
    assert np.allclose(out, np.clip(P.srgb_encode(gradient), 0, 1), atol=1e-6)


def test_transfer_functions_roundtrip():
    x = np.linspace(0, 1, 1001, dtype=np.float32)
    assert np.abs(P.srgb_decode(P.srgb_encode(x)) - x).max() < 1e-5
    assert abs(float(P.srgb_encode(np.float32(0.18))) - 0.4614) < 1e-3  # 18% grey is ~0.46 encoded


def test_exposure_is_stops_in_linear_light(grey_card):
    out = P.render(grey_card, EditState(exposure=1.0))
    assert np.allclose(out, P.srgb_encode(np.float32(0.36)), atol=1e-5)
    out = P.render(grey_card, EditState(exposure=-2.0))
    assert np.allclose(out, P.srgb_encode(np.float32(0.045)), atol=1e-5)


def test_white_balance_moves_red_vs_blue_and_keeps_luminance(grey_card):
    warm = P.render(grey_card, EditState(temp=60))
    cool = P.render(grey_card, EditState(temp=-60))
    assert warm[0, 0, 0] > warm[0, 0, 2] and cool[0, 0, 2] > cool[0, 0, 0]
    base = lum(P.srgb_decode(P.render(grey_card, EditState())))[0, 0]
    assert abs(lum(P.srgb_decode(warm))[0, 0] - base) < 0.01
    mag = P.render(grey_card, EditState(tint=60))
    assert mag[0, 0, 1] < mag[0, 0, 0]  # magenta = less green


def test_contrast_pivots_on_mid_grey_and_spreads_tones():
    mid = np.full((4, 4, 3), P.srgb_decode(np.float32(0.5)), np.float32)
    assert np.allclose(P.render(mid, EditState(contrast=80)), 0.5, atol=1e-4)
    lo = np.full((4, 4, 3), P.srgb_decode(np.float32(0.3)), np.float32)
    hi = np.full((4, 4, 3), P.srgb_decode(np.float32(0.7)), np.float32)
    assert P.render(lo, EditState(contrast=60))[0, 0, 0] < 0.3
    assert P.render(hi, EditState(contrast=60))[0, 0, 0] > 0.7
    assert P.render(lo, EditState(contrast=-60))[0, 0, 0] > 0.3  # negative flattens


def test_contrast_keeps_hue(gradient):
    a = P.render(gradient, EditState())
    b = P.render(gradient, EditState(contrast=50))
    ra, rb = a[..., 0] / np.maximum(a[..., 1], 1e-3), b[..., 0] / np.maximum(b[..., 1], 1e-3)
    mask = (a.min(-1) > 0.1) & (b.max(-1) < 0.98)
    assert np.allclose(ra[mask], rb[mask], rtol=0.02)


def test_shadows_and_highlights_are_range_selective():
    dark = np.full((2, 2, 3), P.srgb_decode(np.float32(0.1)), np.float32)
    bright = np.full((2, 2, 3), P.srgb_decode(np.float32(0.9)), np.float32)
    base_d, base_b = P.render(dark, EditState())[0, 0, 0], P.render(bright, EditState())[0, 0, 0]
    assert P.render(dark, EditState(shadows=80))[0, 0, 0] > base_d + 0.05
    assert abs(P.render(bright, EditState(shadows=80))[0, 0, 0] - base_b) < 0.01
    assert P.render(bright, EditState(highlights=-80))[0, 0, 0] < base_b - 0.05
    assert abs(P.render(dark, EditState(highlights=-80))[0, 0, 0] - base_d) < 0.01


def test_highlight_recovery_uses_headroom():
    """Linear values above 1.0 (e.g. exposure pushed) come back with highlights down."""
    hot = np.full((2, 2, 3), 1.6, np.float32)
    assert P.render(hot, EditState())[0, 0, 0] == 1.0  # clipped
    assert P.render(hot, EditState(highlights=-100))[0, 0, 0] < 0.97


def test_blacks_and_whites():
    black = np.zeros((2, 2, 3), np.float32)
    assert P.render(black, EditState(blacks=100))[0, 0, 0] > 0.05  # lifted
    assert P.render(black, EditState(blacks=-100))[0, 0, 0] == 0.0
    grey = np.full((2, 2, 3), P.srgb_decode(np.float32(0.9)), np.float32)
    assert P.render(grey, EditState(whites=100))[0, 0, 0] > 0.95


def test_saturation_and_vibrance(gradient):
    grey = P.render(gradient, EditState(saturation=-100))
    assert np.allclose(grey[..., 0], grey[..., 1], atol=2e-3) and np.allclose(grey[..., 1], grey[..., 2], atol=2e-3)
    muted = np.array([[[0.30, 0.22, 0.18]]], np.float32)
    vivid = np.array([[[0.90, 0.05, 0.02]]], np.float32)

    def chroma(a):
        return float(a.max() - a.min())

    gain_m = chroma(P.render(muted, EditState(vibrance=80))) / chroma(P.render(muted, EditState()))
    gain_v = chroma(P.render(vivid, EditState(vibrance=80))) / chroma(P.render(vivid, EditState()))
    assert gain_m > gain_v > 0.99  # muted colours get boosted more than saturated ones


def test_hsl_band_is_selective():
    red = np.array([[[0.8, 0.05, 0.05]]], np.float32)
    blue = np.array([[[0.05, 0.1, 0.8]]], np.float32)
    s = EditState()
    s.hsl_sat[HSL_BANDS.index("Red")] = -100
    out_r, out_b = P.render(red, s), P.render(blue, s)
    assert np.ptp(out_r) < 0.1  # red fully desaturated -> nearly grey
    assert np.allclose(out_b, P.render(blue, EditState()), atol=1e-3)  # blue untouched
    s2 = EditState()
    s2.hsl_lum[HSL_BANDS.index("Blue")] = 100
    assert lum(P.render(blue, s2))[0, 0] > lum(P.render(blue, EditState()))[0, 0]
    s3 = EditState()
    s3.hsl_hue[HSL_BANDS.index("Red")] = 100  # red shifts towards orange: green rises
    assert P.render(red, s3)[0, 0, 1] > P.render(red, EditState())[0, 0, 1]


def test_hsl_leaves_neutrals_alone(grey_card):
    s = EditState()
    s.hsl_hue = [100.0] * 8
    s.hsl_sat = [100.0] * 8
    assert np.allclose(P.render(grey_card, s), P.render(grey_card, EditState()), atol=1e-3)


def test_wheels():
    mid = np.full((2, 2, 3), 0.18, np.float32)
    base = P.render(mid, EditState())
    assert np.allclose(P.render(mid, EditState(lift=[0, 0, 0])), base)  # neutral wheel: no change
    s = EditState(gain=[1.0, 0.0, 0.0])  # towards red-ish end of the disc (hue 0 = red)
    out = P.render(mid, s)[0, 0]
    assert out[0] > base[0, 0, 0] and out[1] < base[0, 0, 1]
    # lift raises blacks, gain barely touches them
    black = np.zeros((2, 2, 3), np.float32)
    assert P.render(black, EditState(lift=[0, 0, 60]))[0, 0, 0] > 0.04
    assert P.render(black, EditState(gain=[0, 0, 60]))[0, 0, 0] == 0.0
    # gamma brightens mids, leaves the ends
    assert P.render(mid, EditState(gamma=[0, 0, 60]))[0, 0, 0] > base[0, 0, 0]
    white = np.ones((2, 2, 3), np.float32)
    assert abs(P.render(white, EditState(gamma=[0, 0, 60]))[0, 0, 0] - 1.0) < 1e-4


def test_tone_curve_applies():
    s = EditState(curve=[[0, 0], [0.5, 0.25], [1, 1]])
    mid = np.full((2, 2, 3), P.srgb_decode(np.float32(0.5)), np.float32)
    assert abs(P.render(mid, s)[0, 0, 0] - 0.25) < 0.01


def test_lut_strength(tmp_path, gradient):
    lut = L.identity_lut(9)
    lut.table = 1.0 - lut.table  # invert
    L.write_cube(lut, tmp_path / "inv.cube")
    name = L.import_lut(tmp_path / "inv.cube")
    base = P.render(gradient, EditState())
    full = P.render(gradient, EditState(lut=name, lut_strength=100))
    half = P.render(gradient, EditState(lut=name, lut_strength=50))
    off = P.render(gradient, EditState(lut=name, lut_strength=0))
    assert np.allclose(full, 1 - base, atol=2e-3)
    assert np.allclose(half, 0.5 * (base + full), atol=2e-3)
    assert np.allclose(off, base, atol=1e-6)
    assert np.allclose(P.render(gradient, EditState(lut="gone.cube")), base)  # missing LUT: ignored


def test_rotate_is_clockwise_and_flips():
    img = np.zeros((2, 3, 3), np.float32)
    img[0, 0] = 1.0  # top-left marker
    cw = P.render(img, EditState(rotate=1))
    assert cw.shape[:2] == (3, 2)
    assert cw[0, 1, 0] > 0.9  # top-left goes to top-right when turned clockwise
    assert P.render(img, EditState(rotate=2)).shape[:2] == (2, 3)
    assert P.render(img, EditState(flip_h=True))[0, 2, 0] > 0.9
    assert P.render(img, EditState(flip_v=True))[1, 0, 0] > 0.9


def test_vignette_darkens_edges_not_centre():
    flat = np.full((101, 101, 3), 0.3, np.float32)
    base = P.render(flat, EditState())
    out = P.render(flat, EditState(vignette=-80))
    assert abs(out[50, 50, 0] - base[50, 50, 0]) < 1e-3
    assert out[0, 0, 0] < base[0, 0, 0] - 0.1
    assert P.render(flat, EditState(vignette=80))[0, 0, 0] > base[0, 0, 0] + 0.05


def test_sharpen_boosts_edges_and_clarity_adds_local_contrast():
    edge = np.zeros((64, 64, 3), np.float32)
    edge[:, 32:] = 0.5
    base = P.render(edge, EditState())
    sharp = P.render(edge, EditState(sharpen_amount=100, sharpen_radius=1.5))
    assert sharp[:, 33].max() > base[:, 33].max() + 0.01  # overshoot at the edge
    assert np.allclose(sharp[:, 5], base[:, 5], atol=1e-4)  # flat areas untouched
    assert P.render(edge, EditState(clarity=100)).std() != base.std()


def test_noise_reduction_reduces_noise():
    rng = np.random.default_rng(1)
    noisy = np.clip(0.2 + rng.normal(0, 0.03, (96, 96, 3)), 0, 1).astype(np.float32)
    base = P.render(noisy, EditState())
    assert lum(P.render(noisy, EditState(nr_luma=80))).std() < lum(base).std() * 0.6
    chroma = lambda a: (a - lum(a)[..., None]).std()
    assert chroma(P.render(noisy, EditState(nr_chroma=80))) < chroma(base) * 0.7


def test_output_always_in_range_and_finite(gradient):
    wild = EditState(exposure=4, contrast=100, highlights=100, shadows=100, whites=100, blacks=-100, saturation=100)
    wild.lift, wild.gain, wild.gamma = [1, 0, 100], [-1, 0, 100], [0, 1, -100]
    wild.hsl_sat = [100.0] * 8
    wild.vignette, wild.clarity, wild.sharpen_amount = -100, 100, 150
    out = P.render(gradient * 3, wild)
    assert np.isfinite(out).all() and out.min() >= 0 and out.max() <= 1


def test_scale_changes_pixel_radius_tools():
    edge = np.zeros((64, 64, 3), np.float32)
    edge[:, 32:] = 0.5
    s = EditState(sharpen_amount=100, sharpen_radius=3.0)
    a, b = P.render(edge, s, scale=1.0), P.render(edge, s, scale=0.25)
    assert not np.allclose(a, b)


def test_histogram_and_clipping(gradient):
    d = P.render(gradient, EditState())
    h = P.histogram(d)
    assert h.shape == (4, 256) and h[3].sum() > 0
    hi, lo = P.clipping_masks(np.array([[[1, 1, 1], [0, 0, 0], [0.5, 0.5, 0.5]]], np.float32))
    assert hi.tolist() == [[True, False, False]] and lo.tolist() == [[False, True, False]]


def test_timings_are_reported(gradient):
    t = {}
    P.render(gradient, EditState(exposure=1), timings=t)
    assert "geometry" in t and "lut" in t
