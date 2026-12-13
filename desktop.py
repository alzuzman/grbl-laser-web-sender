import socket
import threading
import webview
from app import app

def get_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

def start_server(port):
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

if __name__ == "__main__":
    port = get_free_port()
    t = threading.Thread(target=start_server, args=(port,), daemon=True)
    t.start()

    webview.create_window(
        title="GRBL Laser Sender",
        url=f"http://127.0.0.1:{port}",
        width=1360,
        height=920,
        min_size=(960, 700)
    )
    webview.start()
