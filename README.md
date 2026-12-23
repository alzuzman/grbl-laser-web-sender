# GRBL Laser Web & Desktop Sender

🌐 **Language:** **English** | [🇷🇺 Русская версия](README.ru.md)

Lightweight, self-hosted web and desktop G-code sender for **GRBL 1.1** laser engravers and CNC machines. Built with Python (Flask) and HTML5 Canvas — designed to run headlessly on single-board computers (Orange Pi, Raspberry Pi) as well as standalone desktop apps on **Windows** and **Linux**.

---

## Key Features

* **Character-Counting G-code Streaming (120-byte buffer)** — keeps the GRBL motion planner continuously filled for smooth, stutter-free engraving without pauses between segments.
* **Built-in PNG / JPG / BMP / SVG to G-code Converter** — browser-based image rasterizer supporting 1-bit threshold mode (ideal for PCB etching/ablation) and grayscale dynamic power (`M4`), with high-resolution SVG upscaling (2400 px).
* **Automatic DPI Dimension Scaling** — calculates exact physical dimensions in millimeters (`600`, `300`, `1200`, `96` DPI).
* **PCB & Template Preparation Tools** — one-click color inversion, horizontal mirroring (`Mirror X` for bottom PCB layers), 4-sided border cropping (mixed black/white/transparent margins), and configurable lead-in/lead-out `Overscan` (mm).
* **2D Trajectory & Live Progress Canvas Preview** — real-time orange highlighting of already engraved paths, red laser head crosshair, bounding box calculation, and optional rapid travel (`G0`) visualization.
* **Configurable Frame Outline (`Frame`)** — traces the exact bounding rectangle of your job at adjustable low laser power (`0.1% – 50%`) to verify workpiece alignment.
* **Manual Jog Controls & Laser Focus Test** — directional `X/Y` jogging (`0.1 / 1 / 10 / 50` mm steps), live `WPos` / `MPos` coordinates, "Zero Here" (`G10 L20 P1`), and a 1% laser focus test button with 4-second auto-shutoff.
* **Flexible Work Origin (`G54`)** — set work zero via exact `X/Y` millimeter offsets (persisted in browser storage) or at current spindle/laser position.
* **Live Pause & Soft Stop** — instant `Feed Hold (!)` and `Cycle Start (~)` with timer freeze, plus two-stage smooth deceleration on job cancellation.
* **Resume from Line (`Start from line`)** — safely resume interrupted jobs from any G-code line with automatic coordinate/feed restoration and auto-fill after stop.
* **Real-Time Feed & Laser Power Overrides** — adjust feed rate and laser power in `±10%` steps or reset to `100%` on the fly during engraving.
* **Built-in 2D Vector Editor & Spoilboard Grid Generator** — draw and drag lines, rectangles, circles, punch points, and vector text with grid snapping, multi-pass cutting, and a one-click spoilboard coordinate grid generator with millimeter axis labels.
* **USB Webcam MJPEG Live Stream** — real-time camera view with automatic filtering of virtual SoC/V4L2 devices and `180°` image rotation.
* **Server-Side File Library** — automatically saves executed and generated `.gcode` files on the host for one-click reuse.
* **Manual GRBL Console & Diagnostics** — send raw G-code and firmware commands (`$$`, `$#`, `$32=1`) with command history (`↑` / `↓`), multi-line response parsing, and human-readable `ALARM` / `error` decoding.
* **Audio & Desktop Notifications** — synthesized Web Audio completion/alarm chimes and browser Desktop Notifications.
* **Cross-Platform Desktop Builds** — automated GitHub Actions CI builds standalone binaries for **Windows (`.exe`)** and **Linux (`AppImage` for `x86_64` and `aarch64`)** via `pywebview`.

---

## Quick Start

### 1. Prebuilt Desktop Apps (Windows & Linux)
Download the latest release from the **[Releases](https://github.com/alzuzman/grbl-laser-web-sender/releases)** page:
* **Windows:** run `GRBL-Laser-Sender.exe`
* **Linux (`x86_64` / `aarch64`):** `chmod +x GRBL-Laser-Sender-*.AppImage && ./GRBL-Laser-Sender-*.AppImage`

### 2. Running as a Web Server (Orange Pi / Raspberry Pi / Linux)
```bash
git clone https://github.com
cd grbl-laser-web-sender
pip install -r requirements.txt
python3 app.py
```
Open `http://<device-ip>:5000` in any browser on your local network.

---

## License
MIT License
