#!/usr/bin/env python3
"""
Script Blender Python per integrare l'overlay HUD traslucido e l'effetto
vetro smerigliato (frosted glass) nel Sequencer di 'video.blend'.

Uso:
    blender -b video.blend --python apply_to_blender.py
"""

import os
import bpy

OVERLAY_SUBDIR = "overlay_frames"
MASK_FILENAME = "hud_blur_mask.png"

MANAGED_STRIP_NAMES = {
    "HUD Blur Mask",
    "HUD Frosted Base",
    "HUD Frosted Blur",
    "HUD Overlay AI",
}


def main() -> None:
    scene = bpy.context.scene
    seq = scene.sequence_editor
    if seq is None:
        seq = scene.sequence_editor_create()

    # Rimuovi eventuali tracce gestite da esecuzioni precedenti (idempotente)
    to_remove = [s for s in list(seq.strips_all) if s.name in MANAGED_STRIP_NAMES]
    # Rimuovi prima gli effetti dipendenti (es. GAUSSIAN_BLUR prima di ADJUSTMENT)
    for s in sorted(to_remove, key=lambda x: x.channel, reverse=True):
        seq.strips.remove(s)

    frame_start = scene.frame_start  # 1
    frame_end = scene.frame_end      # 436
    length = frame_end - frame_start + 1

    blend_dir = os.path.dirname(bpy.data.filepath)
    overlay_dir = os.path.join(blend_dir, OVERLAY_SUBDIR)

    # 1. Strip maschera (mutata così non compare nel compositing diretto, usata dal modifier MASK)
    mask_rel_path = f"//{OVERLAY_SUBDIR}/{MASK_FILENAME}"
    mask_strip = seq.strips.new_image(
        name="HUD Blur Mask",
        filepath=mask_rel_path,
        channel=4,
        frame_start=frame_start,
    )
    mask_strip.right_handle = frame_start + length
    mask_strip.mute = True

    # 2. Adjustment strip di cattura dei canali sottostanti (canali 1..3: video + fade finale)
    adj_strip = seq.strips.new_effect(
        name="HUD Frosted Base",
        type="ADJUSTMENT",
        channel=5,
        frame_start=frame_start,
        length=length,
    )
    adj_strip.blend_type = "ALPHA_OVER"

    # 3. Gaussian Blur mascherato esattamente sulla sagoma arrotondata dei pannelli HUD
    blur_strip = seq.strips.new_effect(
        name="HUD Frosted Blur",
        type="GAUSSIAN_BLUR",
        channel=6,
        frame_start=frame_start,
        input1=adj_strip,
    )
    blur_strip.size_x = 18.0
    blur_strip.size_y = 18.0
    blur_strip.blend_type = "ALPHA_OVER"

    mask_mod = blur_strip.modifiers.new(name="Glass Panels Mask", type="MASK")
    mask_mod.input_mask_type = "STRIP"
    mask_mod.input_mask_strip = mask_strip
    mask_mod.mask_time = "RELATIVE"

    # 4. Sequenza PNG RGBA traslucida (frame_0001.png .. frame_0436.png) sul canale 7
    first_frame_rel = f"//{OVERLAY_SUBDIR}/frame_{frame_start:04d}.png"
    hud_strip = seq.strips.new_image(
        name="HUD Overlay AI",
        filepath=first_frame_rel,
        channel=7,
        frame_start=frame_start,
    )
    for f in range(frame_start + 1, frame_end + 1):
        fname = f"frame_{f:04d}.png"
        full_p = os.path.join(overlay_dir, fname)
        if not os.path.exists(full_p):
            raise FileNotFoundError(f"Frame mancante: {full_p}")
        hud_strip.elements.append(fname)

    hud_strip.blend_type = "ALPHA_OVER"
    hud_strip.blend_alpha = 1.0
    if hasattr(hud_strip, "alpha_mode"):
        hud_strip.alpha_mode = "STRAIGHT"

    bpy.ops.wm.save_mainfile()
    print(f"[OK] Salvato {bpy.data.filepath} con {length} frame di overlay HUD traslucido.")


if __name__ == "__main__":
    main()
