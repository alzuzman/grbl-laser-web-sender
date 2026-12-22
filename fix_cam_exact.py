with open("/home/orangepi/grbl-sender/app.py", "r", encoding="utf-8") as f:
    code = f.read()

start_m = '@app.route("/api/cameras")'
end_m = "def generate_mjpeg(device_path):"
s_idx = code.find(start_m)
e_idx = code.find(end_m)

if s_idx == -1 or e_idx == -1:
    print("Ошибка поиска маркеров в app.py")
    exit(1)

new_api = '''@app.route("/api/cameras")
def api_cameras():
    if cv2 is None:
        return jsonify({"ok": False, "cameras": []})
    cams = []
    # Исключаем все системные медиа-устройства чипсета SpacemiT
    ignore_prefixes = ("mvx", "ccic", "ain", "aout", "svivi", "v4l2", "isp", "codec", "vpu")
    for path in sorted(glob.glob("/dev/video*"), key=lambda x: int(x.replace("/dev/video", "")) if x.replace("/dev/video", "").isdigit() else 999):
        dev = path.split("/")[-1]
        n_file = f"/sys/class/video4linux/{dev}/name"
        i_file = f"/sys/class/video4linux/{dev}/index"
        try:
            with open(n_file, "r", errors="ignore") as f:
                name = f.read().strip()
            if name.lower().startswith(ignore_prefixes):
                continue
            if os.path.exists(i_file):
                with open(i_file, "r") as f:
                    if f.read().strip() != "0":
                        continue
            cams.append({"device": path, "label": f"{path} — {name}"})
        except Exception:
            continue
    return jsonify({"ok": True, "cameras": cams})

'''

code = code[:s_idx] + new_api + code[e_idx:]
with open("/home/orangepi/grbl-sender/app.py", "w", encoding="utf-8") as f:
    f.write(code)

# Убираем заглушку /dev/video0 из HTML
with open("/home/orangepi/grbl-sender/templates/index.html", "r", encoding="utf-8") as f:
    html = f.read()

html = html.replace('<option value="/dev/video0">/dev/video0</option>', '<option value="">Поиск камер...</option>', 1)
with open("/home/orangepi/grbl-sender/templates/index.html", "w", encoding="utf-8") as f:
    f.write(html)

print("Список камер настроен строго под реальные устройства!")
