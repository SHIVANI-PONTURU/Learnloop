"""Launch the LearnLoop studio web UI.

    conda activate learnloop
    pip install -e ".[web]"          # one-time: FastAPI + uvicorn
    python scripts/web.py            # then open http://127.0.0.1:8000

Flags:
    --host 0.0.0.0   bind address (default 127.0.0.1, local only)
    --port 8000      port
    --reload         auto-reload on code change (dev)

The studio runs **live** and **free-form**: write your own Python in the Code & Run
panel or just ask a question. Turns use the real Bedrock provider (AWS creds resolved
from your .env / the AWS chain); running code needs the Docker sandbox (Docker Desktop
running), or set LEARNLOOP_SANDBOX=subprocess for the unsafe local runner.
"""
from __future__ import annotations

import argparse
import webbrowser


def main() -> int:
    ap = argparse.ArgumentParser(description="LearnLoop studio web UI")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--reload", action="store_true")
    ap.add_argument("--no-open", action="store_true", help="don't open a browser tab")
    args = ap.parse_args()

    try:
        import uvicorn
    except ImportError:
        print('uvicorn is not installed. Run:  pip install -e ".[web]"')
        return 1

    url = f"http://{args.host if args.host != '0.0.0.0' else '127.0.0.1'}:{args.port}"
    print(f"LearnLoop studio → {url}  (Ctrl+C to stop)")
    if not args.no_open and not args.reload:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    uvicorn.run("learnloop.web.app:app", host=args.host, port=args.port, reload=args.reload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
