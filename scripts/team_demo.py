"""Run the three presenters against one disposable database, with isolated cookies."""
import argparse
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile

from customer_demo import PROJECT, configure


def serve(database, port):
    sys.path.insert(0, str(PROJECT))
    os.environ["DJANGO_SETTINGS_MODULE"] = "kitlabproj.settings"
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = database
    # Browser cookies normally ignore ports. Give each role its own cookie names.
    settings.SESSION_COOKIE_NAME = f"kitlab_team_session_{port}"
    settings.CSRF_COOKIE_NAME = f"kitlab_team_csrf_{port}"
    # Optional rehearsal overrides stay beside this disposable database only.
    runtime_path = Path(database).parent / "demo-runtime.json"
    if runtime_path.exists():
        from datetime import datetime, timedelta
        from time import time
        from django.utils import timezone
        runtime = json.loads(runtime_path.read_text())
        if runtime.get("clock_start"):
            anchor = datetime.fromisoformat(runtime["clock_start"])
            if anchor.tzinfo is None:
                raise ValueError("Demo clock_start must include its timezone.")
            # Use the config creation time so server restarts keep the demo clock
            # advancing, and every role observes the same rehearsal time.
            started = runtime_path.stat().st_mtime
            timezone.now = lambda: anchor + timedelta(seconds=time() - started)
    import django
    django.setup()
    from django.core.management import call_command
    call_command("runserver", f"127.0.0.1:{port}", use_reloader=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if args.serve:
        serve(args.serve, args.port)
        return
    ports = [8012, 8015, 8018]
    for port in ports:
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
            except OSError:
                parser.error(f"Port {port} is busy. Stop its old demo before starting the shared demo.")
    folder = Path(tempfile.mkdtemp(prefix="kitlab-team-demo-"))
    configure(folder / "demo.sqlite3")
    from partner_demo import build_demo as build_partner, verify_demo as verify_partner
    from employee_demo import build_demo as build_employee, verify_demo as verify_employee
    employee = build_employee(folder)
    from django.contrib.auth import get_user_model
    partner = build_partner(password="password", employee=get_user_model().objects.get(username="employee_demo1"))
    checks = {"partner": verify_partner(partner, expanded_stock=True), "employee": verify_employee(employee)}
    from django.urls import reverse
    from django.utils import timezone
    from datetime import timedelta
    from inventory.models import Package
    from inventory.services import check_availability
    movie = Package.objects.get(title="Movie Night Kit")
    light = movie.addons.get(name="Ambient light set")
    for offset in range(50, 90):
        start = timezone.localdate() + timedelta(days=offset)
        end = start + timedelta(days=2)
        if check_availability(movie, start, end, addons=[light])["available"]:
            break
    else:
        raise RuntimeError("No available dates for the live customer quote")
    manifest = {"folder": str(folder), "database": str(folder / "demo.sqlite3"),
        "prepared_on": timezone.localdate().isoformat(), "shared_database": True,
        "password": "password", "customer": {"username": "customer_demo1",
            "base_url": "http://127.0.0.1:8012", "quote_start": str(start), "quote_end": str(end),
            "quote_url": reverse("package_detail", args=[movie.pk]) + f"?start={start}&end={end}&addon={light.pk}",
            "expected_quote": "150.00"},
        "partner": partner, "employee": employee, "checks": checks,
        "ports": {"customer": 8012, "partner": 8015, "employee": 8018}}
    path = folder / "team-manifest.json"
    path.write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2), flush=True)
    print(f"\nShared demo manifest: {path}\nRefresh other ports after changes. Ctrl-C stops all three.", flush=True)
    if args.prepare_only:
        return
    children = []
    def stop(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        for port in ports:
            children.append(subprocess.Popen([sys.executable, str(Path(__file__).resolve()),
                "--serve", str(folder / "demo.sqlite3"), "--port", str(port)]))
        while True:
            for child in children:
                if child.poll() is not None:
                    raise RuntimeError("A demo server stopped; stopping the other servers too.")
            # A short interruptible wait keeps this process responsive to Ctrl-C.
            import time
            time.sleep(0.5)
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            child.wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nShared demo stopped.")
