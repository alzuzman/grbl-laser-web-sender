import glob
import os
import time
import threading
import serial
import serial.tools.list_ports
from flask import Flask, request, jsonify, render_template, Response
from werkzeug.utils import secure_filename
try:
    import cv2
except ImportError:
    cv2 = None

import sys
if getattr(sys, "frozen", False):
    BASE_DIR = sys._MEIPASS
    if os.environ.get("APPIMAGE") or "/tmp/.mount_" in sys.executable:
        DATA_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", "grbl-laser-sender")
    else:
        DATA_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = BASE_DIR

app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"), static_folder=os.path.join(BASE_DIR, "static"))
LIBRARY_DIR = os.path.join(DATA_DIR, "library")
os.makedirs(LIBRARY_DIR, exist_ok=True)

GRBL_CODES = {
    "ALARM:1": "Сработал концевик (Hard limit)",
    "ALARM:2": "Выход за пределы поля (Soft limit)",
    "ALARM:3": "Сброс во время движения (Abort)",
    "ALARM:8": "Ошибка парковки (Homing fail)",
    "ALARM:9": "Ошибка парковки (Концевик не найден)",
    "error:1": "Неверный формат команды G-code",
    "error:2": "Неверный числовой формат",
    "error:3": "Неизвестная команда $ GRBL",
    "error:8": "Доступно только в режиме простоя (Idle)",
    "error:9": "Заблокировано тревогой — нажмите Unlock ($X)",
    "error:20": "Неподдерживаемая команда G-code",
    "error:22": "Не задана скорость подачи (Feed rate)",
    "error:24": "Две команды одной группы в строке"
}

state = {
    "running": False,
    "paused": False,
    "paused_at": None,
    "paused_total": 0.0,
    "busy": False,
    "stop_requested": False,
    "connected": False,
    "device_state": "Не проверено",
    "wpos": "0.00, 0.00",
    "mpos": "0.00, 0.00",
    "wco": [0.0, 0.0],
    "feed_ov": 100,
    "spindle_ov": 100,
    "port_error": "",
    "progress": 0.0,
    "current_line": 0,
    "total_lines": 0,
    "start_time": None,
    "elapsed_sec": 0,
    "eta_sec": None,
    "logs": [],
    "grbl_errors": [],
    "ser": None
}
lock = threading.Lock()


def explain_grbl_code(raw_line):
    for code, desc in GRBL_CODES.items():
        if raw_line.startswith(code):
            return f"{raw_line} — {desc}"
    return raw_line


def add_log(msg):
    ts = time.strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    with lock:
        state["logs"].append(entry)
        if len(state["logs"]) > 300:
            state["logs"].pop(0)
    print(entry, flush=True)


def add_grbl_error(raw_msg, context=""):
    ts = time.strftime("%H:%M:%S")
    explained = explain_grbl_code(raw_msg)
    prefix = f"[{ts}] ({context}) " if context else f"[{ts}] "
    entry = prefix + explained
    with lock:
        state["grbl_errors"].append(entry)
        if len(state["grbl_errors"]) > 100:
            state["grbl_errors"].pop(0)
    add_log(f"!!! ОШИБКА GRBL: {explained}")


def format_duration(seconds):
    if seconds is None or seconds < 0:
        return "--:--:--"
    sec = int(seconds)
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


def parse_status_line(reply):
    if "<" not in reply or "|" not in reply:
        return
    inner = reply.split("<")[1].split(">")[0]
    parts = inner.split("|")
    raw_st = parts[0]
    state_map = {
        "Idle": "Готов (Idle)",
        "Run": "В работе (Run)",
        "Hold": "Пауза (Hold)",
        "Home": "Парковка (Home)",
        "Alarm": "Тревога (Alarm)",
        "Door": "Открыта дверца (Door)",
        "Jog": "Переезд (Jog)"
    }
    dev_state = state_map.get(raw_st.split(":")[0], raw_st)
    with lock:
        state["device_state"] = dev_state
        for p in parts[1:]:
            if p.startswith("WCO:"):
                coords = [float(v) for v in p[4:].split(",")[:2]]
                state["wco"] = coords
            elif p.startswith("MPos:"):
                coords = [float(v) for v in p[5:].split(",")[:2]]
                state["mpos"] = f"{coords[0]:.2f}, {coords[1]:.2f}"
                wx = coords[0] - state["wco"][0]
                wy = coords[1] - state["wco"][1]
                state["wpos"] = f"{wx:.2f}, {wy:.2f}"
            elif p.startswith("WPos:"):
                coords = [float(v) for v in p[5:].split(",")[:2]]
                state["wpos"] = f"{coords[0]:.2f}, {coords[1]:.2f}"
            elif p.startswith("Ov:"):
                ovs = [int(v) for v in p[3:].split(",")[:3]]
                if len(ovs) >= 3:
                    state["feed_ov"] = ovs[0]
                    state["spindle_ov"] = ovs[2]


def open_serial_no_reset(port, baud=115200):
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = int(baud)
    ser.timeout = 2
    ser.dtr = False
    ser.rts = False
    ser.open()
    time.sleep(0.1)
    ser.reset_input_buffer()
    return ser


def send_single_command(port, baud, cmd):
    with lock:
        if state["running"] or state["busy"]:
            return False, "Станок сейчас занят"
        state["busy"] = True
    try:
        cmd_clean = cmd.strip()
        add_log(f">>> {cmd_clean}")
        ser = open_serial_no_reset(port, baud)
        ser.write((cmd_clean + "\n").encode())
        responses = []
        deadline = time.time() + (30 if cmd_clean == "$H" else 4)
        last_rx = time.time()

        while time.time() < deadline:
            if ser.in_waiting:
                line = ser.readline().decode(errors="ignore").strip()
                if line:
                    last_rx = time.time()
                    responses.append(line)
                    add_log(f"<<< {line}")
                    if line.startswith(("error", "ALARM")):
                        add_grbl_error(line, f"Команда {cmd_clean}")
                        with lock:
                            state["device_state"] = line.split(":")[0]
                        break
                    if line == "ok":
                        with lock:
                            state["connected"] = True
                            state["port_error"] = ""
                        break
            else:
                # Если ответ уже пошел и пауза превысила 0.35 сек — завершаем чтение
                if responses and (time.time() - last_rx) > 0.35:
                    break
                time.sleep(0.03)

        ser.write(b"?")
        time.sleep(0.1)
        while ser.in_waiting:
            parse_status_line(ser.readline().decode(errors="ignore"))
        ser.close()
        return True, " | ".join(responses) if responses else "OK"
    except Exception as e:
        with lock:
            state["connected"] = False
            state["device_state"] = "Ошибка порта"
            state["port_error"] = str(e)
        add_log(f"ОШИБКА ПОРТА: {e}")
        return False, str(e)
    finally:
        with lock:
            state["busy"] = False

def stream_gcode_worker(port, baud, lines):
    now = time.time()
    with lock:
        state["running"] = True
        state["paused"] = False
        state["paused_at"] = None
        state["paused_total"] = 0.0
        state["stop_requested"] = False
        state["progress"] = 0.0
        state["current_line"] = 0
        state["total_lines"] = len(lines)
        state["start_time"] = now
        state["elapsed_sec"] = 0
        state["eta_sec"] = None
        state["device_state"] = "В работе (Run)"

    ser = None
    try:
        add_log(f"Подключение к {port} ({baud} baud)...")
        ser = open_serial_no_reset(port, baud)
        with lock:
            state["ser"] = ser
            state["connected"] = True
            state["port_error"] = ""
            state["start_time"] = time.time()

        add_log(f"Потоковый запуск. Всего строк: {len(lines)}")
        RX_BUFFER_SIZE = 120
        sent_idx = 0
        ack_idx = 0
        line_lengths = []
        total = len(lines)

        last_rt_poll = time.time()
        while ack_idx < total:
            with lock:
                if state["stop_requested"]:
                    break

            if time.time() - last_rt_poll > 0.7:
                ser.write(b"?")
                last_rt_poll = time.time()

            while sent_idx < total and (sum(line_lengths) + len(lines[sent_idx]) + 1) <= RX_BUFFER_SIZE:
                cmd = lines[sent_idx] + "\n"
                ser.write(cmd.encode())
                line_lengths.append(len(cmd))
                sent_idx += 1

            if ser.in_waiting or sum(line_lengths) > 0:
                resp = ser.readline().decode(errors="ignore").strip()
                if not resp:
                    continue
                if resp == "ok":
                    if line_lengths:
                        line_lengths.pop(0)
                    ack_idx += 1
                    curr = time.time()
                    with lock:
                        state["current_line"] = ack_idx
                        state["progress"] = round((ack_idx / total) * 100, 1)
                        elapsed = curr - state["start_time"] - state["paused_total"]
                        state["elapsed_sec"] = elapsed
                        if ack_idx >= 20 and elapsed > 0:
                            rate = ack_idx / elapsed
                            rem = total - ack_idx
                            state["eta_sec"] = rem / rate if rate > 0 else None
                    if ack_idx % 500 == 0 or ack_idx == total:
                        eta_str = format_duration(state["eta_sec"])
                        p = state["progress"]
                        add_log(f"Прогресс: {ack_idx}/{total} ({p}%) | Осталось: {eta_str}")
                elif resp.startswith(("error", "ALARM")):
                    err_line = lines[ack_idx] if ack_idx < total else ""
                    add_grbl_error(resp, f"Строка {ack_idx + 1}: {err_line}")
                    with lock:
                        state["stop_requested"] = True
                        state["device_state"] = resp.split(":")[0]
                    break
                elif resp.startswith("<"):
                    parse_status_line(resp)
                else:
                    add_log(f"GRBL: {resp}")

        if not state["stop_requested"]:
            with lock:
                state["eta_sec"] = 0
                state["device_state"] = "Готов (Idle)"
            add_log("Задание успешно завершено!")

    except Exception as e:
        with lock:
            if not state["stop_requested"]:
                state["connected"] = False
                state["device_state"] = "Обрыв связи"
                state["port_error"] = str(e)
                add_grbl_error(f"Сбой связи: {e}")
    finally:
        if ser and ser.is_open:
            try:
                ser.write(b"M5\n")
                ser.close()
            except Exception:
                pass
        with lock:
            state["running"] = False
            state["paused"] = False
            state["paused_at"] = None
            state["ser"] = None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/ports")
def api_ports():
    ports = [p.device for p in serial.tools.list_ports.comports()]
    return jsonify({"ports": ports})


@app.route("/api/check_port", methods=["POST"])
def api_check_port():
    with lock:
        if state["running"] or state["busy"]:
            return jsonify({"ok": True})
    data = request.get_json(silent=True) or {}
    port = data.get("port")
    baud = data.get("baud", 115200)
    if not port:
        with lock:
            state["connected"] = False
            state["device_state"] = "Порт не выбран"
            state["port_error"] = ""
        return jsonify({"ok": False})
    try:
        s = open_serial_no_reset(port, baud)
        s.write(b"?")
        time.sleep(0.15)
        while s.in_waiting:
            parse_status_line(s.readline().decode(errors="ignore"))
        s.close()
        with lock:
            state["connected"] = True
            state["port_error"] = ""
        return jsonify({"ok": True})
    except Exception as e:
        with lock:
            state["connected"] = False
            state["device_state"] = "Нет связи"
            state["port_error"] = str(e)
        return jsonify({"ok": False})


@app.route("/api/clear_errors", methods=["POST"])
def api_clear_errors():
    with lock:
        state["grbl_errors"].clear()
    return jsonify({"ok": True})


@app.route("/api/status")
def api_status():
    with lock:
        if state["running"] and state["start_time"]:
            extra_pause = (time.time() - state["paused_at"]) if (state["paused"] and state["paused_at"]) else 0.0
            elapsed = max(0.0, time.time() - state["start_time"] - state["paused_total"] - extra_pause)
        else:
            elapsed = state["elapsed_sec"]
        return jsonify({
            "running": state["running"],
            "paused": state["paused"],
            "connected": state["connected"],
            "device_state": state["device_state"],
            "wpos": state["wpos"],
            "mpos": state["mpos"],
            "feed_ov": state["feed_ov"],
            "spindle_ov": state["spindle_ov"],
            "port_error": state["port_error"],
            "progress": state["progress"],
            "current_line": state["current_line"],
            "total_lines": state["total_lines"],
            "elapsed": format_duration(elapsed),
            "eta": format_duration(state["eta_sec"]),
            "logs": state["logs"],
            "grbl_errors": state["grbl_errors"]
        })


@app.route("/api/command", methods=["POST"])
def api_command():
    data = request.get_json(silent=True) or {}
    port = data.get("port")
    baud = data.get("baud", 115200)
    cmd = data.get("cmd")
    if not port:
        return jsonify({"ok": False, "msg": "Выберите COM-порт"}), 400
    ok, msg = send_single_command(port, baud, cmd)
    return jsonify({"ok": ok, "msg": msg})


@app.route("/api/start", methods=["POST"])
def api_start():
    with lock:
        if state["running"]:
            return jsonify({"ok": False, "msg": "Задание уже выполняется"}), 400
    port = request.form.get("port")
    baud = request.form.get("baud", 115200)
    file = request.files.get("file")
    if not port:
        return jsonify({"ok": False, "msg": "Выберите COM-порт"}), 400
    if not file:
        return jsonify({"ok": False, "msg": "Файл не загружен"}), 400
    raw_bytes = file.read()
    fname = secure_filename(file.filename or "")
    if fname and fname != "frame_outline.gcode":
        try:
            with open(os.path.join(LIBRARY_DIR, fname), "wb") as lf:
                lf.write(raw_bytes)
        except Exception as e:
            add_log(f"Не удалось сохранить в библиотеку: {e}")

    raw = raw_bytes.decode(errors="ignore").splitlines()
    clean = [l.split(";")[0].strip() for l in raw if l.split(";")[0].strip()]
    if not clean:
        return jsonify({"ok": False, "msg": "Нет команд G-code"}), 400
    t = threading.Thread(target=stream_gcode_worker, args=(port, baud, clean), daemon=True)
    t.start()
    return jsonify({"ok": True, "msg": f"Запущено строк: {len(clean)}"})


@app.route("/api/pause", methods=["POST"])
def api_pause():
    with lock:
        if not state["running"] or not state["ser"] or not state["ser"].is_open:
            return jsonify({"ok": False, "msg": "Нет активного задания"}), 400

        if not state["paused"]:
            try:
                state["ser"].write(b"!")
                state["paused"] = True
                state["paused_at"] = time.time()
                state["device_state"] = "Пауза (Hold)"
                add_log("⏸ Пауза (Feed Hold '!'). Лазер погашен.")
                return jsonify({"ok": True, "paused": True})
            except Exception as e:
                return jsonify({"ok": False, "msg": str(e)}), 500
        else:
            try:
                state["ser"].write(b"~")
                if state["paused_at"]:
                    state["paused_total"] += (time.time() - state["paused_at"])
                state["paused"] = False
                state["paused_at"] = None
                state["device_state"] = "В работе (Run)"
                add_log("▶ Возобновление работы (Cycle Start '~').")
                return jsonify({"ok": True, "paused": False})
            except Exception as e:
                return jsonify({"ok": False, "msg": str(e)}), 500

@app.route("/api/override", methods=["POST"])
def api_override():
    data = request.get_json(silent=True) or {}
    action = data.get("action")
    ov_bytes = {
        "feed_reset": b"\x90",
        "feed_plus": b"\x91",
        "feed_minus": b"\x92",
        "laser_reset": b"\x98",
        "laser_plus": b"\x99",
        "laser_minus": b"\x9a"
    }
    raw_b = ov_bytes.get(action)
    if not raw_b:
        return jsonify({"ok": False, "msg": "Неизвестная команда"}), 400

    with lock:
        if not state["running"] or not state["ser"] or not state["ser"].is_open:
            return jsonify({"ok": False, "msg": "Регулировка доступна только во время гравировки"}), 400
        try:
            state["ser"].write(raw_b)
            state["ser"].write(b"?")
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"ok": False, "msg": str(e)}), 500

@app.route("/api/estop", methods=["POST"])
def api_estop():
    data = request.get_json(silent=True) or {}
    port = data.get("port")
    baud = data.get("baud", 115200)
    with lock:
        state["stop_requested"] = True
        state["running"] = False
        state["progress"] = 0.0
        state["current_line"] = 0
        state["total_lines"] = 0
        state["start_time"] = None
        state["elapsed_sec"] = 0
        state["eta_sec"] = None
        state["device_state"] = "Остановлено"
        active_ser = state["ser"]
        state["ser"] = None
    if active_ser:
        try:
            if active_ser.is_open:
                active_ser.write(b"!")
                active_ser.write(b"M5\n")
                time.sleep(0.4)
                active_ser.write(b"\x18")
                time.sleep(0.1)
                active_ser.write(b"$X\n")
                active_ser.close()
            add_log("Задание плавно остановлено и отменено.")
            return jsonify({"ok": True})
        except Exception:
            return jsonify({"ok": True})
    if port:
        try:
            s = open_serial_no_reset(port, baud)
            s.write(b"!")
            s.write(b"M5\n")
            time.sleep(0.4)
            s.write(b"\x18")
            time.sleep(0.1)
            s.write(b"$X\n")
            s.close()
            add_log(f"Сброс на {port}")
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"ok": False, "msg": str(e)}), 500
    return jsonify({"ok": True})


@app.route("/editor")
def editor_page():
    return render_template("editor.html")

@app.route("/api/save_generated", methods=["POST"])
def api_save_generated():
    data = request.get_json(silent=True) or {}
    name = secure_filename(data.get("name") or "vector_drawing.gcode")
    if not name.endswith(".gcode"):
        name += ".gcode"
    content = data.get("content", "")
    if not content.strip():
        return jsonify({"ok": False, "msg": "Пустой G-code"}), 400
    full = os.path.join(LIBRARY_DIR, name)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    return jsonify({"ok": True, "name": name})

@app.route("/api/library", methods=["GET"])
def api_library_list():
    files = []
    for name in os.listdir(LIBRARY_DIR):
        full = os.path.join(LIBRARY_DIR, name)
        if os.path.isfile(full):
            st = os.stat(full)
            files.append({
                "name": name,
                "size_kb": round(st.st_size / 1024, 1),
                "mtime": st.st_mtime
            })
    files.sort(key=lambda x: x["mtime"], reverse=True)
    return jsonify({"ok": True, "files": files})

@app.route("/api/library/<path:filename>", methods=["GET", "DELETE"])
def api_library_item(filename):
    safe_name = secure_filename(filename)
    full = os.path.join(LIBRARY_DIR, safe_name)
    if not os.path.isfile(full):
        return jsonify({"ok": False, "msg": "Файл не найден"}), 404
    if request.method == "DELETE":
        os.remove(full)
        return jsonify({"ok": True})
    with open(full, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    return jsonify({"ok": True, "name": safe_name, "content": content})

@app.route("/api/cameras")
def api_cameras():
    if cv2 is None:
        return jsonify({"ok": False, "cameras": []})
    cams = []
    if os.name == "nt":
        for idx in range(5):
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
            if cap.isOpened():
                cams.append({"device": str(idx), "label": f"Camera #{idx}"})
                cap.release()
    else:
        skip = ("mvx", "ccic", "ain", "aout", "svivi", "v4l2", "isp", "codec")
        for path in sorted(glob.glob("/dev/video*")):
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
    if os.name == "nt":
        dev = int(device_path) if str(device_path).isdigit() else 0
        cap = cv2.VideoCapture(dev, cv2.CAP_DSHOW)
    else:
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
            yield (b"--frame\r\n"
                   b"Content-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n")
            time.sleep(0.06)
    finally:
        cap.release()

@app.route("/video_feed")
def video_feed():
    dev = request.args.get("dev", "/dev/video20")
    return Response(generate_mjpeg(dev), mimetype="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
