"""Retry transient SSH connection errors within a fixed total attempt budget."""
import time


def connect_bounded(connect, transient_errors, fatal_errors, attempts=5, sleep=time.sleep):
    for attempt in range(attempts):
        try:
            return connect()
        except fatal_errors:
            raise
        except transient_errors:
            if attempt+1==attempts:
                raise
            delay=min(2**attempt,15)
            print(f'Transient SSH connection failure; retry {attempt+2}/{attempts} in {delay}s.',flush=True)
            sleep(delay)
