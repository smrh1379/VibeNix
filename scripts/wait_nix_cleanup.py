"""Bounded wait for legitimate sandbox cleanup; never bypass identity failures."""
import time


def wait_for_idle(verify, pending_error, timeout=180, interval=3, clock=time.monotonic, sleep=time.sleep):
    deadline=clock()+timeout
    announced=False
    while True:
        try:
            return verify()
        except pending_error:
            if clock()>=deadline:
                raise RuntimeError('Nix cleanup did not finish within the bounded wait; study remains stopped')
            if not announced:
                print('Waiting up to 180 seconds for prior Nix sandbox cleanup; identity checks remain enforced.',flush=True)
                announced=True
            sleep(min(interval,max(0,deadline-clock())))
