import re

with open("/home/orangepi/grbl-sender/app.py", "r", encoding="utf-8") as f:
    code = f.read()

target = '''    raw = file.read().decode(errors="ignore").splitlines()
    clean = [l.split(";")[0].strip() for l in raw if l.split(";")[0].strip()]

    if not clean:
        return jsonify({"ok": False, "msg": "Нет команд G-code"}), 400

    t = threading.Thread(target=stream_gcode_worker, args=(port, baud, clean), daemon=True)'''

replacement = '''    try:
        start_line = int(request.form.get("start_line") or 1)
    except ValueError:
        start_line = 1

    raw = file.read().decode(errors="ignore").splitlines()
    clean = [l.split(";")[0].strip() for l in raw if l.split(";")[0].strip()]

    if not clean:
        return jsonify({"ok": False, "msg": "Нет команд G-code"}), 400

    if start_line > 1:
        if start_line > len(clean):
            return jsonify({"ok": False, "msg": f"В файле всего {len(clean)} рабочих строк"}), 400

        # Восстанавливаем последние координаты X, Y и подачу F до выбранной строки
        last_x, last_y, last_f = 0.0, 0.0, 1500
        for prev_cmd in clean[:start_line - 1]:
            xm = re.search(r"X([-0-9.]+)", prev_cmd, re.I)
            ym = re.search(r"Y([-0-9.]+)", prev_cmd, re.I)
            fm = re.search(r"F([0-9.]+)", prev_cmd, re.I)
            if xm:
                last_x = float(xm.group(1))
            if ym:
                last_y = float(ym.group(1))
            if fm:
                last_f = float(fm.group(1))

        header = [
            "G21",
            "G90",
            "G54",
            "M4 S0",
            f"G0 X{last_x:.3f} Y{last_y:.3f}",
            f"F{int(last_f)}"
        ]
        clean = header + clean[start_line - 1:]
        add_log(f"Продолжение со строки {start_line} (подвод в X{last_x:.2f} Y{last_y:.2f})")

    t = threading.Thread(target=stream_gcode_worker, args=(port, baud, clean), daemon=True)'''

if "start_line" not in code:
    if target not in code:
        print("Ошибка: не найден блок api_start в app.py")
        exit(1)
    code = code.replace(target, replacement, 1)
    with open("/home/orangepi/grbl-sender/app.py", "w", encoding="utf-8") as f:
        f.write(code)
    print("Поддержка продолжения со строки добавлена в app.py!")
else:
    print("Уже добавлено в app.py")
