"""Compile food.cpp, run it, and pack the meshes for the page. Needs only Python 3 and a C++17 compiler."""
import base64, gzip, json, os, pathlib, shutil, subprocess, tempfile

here = pathlib.Path(__file__).resolve().parent
out = here.parent / "models"
out.mkdir(exist_ok=True)
cxx = os.getenv("CXX") or shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")
if not cxx:
    raise SystemExit("No C++17 compiler found. Set CXX.")
with tempfile.TemporaryDirectory() as d:
    subprocess.run([cxx, "-std=c++17", "-O2", "-o", f"{d}/food", str(here / "food.cpp")], check=True)
    for name in ("tray", "bread", "factory", "shop"):  # shop: only for the still pictures
        subprocess.run([f"{d}/food", d, name], check=True)
        index = json.loads(pathlib.Path(d, f"{name}.json").read_text())
        data = pathlib.Path(d, f"{name}.bin").read_bytes()
        assert sum((m["nu"] + 1) * (m["nv"] + 1) * 15 for m in index.values()) == len(data)
        text = f"addModels({json.dumps(index, separators=(',', ':'))},\"{base64.b64encode(data).decode()}\");\n"
        (out / f"{name}.js").write_text(text)
        print(name, sum((m["nu"] + 1) * (m["nv"] + 1) for m in index.values()), "points,", len(gzip.compress(text.encode(), 9)) // 1024, "KB compressed")
