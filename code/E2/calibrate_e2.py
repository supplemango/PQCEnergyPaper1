#!/usr/bin/env python3
# VERSION v20261014.2301   (vYYYYMMDD.HHMM, UK local time of the last edit; bump on every change)
"""
calibrate_e2.py -- how long does one key take on THIS platform, for each E2 condition?

Run it like every other program on the library, on the DUT it describes, before the first E2 session:

    sudo python3 ~/pqc/E2/calibrate_e2.py

It reads conditions.csv (the same file the experimenter reads) and, for each condition, generates keys one after
another with the one keygen command both programs use (openssl genpkey, the testbed's OpenSSL 3.5.8) until at least
--seconds (default 60) have passed, finishing the key in progress; a single slow key therefore counts (RSA-15360 on
DUT-RISCV takes about 9 minutes). A condition is given up after --cap-seconds (default 900 = 15 min) without a result.
The result is the mean seconds per key and the number of keys measured, written to

    calibration_<hostname>.csv        next to this program (tracked in git: commit and push it from the DUT)

with columns  label,seconds_per_key,keys_measured. The experimenter divides its target run length by seconds_per_key
to get the number of keys per run (minimum 5). A condition with only a few keys is approximate (RSA key search time is
random); the 2x maximum-duration guard in the experimenter covers that.

If the calibration file already exists you are asked, for each condition that has an entry, whether to redo it (y/n).
All the questions come first, then the external-fan question, then the run goes ahead unattended. New conditions are
always run. The file is saved after every condition, so a stopped run keeps what it finished.

Environment: the library's setup() with the governor and CPU clock pinned, the external-fan prompt and the background
jobs paused, as for every experiment; NO reference temperature and NO thermal gate (this is timing only, no energy), no
clock sync (durations use the monotonic clock). Throttling seen during a condition is reported loudly: a throttled
number is too slow and that condition should be redone.

Outputs (outside git), in <invoking user's home>/E2/<session_id>-CAL/ :  session.log and keys.csv (every key's time).
A one-line STATUS file is kept in <home>/E2/STATUS as for the experiments (its log path says -CAL).
"""
import argparse
import csv
import os
import sys
import time

sys.dont_write_bytecode = True           # running as root: never leave root-owned __pycache__ in the git tree
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import platform_env                       # noqa: E402
import harness                            # noqa: E402
import e2_common                          # noqa: E402

CALIBRATE_VERSION = "v20261014.2301"
platform_env.require_root(os.path.basename(sys.argv[0]))      # FIRST statement: nothing has been touched yet

MIN_KEYS_FOR_GOOD = 5          # fewer keys than this and the figure is marked approximate
FAILS_PER_CONDITION = 3        # consecutive failed keys before a condition is given up
CONDITIONS_FAILED_ABORT = 3    # consecutive conditions with no result before the session is aborted


def ask_yn(question):
    """y/n at the terminal; no terminal (or EOF) counts as n."""
    if not (sys.stdin is not None and sys.stdin.isatty()):
        return False
    while True:
        try:
            ans = input("%s [y/n]: " % question).strip().lower()
        except EOFError:
            return False
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False


def calibrate_one(cmd, oenv, seconds, cap, progress):
    """Time keys until `seconds` have passed (finishing the key in progress) or `cap` seconds have gone.
    Returns (times, note): times = seconds of every successful key; note = '' or why it stopped badly."""
    times, fails, note = [], 0, ""
    t0 = time.monotonic()
    last_prog = -1.0
    while True:
        remaining = cap - (time.monotonic() - t0)
        if remaining <= 0:
            note = "cap of %d s reached" % cap
            break
        dt, rc, err = e2_common.time_one_key(cmd, oenv, remaining)
        if dt is None:
            note = "a key was still running at the %d s cap (killed)" % cap
            break
        if rc != 0:
            fails += 1
            note = "keygen failed (rc=%s): %s" % (rc, err[-160:].replace("\n", " "))
            if fails >= FAILS_PER_CONDITION:
                break
            continue
        fails, note = 0, ""
        times.append(dt)
        el = time.monotonic() - t0
        if el - last_prog >= 1.0:
            last_prog = el
            progress(el, len(times))
        if el >= seconds:
            break
    return times, note


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--seconds", type=float, default=60.0, help="measure each condition for at least this long (default 60)")
    ap.add_argument("--cap-seconds", type=float, default=900.0, help="give up on a condition after this long (default 900 = 15 min)")
    ap.add_argument("--openssl", default=None, help="path to openssl (default /usr/local/ssl/bin/openssl, must be 3.5.8)")
    ap.add_argument("--conditions", default=os.path.join(HERE, "conditions.csv"))
    ap.add_argument("--fan-confirmed", action="store_true", help="library option: skip the external-fan question")
    ap.add_argument("--cpu-clock", default="default", help="library option: default | turbo | noturbo | <MHz>")
    a = ap.parse_args()
    if a.version:
        print("calibrate_e2.py", CALIBRATE_VERSION, "| e2_common", e2_common.E2_COMMON_VERSION,
              "| platform_env", platform_env.PLATFORM_ENV_VERSION, "| harness", harness.HARNESS_VERSION)
        return 0

    host = e2_common.platform_name()
    print("E2 calibration  %s   calibrate_e2 %s | platform_env %s | harness %s" %
          (host, CALIBRATE_VERSION, platform_env.PLATFORM_ENV_VERSION, harness.HARNESS_VERSION), flush=True)
    try:
        conds = e2_common.load_conditions(a.conditions)
        cal_path = e2_common.calibration_path(HERE, host)
        cal = e2_common.load_calibration(cal_path)
    except ValueError as e:
        print("ERROR:", e)
        return 1
    exe = e2_common.openssl_path(a.openssl)
    if not exe or not os.path.exists(exe):
        print("ERROR: openssl not found (%s); give --openssl PATH" % (exe or "none"))
        return 1
    oenv = harness.openssl_runtime_env(exe)
    ver = e2_common.openssl_version(exe, oenv)
    if not ver or e2_common.OPENSSL_EXPECTED not in ver:
        print("ERROR: %s reports %r; the benchmark build is OpenSSL %s. Give --openssl PATH of the 3.5.8 build." %
              (exe, ver, e2_common.OPENSSL_EXPECTED))
        return 1
    order = [c["label"] for c in conds]                       # file order, for the saved file
    plan = e2_common.sort_for_execution(conds)                # first / shuffled / last

    # ---- the questions come first, so that the run itself is unattended
    to_run, kept = [], []
    for c in plan:
        if c["label"] in cal:
            spk, n = cal[c["label"]]
            if ask_yn("%-12s already calibrated (%.6g s/key from %d keys). Redo?" % (c["label"], spk, n)):
                to_run.append(c)
            else:
                kept.append(c["label"])
        else:
            to_run.append(c)
    if not to_run:
        print("Nothing to do: all %d conditions already have an entry in %s" % (len(conds), os.path.basename(cal_path)))
        return 0
    print("Plan: %d condition(s) to measure (%s), %d kept. Each takes at least %g s; a slow key can take up to %g min." %
          (len(to_run), ", ".join(c["label"] for c in to_run), len(kept), a.seconds, a.cap_seconds / 60.0), flush=True)

    harness.ignore_sighup()
    home = harness.invoking_user_home()
    session_id = time.strftime("%Y%m%d-%H%M%S") + "-" + host
    sdir = os.path.join(home, "E2", session_id + "-CAL")
    os.makedirs(sdir, exist_ok=True)
    log = harness.SessionLog(os.path.join(sdir, "session.log"), verbose=False)     # False: live progress line on a terminal
    status = harness.StatusFile(os.path.join(home, "E2", "STATUS"), len(to_run), log.path)
    status.running(0, 0)
    log.log("session %s-CAL; calibrate_e2 %s; e2_common %s; platform_env %s; harness %s" %
            (session_id, CALIBRATE_VERSION, e2_common.E2_COMMON_VERSION, platform_env.PLATFORM_ENV_VERSION, harness.HARNESS_VERSION))
    log.log("command line: " + " ".join(sys.argv))
    log.log("openssl: %s (%s)" % (ver, exe))
    log.log("target %.0f s per condition, cap %.0f s; calibration file %s" % (a.seconds, a.cap_seconds, cal_path))

    env = platform_env.PlatformEnvironment(log=log.log, fan_confirmed=a.fan_confirmed, cpu_clock=a.cpu_clock)
    kf = open(os.path.join(sdir, "keys.csv"), "w", newline="", buffering=1)
    kw = csv.writer(kf, lineterminator="\n")
    kw.writerow(["label", "index", "seconds"])
    done, abort_reason, no_result_in_row = 0, None, 0
    no_result, throttled, approx, results = [], [], [], {}
    try:
        env.setup(measure_ref=False)                          # pins, quiet background, fan question; no T_ref, no gate
        for i, c in enumerate(to_run, 1):
            label = c["label"]
            cmd = e2_common.keygen_cmd(exe, c["openssl_args"])
            log.log("--- %d/%d: %s: %s" % (i, len(to_run), label, " ".join(cmd)))
            thr0 = env.throttle_state()
            temp0 = env.read_temp()
            t_start = time.monotonic()

            def progress(el, n, _i=i, _label=label):
                log.progress("[%d/%d] %-12s %5.0f s of %.0f   %d keys" % (_i, len(to_run), _label, el, a.seconds, n))

            times, note = calibrate_one(cmd, oenv, a.seconds, a.cap_seconds, progress)
            log.clear_inline()
            thr = env.throttle_state(since=thr0)
            temp1 = env.read_temp()
            for k, t in enumerate(times, 1):
                kw.writerow([label, k, "%.6f" % t])
            if thr.get("throttled"):
                throttled.append(label)
                log.error("%s: THROTTLING seen during the measurement (%s); the figure is probably too slow: redo this condition "
                          "once the board has cooled" % (label, thr.get("detail")))
            if not times:
                no_result.append(label)
                no_result_in_row += 1
                log.error("%s: NO RESULT (%s)" % (label, note or "no key completed"))
            else:
                no_result_in_row = 0
                spk = sum(times) / len(times)
                cal[label] = (spk, len(times))
                results[label] = (spk, len(times))
                e2_common.save_calibration(cal_path, cal, order)
                harness.chown_to_user(cal_path)
                few = len(times) < MIN_KEYS_FOR_GOOD
                if few:
                    approx.append(label)
                if note:
                    log.log("%s: note: %s" % (label, note))
                log.log("%s: %.6g s/key from %d key(s) in %.0f s; min %.6g max %.6g; temperature %s -> %s C%s" %
                        (label, spk, len(times), time.monotonic() - t_start, min(times), max(times),
                         "n/a" if temp0 is None else "%.1f" % temp0, "n/a" if temp1 is None else "%.1f" % temp1,
                         "; APPROXIMATE (fewer than %d keys)" % MIN_KEYS_FOR_GOOD if few else ""))
                log.screen("%-12s %12.6g s/key  %6d key(s)%s%s" % (label, spk, len(times),
                           "   approximate" if few else "", "   THROTTLED" if label in throttled else ""))
            done = i
            status.running(done, len(log.errors))
            if no_result_in_row >= CONDITIONS_FAILED_ABORT:
                abort_reason = "%d conditions in a row gave no result" % no_result_in_row
                break
    except platform_env.EnvError as e:
        abort_reason = "environment error: %s" % e
        log.error(abort_reason)
    except KeyboardInterrupt:
        abort_reason = "interrupted"
    except SystemExit:
        abort_reason = "terminated"
        raise
    finally:
        try:
            env.teardown()
        finally:
            log.clear_inline()
            log.summary()
            if no_result:
                log.screen("NO RESULT for: %s -- the experimenter will refuse to run until these have an entry "
                           "(see the errors above)" % ", ".join(no_result), file=True)
            if throttled:
                log.screen("THROTTLED during: %s -- redo these (answer y to the question next time)" % ", ".join(throttled), file=True)
            if abort_reason:
                log.log("SESSION ABORTED: " + abort_reason)
                status.aborted(done, abort_reason)
            else:
                log.log("SESSION COMPLETE: %d/%d condition(s), %d error(s)" % (done, len(to_run), len(log.errors)))
                status.completed(done, len(log.errors))
                log.screen("CALIBRATION COMPLETE  %d condition(s)  %d error(s)   log: %s" % (done, len(log.errors), log.path))
            if results or kept:
                log.screen("Calibration file: %s" % cal_path)
                log.screen("Commit it:  cd ~/pqc && git add E2/%s && git commit -m 'calibration %s' && git push" %
                           (os.path.basename(cal_path), host))
            kf.close()
            log.close()
            harness.chown_to_user(os.path.join(home, "E2"))
    return 1 if abort_reason or no_result else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except platform_env.EnvError as e:
        if "must be run as root" not in str(e):
            print("ERROR:", e)
        sys.exit(1)
