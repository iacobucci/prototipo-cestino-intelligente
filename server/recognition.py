"""Local photo and camera interface for the offline RF-DETR prototype."""
import json
import logging
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from threading import Lock
from time import perf_counter
from urllib.parse import urlsplit


MAX_BYTES = 3 * 1024 * 1024
MAX_PIXELS = 8_000_000
logger = logging.getLogger(__name__)


def serve(project_root, port, model_path=None):
    static_dir = project_root / "web" / "recognition"
    cache_dir = project_root / "training/data/raw/edge-bench"
    if model_path is None:
        model_path = cache_dir / "adapted.onnx"
    if not model_path.is_file():
        raise FileNotFoundError(f"Modello assente: {model_path}. Consulta training/edge_benchmark/README.md.")
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
        from training.edge_benchmark.run import predictor
    except ImportError as error:
        raise RuntimeError("Installa Pillow, NumPy e onnxruntime nell'ambiente Python.") from error

    predict = predictor("adapted", model_path=model_path)
    inference_lock = Lock()
    sample = cache_dir / "images/taco-794.png"
    if not sample.is_file():
        sample = project_root / "validation_set/plastic.jpg"

    class RecognitionHandler(SimpleHTTPRequestHandler):
        def send_json(self, status, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if urlsplit(self.path).path == "/sample":
                if not sample.is_file():
                    self.send_json(404, {"error": "Immagine di esempio non disponibile."})
                    return
                body = sample.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", self.guess_type(str(sample)))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def do_POST(self):
            if urlsplit(self.path).path != "/api/recognize":
                self.send_json(404, {"error": "Endpoint non trovato."})
                return
            if self.headers.get_content_type() not in ("image/jpeg", "image/png", "image/webp"):
                self.send_json(415, {"error": "Usa un'immagine JPEG, PNG o WebP."})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                size = 0
            if size <= 0 or size > MAX_BYTES:
                self.send_json(413, {"error": "Carica un'immagine di massimo 3 MiB."})
                return
            self.connection.settimeout(10)
            try:
                payload = self.rfile.read(size)
            except TimeoutError:
                self.send_json(408, {"error": "Tempo scaduto durante la lettura dell'immagine."})
                return
            if len(payload) != size:
                self.send_json(400, {"error": "Immagine incompleta."})
                return
            if not inference_lock.acquire(blocking=False):
                self.send_json(503, {"error": "Analisi già in corso. Riprova tra un istante."})
                return
            try:
                start = perf_counter()
                with Image.open(BytesIO(payload), formats=("JPEG", "PNG", "WEBP")) as image:
                    if image.width * image.height > MAX_PIXELS:
                        self.send_json(413, {"error": "L'immagine supera gli 8 megapixel."})
                        return
                    rgb = ImageOps.exif_transpose(image).convert("RGB")
                detections = predict(rgb)
            except Image.DecompressionBombError:
                self.send_json(413, {"error": "L'immagine supera gli 8 megapixel."})
                return
            except (UnidentifiedImageError, OSError, ValueError):
                self.send_json(400, {"error": "Impossibile leggere l'immagine."})
                return
            except Exception:
                logger.exception("Errore di inferenza")
                self.send_json(500, {"error": "L'analisi dell'immagine è fallita."})
                return
            finally:
                inference_lock.release()
            self.send_json(200, {"detections": detections, "elapsed_ms": round(1000 * (perf_counter() - start))})

        def log_message(self, fmt, *args):
            if self.path != "/api/recognize":
                super().log_message(fmt, *args)

    handler = partial(RecognitionHandler, directory=static_dir)
    with ThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(f"Riconoscimento offline attivo su http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
