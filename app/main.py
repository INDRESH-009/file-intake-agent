from __future__ import annotations

import argparse
import json

from app.agents.file_intake_agent import FileIntakeAgent


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and route an input file.")
    parser.add_argument("file_path", help="Path to the file to inspect")
    args = parser.parse_args()

    result = FileIntakeAgent().inspect_file(args.file_path)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
