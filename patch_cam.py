with open("/home/orangepi/grbl-sender/app.py", "r", encoding="utf-8") as f:
    code = f.read()

idx = code.find('@app.route("/api/cameras")')
if idx == -1:
    print("Не найден /api/cameras")
    exit(1)

tail = '''@app.route("/api/cameras")
def api_cameras():
    if cv2 is None:
        return jsonify({"ok": False, "cameras": []})
    cams = []
    skip = ("mvx", "ccic", "ain", "aout", "svivi", "v4l2", "isp", "codec")
    devs = sorted(glob.glob("/dev/video*"))
    for path in devs:
        dev = path.split("/")[-1]
        nf = f"/sys/class/video4linux/{dev}/name"
        idxf = f"/sys/class/video4linux/{dev}/index"
        try:
            with open(nf, "r", errors="ignore") as f:
                name = f.read().strip()
            if name.lower().startswith(skip):
                continue
            if os.path.exists(idxf):
                with open(idxf, "r") as f:
                    if f.read().strip() != "0":
                        continue
            cams.append({"device": path, "label": f"{path} — {name}"})
        except Exception:
            continue
    return jsonify({"ok": True, "cameras": cams})

def generate_mjpeg(device_path):
    if cv2 is None:
        return
    cap = cv2.VideoCapture(device_path, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 15)
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.1)
                continue
            ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
            if not ret:
                continue
            yield (b"--frame\\r\\n"
                   b"Content-Type: image/jpeg\\r\\n\\r\\n" + buf.tobytes() + b"\\r\\n")
            time.sleep(0.06)
    finally:
        cap.release()

@app.route("/video_feed")
def video_feed():
    dev = request.args.get("dev", "/dev/video20")
    return Response(generate_mjpeg(dev), mimetype="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
'''

code = code[:idx] + tail
with open("/home/orangepi/grbl-sender/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK")
