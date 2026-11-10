# choose a demo scenario without remembering its individual setup script
import argparse
from pathlib import Path
import subprocess
import sys


SCRIPTS = {"customer": "customer_demo.py", "partner": "partner_demo.py", "employee": "employee_demo.py"}


def main():
    # each child process configures its own disposable database before django starts
    parser = argparse.ArgumentParser(description="Start a disposable KitLab demo, or check all three.")
    parser.add_argument("scenario", choices=[*SCRIPTS, "check"])
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--port", type=int)
    parser.add_argument("--credentials", type=Path, help="Private shared-account JSON for the employee scenario.")
    args = parser.parse_args()
    if args.port is not None and (args.scenario == "check" or not 1024 <= args.port <= 65535):
        parser.error("choose a scenario and a port from 1024 to 65535")
    if args.credentials and args.scenario not in ("employee", "check"):
        parser.error("--credentials is only used by employee or check")
    scenarios = SCRIPTS if args.scenario == "check" else [args.scenario]
    for scenario in scenarios:
        command = [sys.executable, str(Path(__file__).with_name(SCRIPTS[scenario]))]
        if args.prepare_only or args.scenario == "check":
            command.append("--prepare-only")
        if args.port is not None:
            command += ["--port", str(args.port)]
        if args.credentials and scenario == "employee":
            command += ["--credentials", str(args.credentials.resolve())]
        print(f"Preparing {scenario} demo in its own database", flush=True)
        result = subprocess.run(command)
        if result.returncode:
            return result.returncode
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        # stopping a rehearsal should not leave a confusing python traceback
        print("\nDemo stopped.")
        sys.exit(130)
