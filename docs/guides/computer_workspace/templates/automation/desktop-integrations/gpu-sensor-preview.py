"""Resolve selected GPU identities from captured NVIDIA, DRM and Plasma data."""

import argparse
import importlib
import json
import pathlib
import sys


def unique_object(pairs):
    """Refuse repeated keys in the selection."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Repeated selection key: " + key)
        result[key] = value
    return result


def main(argv=None):
    """Read four fixture or captured inputs and print a preview."""
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("selection", "nvidia", "drm", "sensors"):
        parser.add_argument(name, type=pathlib.Path)
    settings = parser.parse_args(argv)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    try:
        gpu_sensor_mapping = importlib.import_module("gpu_sensor_mapping")
        result = gpu_sensor_mapping.mapping(
            json.loads(settings.selection.read_text(encoding="utf-8"), object_pairs_hook=unique_object),
            gpu_sensor_mapping.nvidia_cards(settings.nvidia.read_text(encoding="utf-8")),
            gpu_sensor_mapping.drm_cards(settings.drm.read_text(encoding="utf-8")),
            set(settings.sensors.read_text(encoding="utf-8").split()),
        )
    except (ImportError, OSError, ValueError) as error:
        print("GPU mapping: {}".format(error), file=sys.stderr)
        return 1
    preview = {label: {key: row[key] for key in ("pci", "drm", "sensors")} for label, row in result.items()}
    print(json.dumps(preview, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
