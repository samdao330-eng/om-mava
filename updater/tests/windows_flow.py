"""End-to-end check of OM MAVA Updater on a clean machine (run by .github/workflows/updater-windows.yml).

Does what an editor does with no token: list releases -> download the newest OM -> install it into a fresh
folder -> om-setup ("Cài công cụ") -> every tool OK -> OM's own Python answers. Then opens the window briefly.
Any step failing exits non-zero with the reason, so the job goes red before a build ships.
"""
import os, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # -I ignores PYTHONIOENCODING; CI console is cp1252
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)
sys.path.insert(0, APP)
import update_core as core

INSTALL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.expanduser("~"), "OpenMontage-test")


def step(name):
    print(f"\n=== {name}", flush=True)


step("certificate check")
ctx = core._ssl_context()
print(type(ctx).__module__, type(ctx).__name__)
if core.IS_WIN:
    assert type(ctx).__module__.startswith("truststore"), "Windows must verify with truststore"

step("no token")
assert core.token_source() is None, f"expected no token, got {core.token_source()}"

step("list releases")
rels = core.fetch_releases()
assert rels, "no releases"
newest = rels[0]
print("newest:", newest["version"])

step("download")
t = time.time()
core.download(newest, lambda d, n: None)
print(f"ok in {time.time() - t:.0f}s")

step(f"install into {INSTALL}")
real_setup, core.run_setup = core.run_setup, lambda *a, **k: None
core.install(newest["version"], INSTALL, on_line=lambda s: print("  ", s, flush=True))
core.run_setup = real_setup
# test the om-setup.ps1 in this repo (the one the next OM release will carry), saved the way releases ship it
if core.IS_WIN:
    repo_ps1 = os.path.join(os.path.dirname(APP), "tools-dong-goi", "om-setup.ps1")
    with open(repo_ps1, encoding="utf-8") as f:
        text = f.read()
    with open(os.path.join(INSTALL, "om-setup.ps1"), "w", encoding="utf-8-sig", newline="") as f:
        f.write(text)

step("om-setup (Cài công cụ)")
t = time.time()
core.run_setup(INSTALL, lambda s: print("  ", s, flush=True))
print(f"ok in {time.time() - t:.0f}s")

step("tools")
status = core.tool_status(INSTALL)
for name, ok in status:
    print(f"  {name}: {'OK' if ok else 'MISSING'}")
missing = [n for n, ok in status if not ok]
assert not missing, f"tools missing after setup: {missing}"

step("OM python")
py = os.path.join(INSTALL, ".venv", "Scripts" if core.IS_WIN else "bin", "python.exe" if core.IS_WIN else "python")
out = subprocess.run([py, "-m", "tools", "list"], cwd=INSTALL, capture_output=True, text=True, encoding="utf-8",
                     errors="replace")
print(out.stdout[-1500:], out.stderr[-1500:])
assert out.returncode == 0, "OM `python -m tools list` failed"

step("window opens")
import tkinter as tk
import updater_gui as gui
root = tk.Tk()
gui.FONT = gui.load_fonts()
gui.App(root)
root.after(8000, root.destroy)
root.mainloop()
print("window ok")
print("\nALL GREEN")
