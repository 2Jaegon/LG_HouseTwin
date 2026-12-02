"""Local Fusion script runner for this repository's authorized CAD scripts.

Start manually in Fusion Scripts. No network or startup registration. The worker
only signals; every adsk operation executes in Fusion's main-thread custom event.
"""
from pathlib import Path
import adsk.core,threading,json,time,traceback
R=Path(__file__).resolve().parents[4]
QUEUE=R/'tmp/cad-jobs';EVENT='LGHouseTwinFridgeJobs20261202'
_handlers=[];_stop=threading.Event();_pending=False;_last=None
def write(q):
 QUEUE.mkdir(parents=True,exist_ok=True)
 (QUEUE/'response.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
class Job(adsk.core.CustomEventHandler):
 def notify(self,args):
  global _pending
  request=json.loads(args.additionalInfo)
  try:
   p=(R/request['script']).resolve();assert p.is_relative_to(R/'tools/modeling') and p.suffix=='.py'
   write(dict(id=request['id'],status='running',script=request['script']))
   scope={'__file__':str(p),'JOB':request}
   exec(compile(p.read_text('utf8'),str(p),'exec'),scope)
   scope['run']('')
   write(dict(id=request['id'],status='success',script=request['script']))
  except Exception:
   write(dict(id=request['id'],status='error',traceback=traceback.format_exc()))
  _pending=False
def worker():
 global _last,_pending
 while not _stop.wait(.5):
  p=QUEUE/'request.json'
  if _pending or not p.exists():continue
  request=json.loads(p.read_text('utf8'))
  if request['id']==_last:continue
  _last=request['id'];_pending=True
  adsk.core.Application.get().fireCustomEvent(EVENT,json.dumps(request))
def run(context):
 app=adsk.core.Application.get();handler=Job();event=app.registerCustomEvent(EVENT);event.add(handler);_handlers.append(handler)
 write(dict(status='ready',root=str(R)))
 threading.Thread(target=worker,daemon=True).start();adsk.autoTerminate(False)
def stop(context):
 _stop.set();adsk.core.Application.get().unregisterCustomEvent(EVENT);_handlers.clear()
