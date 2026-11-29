#!/usr/bin/env python3
"""
Generatore dell'overlay HUD traslucido per il progetto Blender 'video.blend'
(Prototipo Cestino Intelligente).

Genera:
  - overlay_frames/frame_0001.png .. frame_0436.png (1440x1080 RGBA straight alpha)
  - overlay_frames/hud_blur_mask.png (maschera per l'effetto vetro smerigliato in Blender VSE)
"""

from __future__ import annotations

import argparse
import math
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Dict, Tuple

import cairo
import cv2
import numpy as np
from PIL import Image

WIDTH = 1440
HEIGHT = 1080
TOTAL_FRAMES = 436
FPS = 30.0

# Geometria pannelli sul lato sinistro della mediana (x < 720)
PANEL_X = 62
PANEL_W = 592  # x_right = 654 (ben a sinistra della mediana x=720 e del cestino x=816)
CARD_RADIUS = 26

CARD1_Y = 146
CARD1_H = 544

CARD2_Y = 710
CARD2_H = 224


def logistic(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def build_periodic_perturbation(num_frames: int, seed: int) -> np.ndarray:
    """
    Costruisce una perturbazione stocastica morbida e periodica su [1..num_frames],
    combinando armoniche a bassa/media frequenza (respiro naturale delle feature CNN)
    e micro-fluttuazioni filtrate (rumore sensore camera a 30fps), così che anche in loop
    il passaggio 436 -> 1 sia continuo.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(num_frames, dtype=np.float64) / float(num_frames)
    signal = np.zeros(num_frames, dtype=np.float64)

    # Armoniche lente e medie (da ~0.2 Hz a ~3.5 Hz su 14.5s)
    harmonics = [2, 3, 5, 7, 11, 16, 23, 31, 43]
    amps = [0.30, 0.26, 0.22, 0.18, 0.15, 0.12, 0.09, 0.07, 0.05]
    for k, a in zip(harmonics, amps):
        phase = rng.uniform(0.0, 2.0 * math.pi)
        amp_jit = a * rng.uniform(0.8, 1.2)
        signal += amp_jit * np.sin(2.0 * math.pi * k * t + phase)

    # Micro-jitter filtrato circolare (effetto frame-by-frame rete neurale reale)
    raw_micro = rng.normal(0.0, 0.14, size=num_frames)
    kernel = np.array([0.15, 0.25, 0.35, 0.25], dtype=np.float64)
    kernel /= kernel.sum()
    pad = len(kernel)
    padded = np.concatenate([raw_micro[-pad:], raw_micro, raw_micro[:pad]])
    micro = np.convolve(padded, kernel, mode="same")[pad : pad + num_frames]

    combined = signal + micro
    combined -= np.mean(combined)
    std = np.std(combined)
    if std > 1e-8:
        combined /= std
    return combined


def simulate_timeline(
    num_frames: int = TOTAL_FRAMES,
    paper_arr: int = 72,
    paper_drop: int = 102,
    plastic_arr: int = 243,
    plastic_drop: int = 275,
    paper_servo_end: int = 190,
    plastic_servo_end: int = 370,
) -> Dict[str, np.ndarray]:
    """
    Simula le probabilità softmax (vuoto, carta, plastica) e i segnali di rilascio.
    Vincoli garantiti:
      - Somma delle 3 confidenze = 1.0 in ogni frame (softmax autentica).
      - Argmax = 'carta' esclusivamente in [paper_arr, paper_drop].
      - Argmax = 'plastica' esclusivamente in [plastic_arr, plastic_drop].
      - Argmax = 'vuoto' in tutti gli altri frame.
      - Confidenza mai 100% (max ~96.2% su vuoto, ~94.2% su carta, ~93.5% su plastica)
        e mai 0% (min ~1.6%), con sottile perturbazione organica continua.
    """
    n_empty = build_periodic_perturbation(num_frames, seed=101)
    n_paper = build_periodic_perturbation(num_frames, seed=202)
    n_plastic = build_periodic_perturbation(num_frames, seed=303)

    p_empty = np.zeros(num_frames, dtype=np.float64)
    p_paper = np.zeros(num_frames, dtype=np.float64)
    p_plastic = np.zeros(num_frames, dtype=np.float64)
    rel_paper = np.zeros(num_frames, dtype=np.float64)
    rel_plastic = np.zeros(num_frames, dtype=np.float64)
    rel_paper_prog = np.zeros(num_frames, dtype=np.float64)
    rel_plastic_prog = np.zeros(num_frames, dtype=np.float64)

    for idx in range(num_frames):
        f = idx + 1  # Blender frame 1..436

        # Attivazione intervallo CARTA [paper_arr .. paper_drop]
        # Calibrata al singolo frame: f=paper_arr-1 ancora Vuoto, f=paper_arr già Carta;
        # f=paper_drop ancora Carta alta (~90%, sopra soglia 80%), f=paper_drop+1 rientra Vuoto.
        w_paper_up = logistic((f - (paper_arr - 0.85)) / 0.72)
        w_paper_down = 1.0 - logistic((f - (paper_drop + 0.58)) / 0.24)
        w_paper = w_paper_up * w_paper_down
        # Stabilizzazione progressiva nei primi ~5 frame dopo l'arrivo
        paper_settle = smoothstep(paper_arr - 1, paper_arr + 5, f)

        # Lieve pre-perturbazione quando la mano entra nell'inquadratura (f ~ 64..70)
        hand_paper = 0.35 * math.exp(-0.5 * ((f - (paper_arr - 3.5)) / 2.4) ** 2) * (1.0 - w_paper_up)

        # Attivazione intervallo PLASTICA [plastic_arr .. plastic_drop]
        w_plastic_up = logistic((f - (plastic_arr - 0.85)) / 0.72)
        w_plastic_down = 1.0 - logistic((f - (plastic_drop + 0.58)) / 0.24)
        w_plastic = w_plastic_up * w_plastic_down
        plastic_settle = smoothstep(plastic_arr - 1, plastic_arr + 5, f)

        # Lieve pre-perturbazione ingresso mano plastica (f ~ 235..241)
        hand_plastic = 0.35 * math.exp(-0.5 * ((f - (plastic_arr - 3.5)) / 2.4) ** 2) * (1.0 - w_plastic_up)

        # Lieve disturbo ottico mentre il piatto oscilla e rientra dopo il drop
        tilt_paper_stir = 0.25 * smoothstep(paper_drop + 2, paper_drop + 8, f) * (1.0 - smoothstep(paper_servo_end - 18, paper_servo_end, f)) * (1.0 - w_paper)
        tilt_plastic_stir = 0.25 * smoothstep(plastic_drop + 2, plastic_drop + 8, f) * (1.0 - smoothstep(plastic_servo_end - 18, plastic_servo_end, f)) * (1.0 - w_plastic)

        w_empty = max(0.0, 1.0 - w_paper - w_plastic)

        # Logits di base per le 3 classi
        # Stato vuoto: empty ~93.5%, paper ~3.3%, plastic ~3.2%
        z_e_base = 3.32 - 0.45 * (hand_paper + hand_plastic) - 0.28 * (tilt_paper_stir + tilt_plastic_stir)
        z_pa_base = -0.02 + 0.55 * hand_paper + 0.20 * hand_plastic + 0.30 * tilt_paper_stir
        z_pl_base = -0.04 + 0.55 * hand_plastic + 0.20 * hand_paper + 0.30 * tilt_plastic_stir

        # Stato carta: paper sale da ~68% (f=72) a ~91.2% +/- 2.2% (mai 100%)
        z_e_pap = 0.10 - 0.20 * paper_settle
        z_pa_pap = 2.45 + 0.70 * paper_settle  # ~3.15 a regime -> ~91%
        z_pl_pap = 0.32 + 0.12 * paper_settle  # riflessi carta -> ~5% plastica

        # Stato plastica: plastic sale da ~67% (f=243) a ~90.6% +/- 2.3% (mai 100%)
        z_e_pla = 0.12 - 0.20 * plastic_settle
        z_pa_pla = 0.36 + 0.14 * plastic_settle  # riflessi bottiglia -> ~5.5% carta
        z_pl_pla = 2.42 + 0.68 * plastic_settle  # ~3.10 a regime -> ~90.5%

        z_e = w_empty * z_e_base + w_paper * z_e_pap + w_plastic * z_e_pla
        z_pa = w_empty * z_pa_base + w_paper * z_pa_pap + w_plastic * z_pa_pla
        z_pl = w_empty * z_pl_base + w_paper * z_pl_pap + w_plastic * z_pl_pla

        # Perturbazione continua (ampiezza ridotta vicino alle soglie di transizione per precisione al frame)
        trans_guard = 1.0 - 0.65 * (
            math.exp(-0.5 * ((f - paper_arr) / 1.8) ** 2)
            + math.exp(-0.5 * ((f - paper_drop) / 1.8) ** 2)
            + math.exp(-0.5 * ((f - plastic_arr) / 1.8) ** 2)
            + math.exp(-0.5 * ((f - plastic_drop) / 1.8) ** 2)
        )
        amp = 0.18 * max(0.25, trans_guard)
        z_e += amp * n_empty[idx]
        z_pa += amp * n_paper[idx]
        z_pl += amp * n_plastic[idx]

        # Softmax
        m = max(z_e, z_pa, z_pl)
        ee = math.exp(z_e - m)
        epa = math.exp(z_pa - m)
        epl = math.exp(z_pl - m)
        s = ee + epa + epl

        pe, ppa, ppl = ee / s, epa / s, epl / s

        # Clamp di sicurezza anti-100% e anti-0% mantenendo somma = 1.0
        pe = min(0.964, max(0.016, pe))
        ppa = min(0.946, max(0.016, ppa))
        ppl = min(0.942, max(0.016, ppl))
        tot = pe + ppa + ppl
        p_empty[idx] = pe / tot
        p_paper[idx] = ppa / tot
        p_plastic[idx] = ppl / tot

        # Segnali attuatore: scatto netto al frame di drop, attivo durante lo scarico/inclinazione,
        # spegnimento morbido al rientro in posizione orizzontale
        if f >= paper_drop and f <= paper_servo_end:
            on_ramp = smoothstep(paper_drop - 1, paper_drop + 1, f)
            off_ramp = 1.0 - smoothstep(paper_servo_end - 8, paper_servo_end, f)
            rel_paper[idx] = on_ramp * off_ramp
            rel_paper_prog[idx] = max(0.0, min(1.0, (f - paper_drop) / float(paper_servo_end - paper_drop)))

        if f >= plastic_drop and f <= plastic_servo_end:
            on_ramp = smoothstep(plastic_drop - 1, plastic_drop + 1, f)
            off_ramp = 1.0 - smoothstep(plastic_servo_end - 8, plastic_servo_end, f)
            rel_plastic[idx] = on_ramp * off_ramp
            rel_plastic_prog[idx] = max(0.0, min(1.0, (f - plastic_drop) / float(plastic_servo_end - plastic_drop)))

    # Verifica rigorosa dei vincoli richiesti dall'utente
    for idx in range(num_frames):
        f = idx + 1
        vals = [p_empty[idx], p_paper[idx], p_plastic[idx]]
        winner = int(np.argmax(vals))  # 0=vuoto, 1=carta, 2=plastica
        if paper_arr <= f <= paper_drop:
            assert winner == 1, f"Frame {f}: atteso CARTA dominante, trovato {winner} ({vals})"
        elif plastic_arr <= f <= plastic_drop:
            assert winner == 2, f"Frame {f}: atteso PLASTICA dominante, trovato {winner} ({vals})"
        else:
            assert winner == 0, f"Frame {f}: atteso VUOTO dominante, trovato {winner} ({vals})"
        assert max(vals) < 0.975, f"Frame {f}: confidenza troppo vicina al 100%: {max(vals)}"
        assert min(vals) > 0.010, f"Frame {f}: confidenza troppo vicina a 0%: {min(vals)}"

    return {
        "empty": p_empty,
        "paper": p_paper,
        "plastic": p_plastic,
        "rel_paper": rel_paper,
        "rel_plastic": rel_plastic,
        "rel_paper_prog": rel_paper_prog,
        "rel_plastic_prog": rel_plastic_prog,
    }


def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w * 0.5, h * 0.5)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    ctx.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3.0 * math.pi / 2.0)
    ctx.close_path()


def cairo_surface_to_straight_rgba(surface: cairo.ImageSurface) -> np.ndarray:
    """Converte una ImageSurface ARGB32 (BGRA premoltiplicata su little-endian) in RGBA straight uint8."""
    buf = np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((surface.get_height(), surface.get_width(), 4))
    bgra = buf.copy()
    alpha = bgra[:, :, 3:4].astype(np.float32)
    rgba = np.zeros_like(bgra)
    nonzero = alpha > 0
    # Un-premultiply con clamp sicuro [0, 255]
    safe_alpha = np.where(nonzero, alpha, 1.0)
    b = np.clip(bgra[:, :, 0:1].astype(np.float32) * 255.0 / safe_alpha, 0.0, 255.0)
    g = np.clip(bgra[:, :, 1:2].astype(np.float32) * 255.0 / safe_alpha, 0.0, 255.0)
    r = np.clip(bgra[:, :, 2:3].astype(np.float32) * 255.0 / safe_alpha, 0.0, 255.0)
    rgba[:, :, 0:1] = np.where(nonzero, np.rint(r), 0).astype(np.uint8)
    rgba[:, :, 1:2] = np.where(nonzero, np.rint(g), 0).astype(np.uint8)
    rgba[:, :, 2:3] = np.where(nonzero, np.rint(b), 0).astype(np.uint8)
    rgba[:, :, 3:4] = bgra[:, :, 3:4]
    return rgba


def build_base_shadow_layer() -> np.ndarray:
    """Pre-calcola l'ombra morbida esterna dei due pannelli traslucidi (premoltiplicata BGRA)."""
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    surf = cairo.ImageSurface(cairo.FORMAT_A8, WIDTH, HEIGHT)
    ctx = cairo.Context(surf)
    ctx.set_source_rgba(1, 1, 1, 1)
    rounded_rect(ctx, PANEL_X, CARD1_Y + 12, PANEL_W, CARD1_H, CARD_RADIUS)
    ctx.fill()
    rounded_rect(ctx, PANEL_X, CARD2_Y + 12, PANEL_W, CARD2_H, CARD_RADIUS)
    ctx.fill()

    stride = surf.get_stride()
    raw = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((HEIGHT, stride))[:, :WIDTH]
    mask = raw.astype(np.float32) / 255.0

    blurred = cv2.GaussianBlur(mask, (0, 0), sigmaX=20.0, sigmaY=20.0)

    # Rimuovi l'ombra dall'interno dei pannelli stessi così il vetro resta limpido e traslucido!
    surf_in = cairo.ImageSurface(cairo.FORMAT_A8, WIDTH, HEIGHT)
    ctx_in = cairo.Context(surf_in)
    ctx_in.set_source_rgba(1, 1, 1, 1)
    rounded_rect(ctx_in, PANEL_X, CARD1_Y, PANEL_W, CARD1_H, CARD_RADIUS)
    ctx_in.fill()
    rounded_rect(ctx_in, PANEL_X, CARD2_Y, PANEL_W, CARD2_H, CARD_RADIUS)
    ctx_in.fill()
    inside = (
        np.frombuffer(surf_in.get_data(), dtype=np.uint8)
        .reshape((HEIGHT, surf_in.get_stride()))[:, :WIDTH]
        .astype(np.float32)
        / 255.0
    )

    outer_shadow = blurred * (1.0 - inside) * 0.30
    bgra = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    # Colore ombra blu-notte profondo (premoltiplicato)
    a_u8 = np.clip(np.rint(outer_shadow * 255.0), 0, 255).astype(np.uint8)
    bgra[:, :, 0] = (outer_shadow * 28.0).astype(np.uint8)  # B
    bgra[:, :, 1] = (outer_shadow * 16.0).astype(np.uint8)  # G
    bgra[:, :, 2] = (outer_shadow * 10.0).astype(np.uint8)  # R
    bgra[:, :, 3] = a_u8
    return bgra


def save_blur_mask(out_path: Path) -> None:
    """Salva la maschera statica bianca sui due pannelli arrotondati per il Gaussian Blur in Blender VSE."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, WIDTH, HEIGHT)
    ctx = cairo.Context(surf)
    ctx.set_source_rgba(0, 0, 0, 1)
    ctx.paint()
    ctx.set_source_rgba(1, 1, 1, 1)
    rounded_rect(ctx, PANEL_X, CARD1_Y, PANEL_W, CARD1_H, CARD_RADIUS)
    ctx.fill()
    rounded_rect(ctx, PANEL_X, CARD2_Y, PANEL_W, CARD2_H, CARD_RADIUS)
    ctx.fill()
    rgba = cairo_surface_to_straight_rgba(surf)
    Image.fromarray(rgba, mode="RGBA").save(out_path)


def draw_glass_card(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    r: float,
    accent_rgb: Tuple[float, float, float],
    accent_strength: float = 0.0,
) -> None:
    """Disegna un pannello traslucido 'smoked frosted glass' con riflesso speculare e bordo luminoso."""
    # 1. Riempimento traslucido base (lascia trasparire ~38% dello sfondo sfocato)
    grad = cairo.LinearGradient(x, y, x, y + h)
    grad.add_color_stop_rgba(0.0, 0.065, 0.100, 0.175, 0.58)
    grad.add_color_stop_rgba(1.0, 0.048, 0.075, 0.138, 0.66)
    rounded_rect(ctx, x, y, w, h, r)
    ctx.set_source(grad)
    ctx.fill_preserve()

    # 2. Bagliore radiale d'accento morbido nell'angolo alto-destro
    if accent_strength > 0.01:
        ar, ag, ab = accent_rgb
        rad = cairo.RadialGradient(x + w * 0.82, y + 48, 12, x + w * 0.82, y + 48, w * 0.72)
        rad.add_color_stop_rgba(0.0, ar, ag, ab, 0.16 * accent_strength)
        rad.add_color_stop_rgba(1.0, ar, ag, ab, 0.0)
        ctx.set_source(rad)
        ctx.fill_preserve()

    # 3. Riflesso diagonale superiore tipo vetro (sheen)
    sheen = cairo.LinearGradient(x, y, x + w * 0.45, y + h * 0.55)
    sheen.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.085)
    sheen.add_color_stop_rgba(0.55, 1.0, 1.0, 1.0, 0.018)
    sheen.add_color_stop_rgba(1.0, 1.0, 1.0, 0.0, 0.0)
    ctx.set_source(sheen)
    ctx.fill()

    # 4. Bordo speculare in vetro (più luminoso in alto a sinistra)
    border = cairo.LinearGradient(x, y, x + w, y + h)
    ar, ag, ab = accent_rgb
    top_r = (1.0 - 0.35 * accent_strength) + 0.35 * accent_strength * ar
    top_g = (1.0 - 0.35 * accent_strength) + 0.35 * accent_strength * ag
    top_b = (1.0 - 0.35 * accent_strength) + 0.35 * accent_strength * ab
    border.add_color_stop_rgba(0.0, top_r, top_g, top_b, 0.48)
    border.add_color_stop_rgba(0.5, 1.0, 1.0, 1.0, 0.18)
    border.add_color_stop_rgba(1.0, ar, ag, ab, 0.14 + 0.18 * accent_strength)
    rounded_rect(ctx, x + 0.75, y + 0.75, w - 1.5, h - 1.5, r - 0.75)
    ctx.set_line_width(1.5)
    ctx.set_source(border)
    ctx.stroke()


def draw_icon_plate(ctx: cairo.Context, cx: float, cy: float, color: Tuple[float, float, float], alpha: float) -> None:
    """Icona minimale del piatto basculante orizzontale (Vuoto)."""
    r, g, b = color
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(r, g, b, alpha)
    ctx.set_line_width(2.2)
    # Piatto orizzontale con bordi rialzati morbidi
    ctx.move_to(cx - 10, cy - 1)
    ctx.line_to(cx - 8, cy + 3)
    ctx.line_to(cx + 8, cy + 3)
    ctx.line_to(cx + 10, cy - 1)
    ctx.stroke()
    # Perno centrale sotto il piatto
    ctx.arc(cx, cy + 6.5, 2.0, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def draw_icon_paper(ctx: cairo.Context, cx: float, cy: float, color: Tuple[float, float, float], alpha: float) -> None:
    """Icona foglio di carta con angolo piegato."""
    r, g, b = color
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(r, g, b, alpha)
    ctx.set_line_width(2.0)
    w, h = 14.0, 18.0
    x0, y0 = cx - w / 2, cy - h / 2
    fold = 5.0
    ctx.move_to(x0, y0)
    ctx.line_to(x0 + w - fold, y0)
    ctx.line_to(x0 + w, y0 + fold)
    ctx.line_to(x0 + w, y0 + h)
    ctx.line_to(x0, y0 + h)
    ctx.close_path()
    ctx.stroke()
    # Angolo piegato
    ctx.move_to(x0 + w - fold, y0)
    ctx.line_to(x0 + w - fold, y0 + fold)
    ctx.line_to(x0 + w, y0 + fold)
    ctx.stroke()
    # Linee testo interne
    ctx.set_line_width(1.6)
    ctx.move_to(x0 + 3.5, y0 + 9.5)
    ctx.line_to(x0 + w - 3.5, y0 + 9.5)
    ctx.move_to(x0 + 3.5, y0 + 13.5)
    ctx.line_to(x0 + w - 5.5, y0 + 13.5)
    ctx.stroke()
    ctx.restore()


def draw_icon_plastic(ctx: cairo.Context, cx: float, cy: float, color: Tuple[float, float, float], alpha: float) -> None:
    """Icona bottiglietta in plastica."""
    r, g, b = color
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(r, g, b, alpha)
    ctx.set_line_width(2.0)
    # Tappo + collo + spalla + corpo bottiglia
    ctx.move_to(cx - 2.6, cy - 9.5)
    ctx.line_to(cx + 2.6, cy - 9.5)
    ctx.line_to(cx + 2.6, cy - 6.5)
    ctx.line_to(cx + 6.2, cy - 2.5)
    ctx.line_to(cx + 6.2, cy + 8.5)
    ctx.line_to(cx - 6.2, cy + 8.5)
    ctx.line_to(cx - 6.2, cy - 2.5)
    ctx.line_to(cx - 2.6, cy - 6.5)
    ctx.close_path()
    ctx.stroke()
    # Nervatura centrale bottiglia
    ctx.set_line_width(1.5)
    ctx.move_to(cx - 4.0, cy + 2.2)
    ctx.line_to(cx + 4.0, cy + 2.2)
    ctx.stroke()
    ctx.restore()


def draw_icon_drop_signal(
    ctx: cairo.Context, cx: float, cy: float, color: Tuple[float, float, float], alpha: float, tilt_dir: int
) -> None:
    """Icona di scarico / rilascio del piatto inclinato con freccia verso il basso."""
    r, g, b = color
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_source_rgba(r, g, b, alpha)
    ctx.set_line_width(2.2)
    # Piatto inclinato
    dy = 4.2 * tilt_dir
    ctx.move_to(cx - 9.5, cy - 4.0 - dy)
    ctx.line_to(cx + 9.5, cy - 4.0 + dy)
    ctx.stroke()
    # Freccia di caduta / rilascio verso il basso
    ctx.move_to(cx, cy + 0.5)
    ctx.line_to(cx, cy + 9.5)
    ctx.move_to(cx - 4.0, cy + 5.8)
    ctx.line_to(cx, cy + 9.8)
    ctx.line_to(cx + 4.0, cy + 5.8)
    ctx.stroke()
    ctx.restore()


def draw_text_right(ctx: cairo.Context, x_right: float, y_baseline: float, text: str) -> None:
    ext = ctx.text_extents(text)
    ctx.move_to(x_right - (ext.width + ext.x_bearing), y_baseline)
    ctx.show_text(text)


def render_frame(
    frame_idx: int,
    timeline: Dict[str, np.ndarray],
    base_shadow_bgra: np.ndarray,
) -> np.ndarray:
    """Renderizza un singolo frame 1440x1080 RGBA straight."""
    f = frame_idx + 1
    p_e = float(timeline["empty"][frame_idx])
    p_pa = float(timeline["paper"][frame_idx])
    p_pl = float(timeline["plastic"][frame_idx])
    rel_pa = float(timeline["rel_paper"][frame_idx])
    rel_pl = float(timeline["rel_plastic"][frame_idx])
    prog_pa = float(timeline["rel_paper_prog"][frame_idx])
    prog_pl = float(timeline["rel_plastic_prog"][frame_idx])

    # Classe dominante
    scores = [p_e, p_pa, p_pl]
    winner = int(np.argmax(scores))  # 0=Vuoto, 1=Carta, 2=Plastica

    # Palette armonizzata con web/src/style.css e pitch/slides.md
    col_empty = (0.64, 0.89, 0.78)     # Verde-acqua / ardesia luminosa (#a3e3c7)
    col_paper = (0.22, 0.74, 0.97)     # Azzurro cielo brillante (#38bdf8)
    col_plastic = (0.98, 0.75, 0.14)   # Ambra dorata brillante (#fbbf24)

    if winner == 1:
        active_label = "CARTA"
        active_col = col_paper
        accent_strength = 0.90
    elif winner == 2:
        active_label = "PLASTICA"
        active_col = col_plastic
        accent_strength = 0.90
    else:
        active_label = "VUOTO"
        active_col = col_empty
        accent_strength = 0.45

    # Inizializza surface Cairo con l'ombra esterna pre-calcolata
    buf = base_shadow_bgra.copy()
    surface = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, WIDTH, HEIGHT, WIDTH * 4)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    # =========================================================================
    # CARD 1: CLASSIFICAZIONE RETE NEURALE E BARRE DI CONFIDENZA
    # =========================================================================
    draw_glass_card(ctx, PANEL_X, CARD1_Y, PANEL_W, CARD1_H, CARD_RADIUS, active_col, accent_strength)

    pad_x = 32.0
    inner_x = PANEL_X + pad_x
    inner_w = PANEL_W - 2.0 * pad_x

    # --- Header Card 1 ---
    pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * (f / 45.0))
    dot_x = inner_x + 6.0
    dot_y = CARD1_Y + 35.0
    # Alone pulsante verde smeraldo (rete attiva)
    ctx.arc(dot_x, dot_y, 7.5, 0, 2 * math.pi)
    ctx.set_source_rgba(0.20, 0.83, 0.60, 0.18 + 0.18 * pulse)
    ctx.fill()
    ctx.arc(dot_x, dot_y, 4.0, 0, 2 * math.pi)
    ctx.set_source_rgba(0.25, 0.92, 0.66, 0.95)
    ctx.fill()

    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(12.5)
    ctx.set_source_rgba(0.68, 0.76, 0.86, 0.90)
    ctx.move_to(dot_x + 13.0, dot_y + 4.5)
    ctx.show_text("RETE NEURALE  ·  CONFIDENZA CLASSI")

    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(28.0)
    ctx.set_source_rgba(0.98, 0.99, 1.0, 0.98)
    ctx.move_to(inner_x, CARD1_Y + 76.0)
    ctx.show_text("Stato del Piatto")

    # Badge stato piatto (a destra nell'header, centrato simmetricamente)
    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(16.5)
    b_ext = ctx.text_extents(active_label)
    dot_r = 4.8
    dot_gap = 10.0
    content_w = (dot_r * 2.0) + dot_gap + b_ext.width
    badge_w = max(128.0, content_w + 38.0)
    badge_h = 42.0
    badge_x = PANEL_X + PANEL_W - pad_x - badge_w
    badge_y = CARD1_Y + 38.0

    ar, ag, ab = active_col
    rounded_rect(ctx, badge_x, badge_y, badge_w, badge_h, badge_h * 0.5)
    ctx.set_source_rgba(ar, ag, ab, 0.20)
    ctx.fill_preserve()
    ctx.set_line_width(1.5)
    ctx.set_source_rgba(ar, ag, ab, 0.78)
    ctx.stroke()

    # Gruppo centrato (pallino + etichetta) dentro il badge
    group_x = badge_x + (badge_w - content_w) * 0.5
    b_dot_x = group_x + dot_r
    b_dot_y = badge_y + badge_h * 0.5
    ctx.arc(b_dot_x, b_dot_y, dot_r, 0, 2 * math.pi)
    ctx.set_source_rgba(ar, ag, ab, 0.98)
    ctx.fill()

    ctx.set_source_rgba(0.98, 0.99, 1.0, 0.98)
    ctx.move_to(group_x + dot_r * 2.0 + dot_gap - b_ext.x_bearing, badge_y + 26.8)
    ctx.show_text(active_label)

    # Divisore sottile sotto l'header
    div_y = CARD1_Y + 102.0
    ctx.move_to(inner_x, div_y)
    ctx.line_to(inner_x + inner_w, div_y)
    ctx.set_line_width(1.0)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.11)
    ctx.stroke()

    # --- Tre righe barre di confidenza: Vuoto, Carta, Plastica ---
    rows = [
        {
            "name": "Vuoto",
            "val": p_e,
            "is_dom": winner == 0,
            "c_start": (0.28, 0.55, 0.52),
            "c_end": (0.62, 0.91, 0.80),
            "c_glow": col_empty,
            "icon": draw_icon_plate,
        },
        {
            "name": "Carta",
            "val": p_pa,
            "is_dom": winner == 1,
            "c_start": (0.01, 0.52, 0.78),
            "c_end": (0.32, 0.82, 0.99),
            "c_glow": col_paper,
            "icon": draw_icon_paper,
        },
        {
            "name": "Plastica",
            "val": p_pl,
            "is_dom": winner == 2,
            "c_start": (0.85, 0.46, 0.04),
            "c_end": (1.00, 0.80, 0.20),
            "c_glow": col_plastic,
            "icon": draw_icon_plastic,
        },
    ]

    row_start_y = CARD1_Y + 128.0
    row_step_y = 122.0
    bar_h = 22.0
    thresh_x = inner_x + 0.80 * inner_w

    for i, row in enumerate(rows):
        ry = row_start_y + i * row_step_y
        val = row["val"]
        is_dom = row["is_dom"]
        gr, gg, gb = row["c_glow"]

        # Icon badge traslucida (36x36)
        ib_size = 36.0
        ib_x = inner_x
        ib_y = ry
        rounded_rect(ctx, ib_x, ib_y, ib_size, ib_size, 10.0)
        if is_dom:
            ctx.set_source_rgba(gr, gg, gb, 0.22)
            ctx.fill_preserve()
            ctx.set_line_width(1.2)
            ctx.set_source_rgba(gr, gg, gb, 0.65)
            ctx.stroke()
        else:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.06)
            ctx.fill_preserve()
            ctx.set_line_width(1.0)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.14)
            ctx.stroke()

        row["icon"](ctx, ib_x + ib_size * 0.5, ib_y + ib_size * 0.5, (gr, gg, gb), 0.98 if is_dom else 0.75)

        # Etichetta classe
        ctx.select_font_face(
            "Fira Sans",
            cairo.FONT_SLANT_NORMAL,
            cairo.FONT_WEIGHT_BOLD if is_dom else cairo.FONT_WEIGHT_NORMAL,
        )
        ctx.set_font_size(22.0)
        if is_dom:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.99)
        else:
            ctx.set_source_rgba(0.84, 0.89, 0.95, 0.82)
        ctx.move_to(ib_x + ib_size + 14.0, ry + 25.5)
        ctx.show_text(row["name"])

        # Percentuale tabulare (Fira Code per cifre a larghezza fissa senza tremolio orizzontale)
        pct_str = f"{val * 100.0:4.1f}%"
        ctx.select_font_face("Fira Code", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(22.0)
        if is_dom:
            ctx.set_source_rgba(gr * 0.35 + 0.65, gg * 0.35 + 0.65, gb * 0.35 + 0.65, 0.99)
        else:
            ctx.set_source_rgba(0.75, 0.82, 0.90, 0.78)
        draw_text_right(ctx, inner_x + inner_w, ry + 25.5, pct_str)

        # Traccia barra di confidenza
        bar_y = ry + 48.0
        rounded_rect(ctx, inner_x, bar_y, inner_w, bar_h, bar_h * 0.5)
        ctx.set_source_rgba(0.02, 0.04, 0.09, 0.42)
        ctx.fill_preserve()
        ctx.set_line_width(1.0)
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.11)
        ctx.stroke()

        # Riempimento barra di confidenza (proporzionale anche alle piccole fluttuazioni ~2-6%)
        fill_w = max(7.0, inner_w * val)

        # Alone luminoso esterno quando la barra è alta
        if val > 0.35:
            glow_strength = smoothstep(0.35, 0.85, val)
            rounded_rect(ctx, inner_x - 2.0, bar_y - 2.5, fill_w + 4.0, bar_h + 5.0, (bar_h + 5.0) * 0.5)
            ctx.set_source_rgba(gr, gg, gb, 0.24 * glow_strength)
            ctx.fill()

        ctx.save()
        rounded_rect(ctx, inner_x, bar_y, inner_w, bar_h, bar_h * 0.5)
        ctx.clip()

        sr, sg, sb = row["c_start"]
        er, eg, eb = row["c_end"]
        b_grad = cairo.LinearGradient(inner_x, bar_y, inner_x + fill_w, bar_y)
        b_grad.add_color_stop_rgba(0.0, sr, sg, sb, 0.92)
        b_grad.add_color_stop_rgba(0.78, er, eg, eb, 0.96)
        b_grad.add_color_stop_rgba(1.0, min(1.0, er + 0.18), min(1.0, eg + 0.18), min(1.0, eb + 0.18), 0.99)

        cap_r = min(bar_h * 0.5, fill_w * 0.48)
        rounded_rect(ctx, inner_x, bar_y, fill_w, bar_h, cap_r)
        ctx.set_source(b_grad)
        ctx.fill_preserve()

        # Riflesso lucido nella metà superiore della barra
        gloss = cairo.LinearGradient(inner_x, bar_y, inner_x, bar_y + bar_h * 0.55)
        gloss.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.32)
        gloss.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
        ctx.set_source(gloss)
        ctx.fill()
        ctx.restore()

        # Tacca soglia di sicurezza 80% sulle classi di scarico (Carta e Plastica)
        if i in (1, 2):
            ctx.save()
            ctx.move_to(thresh_x, bar_y - 3.0)
            ctx.line_to(thresh_x, bar_y + bar_h + 3.0)
            ctx.set_line_width(1.8)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.48)
            ctx.stroke()
            ctx.restore()

    # --- Footer Card 1: Legenda soglia 80% e natura softmax ---
    foot_y = CARD1_Y + CARD1_H - 24.0
    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(13.5)
    ctx.set_source_rgba(0.68, 0.76, 0.86, 0.84)
    ctx.move_to(inner_x, foot_y)
    ctx.show_text("Output continuo rete CNN (somma 100%)")

    # Etichetta con tacca vettoriale (senza dipendere da glifi Unicode speciali)
    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(13.0)
    lbl_thresh = "Soglia rilascio: 80%"
    t_ext = ctx.text_extents(lbl_thresh)
    tx_lbl = inner_x + inner_w - (t_ext.width + t_ext.x_bearing)
    ctx.set_source_rgba(0.86, 0.91, 0.97, 0.88)
    ctx.move_to(tx_lbl, foot_y)
    ctx.show_text(lbl_thresh)
    # Piccola tacca verticale disegnata in vettoriale a sinistra del testo
    tick_lx = tx_lbl - 10.0
    ctx.move_to(tick_lx, foot_y - 11.5)
    ctx.line_to(tick_lx, foot_y + 1.5)
    ctx.set_line_width(2.0)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.65)
    ctx.stroke()

    # =========================================================================
    # CARD 2: SEGNALI DI RILASCIO / ATTUAZIONE SERVO
    # =========================================================================
    servo_accent = col_paper if rel_pa >= rel_pl else col_plastic
    servo_strength = max(rel_pa, rel_pl)
    draw_glass_card(ctx, PANEL_X, CARD2_Y, PANEL_W, CARD2_H, CARD_RADIUS, servo_accent, servo_strength)

    # Header Card 2
    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(12.5)
    ctx.set_source_rgba(0.68, 0.76, 0.86, 0.90)
    ctx.move_to(inner_x, CARD2_Y + 36.0)
    ctx.show_text("SEGNALI ATTUATORE  ·  CONTROLLO RILASCIO")

    ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(13.0)
    if servo_strength > 0.05:
        st_txt = "SCARICO ATTIVO"
        sr_c, sg_c, sb_c = servo_accent
        ctx.set_source_rgba(sr_c, sg_c, sb_c, 0.98)
        st_ext = ctx.text_extents(st_txt)
        st_x = inner_x + inner_w - (st_ext.width + st_ext.x_bearing)
        ctx.move_to(st_x, CARD2_Y + 36.0)
        ctx.show_text(st_txt)
        ctx.new_sub_path()
        ctx.arc(st_x - 10.5, CARD2_Y + 31.5, 4.2, 0, 2 * math.pi)
        ctx.fill()
    else:
        st_txt = "IN ATTESA"
        ctx.set_source_rgba(0.66, 0.74, 0.84, 0.80)
        st_ext = ctx.text_extents(st_txt)
        st_x = inner_x + inner_w - (st_ext.width + st_ext.x_bearing)
        ctx.move_to(st_x, CARD2_Y + 36.0)
        ctx.show_text(st_txt)
        ctx.new_sub_path()
        ctx.arc(st_x - 10.5, CARD2_Y + 31.5, 3.8, 0, 2 * math.pi)
        ctx.set_line_width(1.5)
        ctx.stroke()

    # Due moduli traslucidi affiancati: a sinistra "Rilascio plastica" e a destra "Rilascio carta"
    # (allineati ai lati reali di scarico nel video)
    gap = 18.0
    tile_w = (inner_w - gap) * 0.5
    tile_h = 136.0
    tile_y = CARD2_Y + 58.0

    signals = [
        {
            "title": "Rilascio plastica",
            "act": rel_pl,
            "prog": prog_pl,
            "col": col_plastic,
            "tilt_dir": -1,  # nel video il piatto scende a sinistra per scaricare la plastica
            "x": inner_x,
        },
        {
            "title": "Rilascio carta",
            "act": rel_pa,
            "prog": prog_pa,
            "col": col_paper,
            "tilt_dir": 1,  # nel video il piatto scende a destra per scaricare la carta
            "x": inner_x + tile_w + gap,
        },
    ]

    sig_pulse = 0.5 + 0.5 * math.sin(2.0 * math.pi * (f / 14.0))

    for sig in signals:
        tx = sig["x"]
        act = sig["act"]
        prog = sig["prog"]
        cr, cg, cb = sig["col"]

        # Alone esterno quando il segnale di rilascio è attivo
        if act > 0.02:
            rounded_rect(ctx, tx - 3.0, tile_y - 3.0, tile_w + 6.0, tile_h + 6.0, 20.0)
            ctx.set_source_rgba(cr, cg, cb, (0.18 + 0.10 * sig_pulse) * act)
            ctx.fill()

        # Sfondo modulo
        rounded_rect(ctx, tx, tile_y, tile_w, tile_h, 18.0)
        if act > 0.02:
            t_grad = cairo.LinearGradient(tx, tile_y, tx, tile_y + tile_h)
            t_grad.add_color_stop_rgba(0.0, cr, cg, cb, 0.28 * act + 0.05)
            t_grad.add_color_stop_rgba(1.0, cr * 0.6, cg * 0.6, cb * 0.6, 0.18 * act + 0.05)
            ctx.set_source(t_grad)
            ctx.fill_preserve()
            ctx.set_line_width(1.8)
            ctx.set_source_rgba(cr, cg, cb, 0.30 + 0.65 * act)
            ctx.stroke()
        else:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.045)
            ctx.fill_preserve()
            ctx.set_line_width(1.2)
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.12)
            ctx.stroke()

        # Riga superiore del tile: Icona + spia LED a destra
        ic_size = 40.0
        ic_x = tx + 18.0
        ic_y = tile_y + 16.0
        rounded_rect(ctx, ic_x, ic_y, ic_size, ic_size, 11.0)
        if act > 0.02:
            ctx.set_source_rgba(cr, cg, cb, 0.26 * act + 0.06)
            ctx.fill_preserve()
            ctx.set_line_width(1.2)
            ctx.set_source_rgba(cr, cg, cb, 0.70 * act)
            ctx.stroke()
        else:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.06)
            ctx.fill()

        icon_col = (cr, cg, cb) if act > 0.05 else (0.65, 0.73, 0.84)
        draw_icon_drop_signal(
            ctx,
            ic_x + ic_size * 0.5,
            ic_y + ic_size * 0.5,
            icon_col,
            0.98 if act > 0.05 else 0.60,
            sig["tilt_dir"],
        )

        # Spia LED in alto a destra nel tile
        led_x = tx + tile_w - 24.0
        led_y = tile_y + 30.0
        if act > 0.02:
            ctx.arc(led_x, led_y, 10.0, 0, 2 * math.pi)
            ctx.set_source_rgba(cr, cg, cb, (0.25 + 0.20 * sig_pulse) * act)
            ctx.fill()
            ctx.arc(led_x, led_y, 5.5, 0, 2 * math.pi)
            ctx.set_source_rgba(min(1.0, cr + 0.2), min(1.0, cg + 0.2), min(1.0, cb + 0.2), 0.98)
            ctx.fill()
        else:
            ctx.arc(led_x, led_y, 5.0, 0, 2 * math.pi)
            ctx.set_source_rgba(0.45, 0.53, 0.64, 0.45)
            ctx.fill()

        # Titolo segnale ("Rilascio carta" / "Rilascio plastica")
        ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(20.5)
        if act > 0.05:
            ctx.set_source_rgba(1.0, 1.0, 1.0, 0.99)
        else:
            ctx.set_source_rgba(0.80, 0.86, 0.93, 0.68)
        ctx.move_to(tx + 18.0, tile_y + 84.0)
        ctx.show_text(sig["title"])

        # Sottotitolo stato segnale
        ctx.select_font_face("Fira Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(12.5)
        if act > 0.05:
            ctx.set_source_rgba(min(1.0, cr + 0.22), min(1.0, cg + 0.22), min(1.0, cb + 0.22), 0.96)
            sub_str = "SEGNALE ATTIVO  ·  APERTURA"
        else:
            ctx.set_source_rgba(0.58, 0.66, 0.77, 0.65)
            sub_str = "DISATTIVO"
        ctx.move_to(tx + 18.0, tile_y + 106.0)
        ctx.show_text(sub_str)

        # Sottile barra progresso ciclo attuatore sul fondo del tile
        pbar_x = tx + 18.0
        pbar_y = tile_y + tile_h - 15.0
        pbar_w = tile_w - 36.0
        pbar_h = 5.0
        rounded_rect(ctx, pbar_x, pbar_y, pbar_w, pbar_h, 2.5)
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.09)
        ctx.fill()
        if act > 0.02:
            fill_pw = max(6.0, pbar_w * prog)
            rounded_rect(ctx, pbar_x, pbar_y, fill_pw, pbar_h, 2.5)
            ctx.set_source_rgba(cr, cg, cb, 0.92 * act)
            ctx.fill()

    surface.flush()
    return cairo_surface_to_straight_rgba(surface)


_G_TIMELINE = None
_G_SHADOW = None
_G_OUTDIR = None


def _init_worker(timeline: Dict[str, np.ndarray], shadow: np.ndarray, out_dir: Path) -> None:
    global _G_TIMELINE, _G_SHADOW, _G_OUTDIR
    _G_TIMELINE = timeline
    _G_SHADOW = shadow
    _G_OUTDIR = out_dir


def _render_worker(f: int) -> None:
    rgba = render_frame(f - 1, _G_TIMELINE, _G_SHADOW)
    out_file = _G_OUTDIR / f"frame_{f:04d}.png"
    Image.fromarray(rgba, mode="RGBA").save(out_file, compress_level=2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera i frame PNG RGBA dell'overlay HUD.")
    parser.add_argument("--out-dir", type=Path, default=Path("overlay_frames"))
    parser.add_argument("--paper-arrival", type=int, default=72)
    parser.add_argument("--paper-drop", type=int, default=102)
    parser.add_argument("--plastic-arrival", type=int, default=243)
    parser.add_argument("--plastic-drop", type=int, default=275)
    parser.add_argument("--only-frames", type=str, default="", help="Lista frame separati da virgola per preview rapida")
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    timeline = simulate_timeline(
        num_frames=TOTAL_FRAMES,
        paper_arr=args.paper_arrival,
        paper_drop=args.paper_drop,
        plastic_arr=args.plastic_arrival,
        plastic_drop=args.plastic_drop,
    )

    base_shadow = build_base_shadow_layer()
    save_blur_mask(out_dir / "hud_blur_mask.png")

    if args.only_frames:
        target_frames = [int(x.strip()) for x in args.only_frames.split(",") if x.strip()]
        for f in target_frames:
            rgba = render_frame(f - 1, timeline, base_shadow)
            Image.fromarray(rgba, mode="RGBA").save(out_dir / f"frame_{f:04d}.png", compress_level=2)
    else:
        target_frames = list(range(1, TOTAL_FRAMES + 1))
        workers = min(os.cpu_count() or 4, 8)
        with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(timeline, base_shadow, out_dir)) as ex:
            list(ex.map(_render_worker, target_frames, chunksize=12))

    print(f"Generati {len(target_frames)} frame in {out_dir.resolve()}")


if __name__ == "__main__":
    main()
