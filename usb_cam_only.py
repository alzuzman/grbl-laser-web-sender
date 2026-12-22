with open("/home/orangepi/grbl-sender/app.py", "r", encoding="utf-8") as f:
    code = f.read()

start_m = '@app.route("/api/cameras")'
end_m = "def generate_mjpeg(device_path):"
s_idx = code.find(start_m)
e_idx = code.find(end_m)

if s_idx == -1 or e_idx == -1:
    print("Ошибка поиска маркеров")
    exit(1)

new_api = '''@app.route("/api/cameras")
def api_cameras():
    if cv2 is None:
        return jsonify({"ok": False, "cameras": []})
    cams = []
    for path in sorted(glob.glob("/dev/video*"), key=lambda x: int(x.replace("/dev/video", "")) if x.replace("/dev/video", "").isdigit() else 999):
        dev = path.split("/")[-1]
        sys_dir = f"/sys/class/video4linux/{dev}"
        n_file = f"{sys_dir}/name"
        i_file = f"{sys_dir}/index"
        dev_link = f"{sys_dir}/device"
        try:
            # Берем только устройства, подключенные по шине USB
            real_dev = os.path.realpath(dev_link) if os.path.exists(dev_link) else ""
            if "/usb" not in real_dev:
                continue
            # Берем только основной видеопоток (index 0), отсекая метаданные (index 1)
            if os.path.exists(i_file):
                with open(i_file, "r") as f:
                    if f.read().strip() != "0":
                        continue
            with open(n_file, "r", errors="ignore") as f:
                name = f.read().strip()
            cams.append({"device": path, "label": f"{path} — {name}"})
        except Exception:
            continue
    return jsonify({"ok": True, "cameras": cams})

'''

code = code[:s_idx] + new_api + code[e_idx:]

with open("/home/orangepi/grbl-sender/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("Фильтр USB-камер обновлен!")
