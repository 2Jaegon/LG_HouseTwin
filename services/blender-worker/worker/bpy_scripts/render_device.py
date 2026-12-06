"""Cycles 렌더를 그래픽카드(GPU)로 돌리는 설정.

.env `BLENDER_DEVICE=GPU`(또는 AUTO)일 때만 켠다. 기본은 CPU라서 GPU가 없는 서버는 그대로 돈다.
Blender에 들어 있는 `gpu` 모듈과 이름이 겹치지 않게 파일 이름을 render_device로 했다.
`scene.cycles.device = "GPU"`만 바꾸면 Blender가 쓸 장치를 몰라 조용히 CPU로 돈다.
그래서 환경설정에서 장치 종류(OptiX → CUDA → HIP → oneAPI → Metal 순)를 고르고 그 카드를 켠다.

이 PC 기본값으로 저장 (Blender 창에서 렌더할 때도 GPU):
    blender -b -P render_device.py -- --save
"""
from __future__ import annotations

import os
import sys

import bpy

GPU_KINDS = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")


def wanted() -> str:
    return (os.getenv("BLENDER_DEVICE") or "CPU").strip().upper()


def enable_gpu() -> str | None:
    """쓸 수 있는 첫 GPU 종류를 켜고 그 이름을 돌려준다. 카드가 없으면 None."""
    addon = bpy.context.preferences.addons.get("cycles")
    if addon is None:
        return None
    prefs = addon.preferences
    for kind in GPU_KINDS:
        try:
            prefs.compute_device_type = kind
        except TypeError:  # 이 Blender(운영체제)에 없는 종류
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            return kind
    prefs.compute_device_type = "NONE"
    return None


def use_device(scene) -> str:
    """scene을 GPU 또는 CPU로 정하고 실제로 쓰는 장치(OPTIX, CUDA, ..., CPU)를 돌려준다."""
    kind = enable_gpu() if wanted() in ("GPU", "AUTO") else None
    scene.cycles.device = "GPU" if kind else "CPU"
    return kind or "CPU"


if __name__ == "__main__" and "--save" in sys.argv:
    got = enable_gpu()
    if got:
        bpy.ops.wm.save_userpref()
    print("GPU:", got or "없음 (CPU로 렌더)")
