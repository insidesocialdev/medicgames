#!/usr/bin/env python3
"""Installs what Google Play would install (built from the .aab) and tries to break each game on an emulator."""
import json, pathlib, re, subprocess, sys, time
A = pathlib.Path(__file__).resolve().parents[1]; G = json.loads((A/'games.json').read_text())
APKS, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
only = sys.argv[3].split(',') if len(sys.argv) > 3 and sys.argv[3] else list(G)
def adb(*a, t=90):
    try: return subprocess.run(['adb', *a], capture_output=True, timeout=t).stdout.decode('utf-8', 'replace')
    except subprocess.TimeoutExpired: return 'TIMEOUT'
sh = lambda *a, **k: adb('shell', *a, **k)
def shot(n): (OUT/f'{n}.png').write_bytes(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True, timeout=90).stdout)
def size():
    m = re.findall(r'cur=(\d+)x(\d+)', sh('dumpsys', 'window', 'displays')); return tuple(map(int, m[0])) if m else (1080, 2340)
log = lambda: adb('logcat', '-d', '-s', 'TABTGame:V', 'AndroidRuntime:E', 'ActivityManager:E', 'libc:F')
def focused(pkg): return pkg in ''.join(l for l in sh('dumpsys', 'window').splitlines() if 'mCurrentFocus' in l or 'mFocusedApp' in l)
def tap(fx, fy): w, h = size(); sh('input', 'tap', str(int(w*fx)), str(int(h*fy)))
sh('settings', 'put', 'global', 'window_animation_scale', '0'); sh('settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed')
sh('settings', 'put', 'global', 'hide_error_dialogs', '0')
print('Android', sh('getprop', 'ro.build.version.release').strip(), 'API', sh('getprop', 'ro.build.version.sdk').strip(), '| WebView', re.findall(r'versionName=(\S+)', sh('dumpsys', 'package', 'com.google.android.webview'))[:1] or re.findall(r'versionName=(\S+)', sh('dumpsys', 'package', 'com.android.webview'))[:1], flush=True)
rows, bad = [], 0
for slug in only:
    g, pkg, R = G[slug], 'com.thealifbata.' + G[slug]['id'], {}
    act = f'{pkg}/com.thealifbata.shell.MainActivity'
    def ok(k, v): R[k] = bool(v)
    adb('logcat', '-c'); apk = APKS/f'{slug}.apk'
    ok('install', 'Success' in adb('install', '-r', str(apk), t=240))
    sh('cmd', 'connectivity', 'airplane-mode', 'enable')                                  # first launch with no signal at all
    out = sh('am', 'start', '-W', '-n', act); ms = (re.findall(r'TotalTime: (\d+)', out) or ['?'])[0]
    for _ in range(40):
        if 'loaded https' in log(): break
        time.sleep(1)
    ok('opens offline', 'loaded https' in log()); time.sleep(6); shot(slug + '_1menu')
    pid = sh('pidof', pkg).strip()
    tap(.17, .52); time.sleep(2); tap(.3, .68); time.sleep(2); tap(.35, .93); time.sleep(8); shot(slug + '_2tapped')
    sh('cmd', 'connectivity', 'airplane-mode', 'disable')
    sh('input', 'keyevent', 'HOME'); time.sleep(3); sh('am', 'start', '-n', act); time.sleep(4); ok('home and back', sh('pidof', pkg).strip() == pid and focused(pkg))
    sh('input', 'keyevent', 'SLEEP'); time.sleep(2); sh('input', 'keyevent', 'WAKEUP'); sh('wm', 'dismiss-keyguard'); time.sleep(3); ok('screen off and on', sh('pidof', pkg).strip() == pid)
    sh('settings', 'put', 'system', 'accelerometer_rotation', '0')
    for r in ('1', '3', '0'): sh('settings', 'put', 'system', 'user_rotation', r); time.sleep(2)
    ok('rotation', sh('pidof', pkg).strip() == pid)
    w, h = size(); ok('orientation', g['orient'] == 'fullUser' or w > h)
    sh('input', 'keyevent', 'BACK'); time.sleep(2); ui = sh('uiautomator dump /sdcard/u.xml >/dev/null; cat /sdcard/u.xml'); ok('back asks first', 'Leave the game?' in ui and focused(pkg)); shot(slug + '_3back')
    sh('input', 'keyevent', 'BACK'); time.sleep(1)
    adb('root'); time.sleep(3); adb('wait-for-device'); n = log().count('loaded https')
    ps = [l.split()[1] for l in sh('ps', '-A').splitlines() if 'sandboxed_process' in l and 'webview' in l]
    for p in ps: sh('kill', '-9', p)
    time.sleep(12); ok('recovers from memory kill', bool(ps) and 'renderer gone' in log() and log().count('loaded https') > n and sh('pidof', pkg).strip() == pid)
    sh('monkey', '-p', pkg, '--pct-touch', '65', '--pct-motion', '30', '--pct-appswitch', '5', '--pct-syskeys', '0', '--throttle', '40', '-s', '7', '--ignore-security-exceptions', '500', t=180); time.sleep(3)
    if not focused(pkg): sh('am', 'start', '-n', act); time.sleep(4)
    L = log(); shot(slug + '_4after')
    ok('no crash', 'FATAL EXCEPTION' not in L and 'Fatal signal' not in ''.join(l for l in L.splitlines() if pkg in l)); ok('no freeze', f'ANR in {pkg}' not in L)
    js = sorted(set(re.findall(r'js: (.*)', L))); js = [j for j in js if 'ERR_INTERNET_DISCONNECTED' not in j and 'ERR_NAME_NOT' not in j and 'Failed to load resource' not in j]
    ok('no script errors', not [j for j in js if 'Uncaught' in j])
    miss = sorted(set(re.findall(r'missing (\S+)', L))); ok('no missing files', not miss)
    mem = (re.findall(r'TOTAL PSS:\s+(\d+)', sh('dumpsys', 'meminfo', pkg)) or ['0'])[0]
    (OUT/f'{slug}.log').write_text(L); sh('am', 'force-stop', pkg); adb('uninstall', pkg)
    f = [k for k, v in R.items() if not v]; bad += bool(f)
    rows.append(dict(game=slug, start_ms=ms, app_mb=round(int(mem)/1024), failed=f, checks=len(R), js=js[:6], missing=miss)); print(json.dumps(rows[-1]), flush=True)
(OUT/'result.json').write_text(json.dumps(rows, indent=1)); print('games with a failed check:', bad); sys.exit(1 if bad else 0)
