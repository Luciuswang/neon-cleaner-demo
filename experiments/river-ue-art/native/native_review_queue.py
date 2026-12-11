"""Local one-shot review controls; no socket, no remote command execution."""
from pathlib import Path
import os, time, traceback, unreal, types, sys
state={}
STONE_TICKETS=True
def arm(first=1):
    if 'cb' in state:return
    base=Path(__file__).parent; qa=Path(os.environ['NATIVE_RIVER_QA'])
    def tick(delta):
        if time.monotonic()<state.get('next',0):return
        state['next']=time.monotonic()+1
        for i in range(first,41):
            mark=qa/f'review-pass-{i}.flag'
            if i in state or not mark.is_file():continue
            state[i]=True
            try:
                scr=base/'review_village.py'; mod=types.ModuleType('river_review_'+str(i))
                mod.__file__=str(scr);sys.modules[mod.__name__]=mod
                mod.PASS_INDEX=i
                exec(compile(scr.read_text(encoding='utf-8-sig'),str(scr),'exec'),mod.__dict__)
            except Exception:
                e=traceback.format_exc();unreal.log_error(e);(qa/f'review-error-{i}.txt').write_text(e)
    state['cb']=unreal.register_slate_post_tick_callback(tick)
