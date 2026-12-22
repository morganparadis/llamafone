"""Compile tools/dev/llamafone_dev_<name>.py (default: titles) with the bundled Python 3.7 and
zip it into the Mods folder as a .ts4script (dev-only; delete it from Mods
when done). The game only loads compiled .pyc files from .ts4script zips."""
import os, subprocess, sys, tempfile, zipfile
name = "llamafone_dev_" + (sys.argv[1] if len(sys.argv) > 1 else "titles")
here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, name + ".py")
py37 = os.path.join(here, "..", "python37", "python.exe")
mods = os.path.join(os.path.expanduser("~"), "Documents", "Electronic Arts", "The Sims 4", "Mods")
out = os.path.join(mods, name + ".ts4script")
with tempfile.TemporaryDirectory() as tmp:
    pyc = os.path.join(tmp, name + ".pyc")
    subprocess.run([py37, "-c", f"import py_compile; py_compile.compile(r'{src}', r'{pyc}', doraise=True)"],
                   check=True)
    with zipfile.ZipFile(out, "w") as z:
        z.write(pyc, name + ".pyc")
print("wrote", out, "-- delete it when done (steps are at the top of the script)")
