with open("/home/orangepi/grbl-sender/app.py", "r", encoding="utf-8") as f:
    code = f.read()

start_m = '@app.route("/api/cameras")'
end_m = "def generate_mjpeg(device_path):"
s_idx = code.find(start_m)
e_idx = code.find(end_m)

if s_idx == -1 or e_idx == -1:
    print("Ошибка поиска маркера")
    exit(1)

new_api = '''@app.route("/api/cameras")
def api_cameras():
    if cv2 is None:
        return jsonify({"ok": False, "cameras": []})
    cams = []
    skip = ("v4l2", "isp", "codec", "vpu", "decoder", "encoder", "rga", "metadata", "m2m")
    for path in sorted(glob.glob("/dev/video*")):
        dev = path.split("/")[-1]
        n_file = f"/sys/class/video4linux/{dev}/name"
        i_file = f"/sys/class/video4linux/{dev}/index"
        label = dev
        try:
            with open(n_file, "r", errors="ignore") as f:
                name = f.read().strip()
            if any(k in name.lower() for k in skip):
                continue
            if os.path.exists(i_file):
                with open(i_file, "r") as f:
                    if f.read().strip() != "0":
                        continue
            label = f"{path} — {name}"
        except Exception:
            pass
        cams.append({"device": path, "label": label})
    return jsonify({"ok": True, "cameras": cams})

'''

if "import os" not in code:
    code = "import os\n" + code

code = code[:s_idx] + new_api + code[e_idx:]

with open("/home/orangepi/grbl-sender/app.py", "w", encoding="utf-8") as f:
    f.write(code)
