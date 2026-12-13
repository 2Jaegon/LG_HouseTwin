"""Blender를 GPU로 돌리는 설정 (bpy_scripts/render_device.py). bpy 없이 가짜 모듈로 확인한다."""
from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "services" / "blender-worker" / "worker" / "bpy_scripts"


class Dev:
    def __init__(self, name, type_):
        self.name, self.type, self.use = name, type_, False


class Prefs:
    def __init__(self, kinds):
        self._kinds = kinds  # {"OPTIX": [Dev...], ...}
        self._type = "NONE"
        self.devices = []

    @property
    def compute_device_type(self):
        return self._type

    @compute_device_type.setter
    def compute_device_type(self, v):
        if v != "NONE" and v not in self._kinds:
            raise TypeError(f"enum {v} not found")
        self._type = v

    def get_devices(self):
        self.devices = [Dev("CPU", "CPU")] + list(self._kinds.get(self._type, []))


def load(monkeypatch, kinds):
    prefs = Prefs(kinds)
    addon = types.SimpleNamespace(preferences=prefs)
    bpy = types.SimpleNamespace(context=types.SimpleNamespace(
        preferences=types.SimpleNamespace(addons={"cycles": addon})))
    monkeypatch.setitem(sys.modules, "bpy", bpy)
    monkeypatch.syspath_prepend(str(SCRIPTS))
    sys.modules.pop("render_device", None)
    mod = importlib.import_module("render_device")
    scene = types.SimpleNamespace(cycles=types.SimpleNamespace(device="CPU"))
    return mod, prefs, scene


NVIDIA = {"OPTIX": [Dev("RTX", "OPTIX")], "CUDA": [Dev("RTX", "CUDA")]}


def test_cpu_by_default_so_the_server_keeps_working(monkeypatch):
    monkeypatch.delenv("BLENDER_DEVICE", raising=False)
    gpu, prefs, scene = load(monkeypatch, NVIDIA)
    assert gpu.use_device(scene) == "CPU"
    assert scene.cycles.device == "CPU"
    assert prefs.compute_device_type == "NONE"


def test_gpu_turns_on_optix_and_its_devices(monkeypatch):
    monkeypatch.setenv("BLENDER_DEVICE", "GPU")
    gpu, prefs, scene = load(monkeypatch, NVIDIA)
    assert gpu.use_device(scene) == "OPTIX"
    assert scene.cycles.device == "GPU"
    assert prefs.compute_device_type == "OPTIX"
    assert [d.type for d in prefs.devices if d.use] == ["OPTIX"]


def test_falls_back_to_cuda_when_optix_has_no_card(monkeypatch):
    monkeypatch.setenv("BLENDER_DEVICE", "gpu")
    gpu, prefs, scene = load(monkeypatch, {"OPTIX": [], "CUDA": [Dev("GTX", "CUDA")]})
    assert gpu.use_device(scene) == "CUDA"
    assert scene.cycles.device == "GPU"


@pytest.mark.parametrize("want", ["GPU", "AUTO"])
def test_no_gpu_card_means_cpu_not_a_crash(monkeypatch, want):
    monkeypatch.setenv("BLENDER_DEVICE", want)
    gpu, prefs, scene = load(monkeypatch, {})
    assert gpu.use_device(scene) == "CPU"
    assert scene.cycles.device == "CPU"
