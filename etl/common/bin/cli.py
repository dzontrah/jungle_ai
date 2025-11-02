#!/usr/bin/env python3
"""
Weather Data Pipeline CLI
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import src.parametrize as parametrize_module
import src.scraper.openmeteo as scraper_module
import src.transform.openmeteo as transform_module


def run_parametrize():
    # Change to project root for file access
    import os
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)

    parametrize_module.parametrize()


def run_scrape():
    import os
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)

    scraper_module.scrape()


def run_transform():
    import os
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)

    transform_module.transform()


def run_pipeline():
    run_parametrize()
    run_scrape()
    run_transform()


def main():
    if len(sys.argv) < 2:
        print("Usage: python bin/cli.py [parametrize|scrape|transform|pipeline]")
        sys.exit(1)

    command = sys.argv[1].lower()

    commands = {
        "parametrize": run_parametrize,
        "scrape": run_scrape,
        "transform": run_transform,
        "pipeline": run_pipeline,
    }

    if command not in commands:
        print(f"Unknown command: {command}")
        print("Available: parametrize, scrape, transform, pipeline")
        sys.exit(1)

    commands[command]()


if __name__ == "__main__":
    main()