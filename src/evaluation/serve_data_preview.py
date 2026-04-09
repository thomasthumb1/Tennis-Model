import argparse
import http.server
import socketserver
import sys
from pathlib import Path

from build_data_preview import OUTPUT_PATH, main as build_preview


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SERVE_DIR = PROJECT_ROOT / "outputs" / "figures"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build and serve the ATP history preview on a local URL."
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    build_preview()
    SERVE_DIR.mkdir(parents=True, exist_ok=True)

    handler = http.server.SimpleHTTPRequestHandler

    try:
        with socketserver.TCPServer(
            (args.host, args.port),
            lambda *a, **kw: handler(*a, directory=str(SERVE_DIR), **kw),
        ) as httpd:
            preview_name = OUTPUT_PATH.name
            print(f"Serving preview at http://{args.host}:{args.port}/{preview_name}")
            print("Press Ctrl+C to stop the server.")
            httpd.serve_forever()
    except OSError as exc:
        print(f"Could not start server on {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nServer stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
