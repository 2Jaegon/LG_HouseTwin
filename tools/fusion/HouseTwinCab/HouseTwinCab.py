"""HouseTwin 맞춤장 치수 기준 애드인.

작업 폴더(기본 ~/Documents/HouseTwinFusionJobs, 같은 폴더의 jobs_dir.txt로 바꿈)에 `<이름>.job.json`이 들어오면
Fusion 메인 스레드에서 builder.run()을 부르고 `<이름>.result.json`을 남긴다.
받는 것은 부재 상자 데이터(JSON)뿐이다. 코드나 명령은 받지 않는다.
"""
import importlib
import json
import os
import sys
import threading
import traceback

import adsk.core

HERE = os.path.dirname(os.path.abspath(__file__))
EVENT_ID = "HouseTwinCabJob"
app = adsk.core.Application.get()
_handlers = []
_stop = None
_event = None


def jobs_dir():
    cfg = os.path.join(HERE, "jobs_dir.txt")
    if os.path.exists(cfg):
        with open(cfg, encoding="utf-8") as f:
            path = f.read().strip()
        if path:
            return path
    return os.path.join(os.path.expanduser("~"), "Documents", "HouseTwinFusionJobs")


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


class _JobHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        job_path = json.loads(args.additionalInfo)["path"]
        result_path = job_path[: -len(".job.json")] + ".result.json"
        try:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import builder
            importlib.reload(builder)
            _write(result_path, builder.run(job_path))
        except Exception:
            _write(result_path, {"ok": False, "error": traceback.format_exc()})


class _Poller(threading.Thread):
    def __init__(self, folder, stop):
        super().__init__(daemon=True)
        self.folder, self.stop, self.sent = folder, stop, set()

    def run(self):
        while not self.stop.wait(1.0):
            try:
                names = sorted(os.listdir(self.folder))
            except OSError:
                continue
            for name in names:
                if not name.endswith(".job.json"):
                    continue
                path = os.path.join(self.folder, name)
                try:
                    key = (name, os.path.getmtime(path))
                except OSError:
                    continue
                if key in self.sent:
                    continue
                if os.path.exists(os.path.join(self.folder, name[: -len(".job.json")] + ".result.json")):
                    continue
                self.sent.add(key)
                app.fireCustomEvent(EVENT_ID, json.dumps({"path": path}))


def run(context):
    global _stop, _event
    try:
        folder = jobs_dir()
        os.makedirs(folder, exist_ok=True)
        _event = app.registerCustomEvent(EVENT_ID)
        handler = _JobHandler()
        _event.add(handler)
        _handlers.append(handler)
        _stop = threading.Event()
        _Poller(folder, _stop).start()
        _write(os.path.join(folder, "addin_status.json"), {"running": True, "jobs_dir": folder, "version": app.version})
    except Exception:
        app.userInterface.messageBox("HouseTwinCab 시작 실패\n" + traceback.format_exc())


def stop(context):
    try:
        if _stop:
            _stop.set()
        if _event:
            app.unregisterCustomEvent(EVENT_ID)
        folder = jobs_dir()
        if os.path.isdir(folder):
            _write(os.path.join(folder, "addin_status.json"), {"running": False, "jobs_dir": folder})
    except Exception:
        pass
