"""Invoke pinned evaluator with observable subprocess outcomes, not silent exclusion.

The upstream source is unchanged. Eligibility evaluation errors become explicit
infrastructure errors instead of being misreported as no reference tests.
"""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import time

script=Path(sys.argv[1])
args=sys.argv[2:]
logdir=Path(args[args.index('--log-dir')+1])
logdir.mkdir(parents=True,exist_ok=True)
events=[]
original_run=subprocess.run


def observed_run(command,*pos,**kwargs):
    started=time.monotonic()
    event={'command':command,'timeout_limit':kwargs.get('timeout')}
    try:
        result=original_run(command,*pos,**kwargs)
        event.update({'returncode':result.returncode,'stderr':str(result.stderr or '')[:10000]})
        return result
    except subprocess.TimeoutExpired:
        event['timed_out']=True
        raise
    finally:
        event['elapsed_seconds']=round(time.monotonic()-started,3)
        events.append(event)
        (logdir/'subprocess-events.json').write_text(json.dumps(events,indent=2)+'\n')


class Tee(io.StringIO):
    def __init__(self,original):
        super().__init__()
        self.original=original

    def write(self,text):
        self.original.write(text)
        self.original.flush()
        return super().write(text)


module=runpy.run_path(str(script),run_name='pinned_validator')
globals_=module['main'].__globals__
original_check=globals_['check_attrs_presence_bulk']


def checked_eligibility(*args,**kwargs):
    output=Tee(sys.stdout)
    with contextlib.redirect_stdout(output):
        result=original_check(*args,**kwargs)
    text=output.getvalue()
    if 'Nix eval failed when checking attrs presence' in text or 'Error checking attrs presence' in text:
        (logdir/'eligibility-error.txt').write_text(text)
        raise RuntimeError('Reference eligibility evaluation failed; NOT a no-reference-tests exclusion')
    (logdir/'reference-attrs.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


globals_['check_attrs_presence_bulk']=checked_eligibility
subprocess.run=observed_run
sys.argv=[str(script),*args]
try:
    module['main']()
finally:
    subprocess.run=original_run
