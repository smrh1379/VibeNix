"""Classification for longer-time build diagnostics, separate from main results."""


def classify(returncode, wall_timeout, log):
    if returncode==0:
        return 'build_pass'
    lower=log.lower()
    if wall_timeout or 'timed out' in lower or 'time limit' in lower:
        return 'diagnostic_timeout'
    return 'build_fail'
