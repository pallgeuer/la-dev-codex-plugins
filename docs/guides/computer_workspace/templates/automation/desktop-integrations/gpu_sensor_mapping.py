"""Resolve physical GPU identities to Plasma sensor IDs from supplied inventories."""

import csv
import re


class MappingError(ValueError):
    """The selection or an observed identity is invalid or ambiguous."""


class NotReady(MappingError):
    """An expected inventory entry or sensor is absent and may become available."""


def pci_address(value):
    """Normalize PCI domains, including extended Linux VMD domains."""
    if not isinstance(value, str):
        raise MappingError("Expected a text PCI address")
    match = re.fullmatch(r"([0-9a-f]{4,8}):([0-9a-f]{2}):([0-1][0-9a-f])\.([0-7])", value.strip().lower())
    if not match:
        raise MappingError("Invalid PCI address: " + value)
    return "{:04x}:{}:{}.{}".format(int(match[1], 16), *match.groups()[1:])


def gpu_uuid(value):
    """Normalize an NVIDIA physical GPU UUID."""
    if not isinstance(value, str):
        raise MappingError("Expected a text NVIDIA UUID")
    value = value.strip().lower()
    if not re.fullmatch(r"gpu-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value):
        raise MappingError("Expected an NVIDIA physical GPU UUID")
    return value


def unique_pairs(values, source):
    """Build a one-to-one mapping from a source's identity pairs."""
    result = {}
    seen = set()
    for key, value in values:
        if key in result or value in seen:
            raise MappingError("Ambiguous identity in " + source)
        result[key] = value
        seen.add(value)
    return result


def nvidia_cards(text):
    """Read NVIDIA's two-column, no-header bus-ID and UUID CSV."""
    pairs = []
    try:
        # nvidia-smi writes one record per physical line. An identity cannot span lines.
        for line in text.splitlines():
            if not line.strip():
                continue
            row = next(csv.reader([line], strict=True, skipinitialspace=True))
            if len(row) != 2:
                raise MappingError("Expected PCI address and NVIDIA UUID columns")
            pairs.append((pci_address(row[0]), gpu_uuid(row[1])))
    except csv.Error as error:
        raise MappingError("Invalid NVIDIA inventory CSV") from error
    return unique_pairs(pairs, "NVIDIA inventory")


def drm_card(value):
    """Validate a canonical DRM card name."""
    if not isinstance(value, str) or not re.fullmatch(r"card(?:0|[1-9][0-9]*)", value):
        raise MappingError("Expected a DRM card name")
    return value


def drm_cards(text):
    """Read space-separated PCI addresses and DRM card names."""
    pairs = []
    for row in (line.split() for line in text.splitlines() if line.strip()):
        if len(row) != 2:
            raise MappingError("Expected PCI address and DRM card columns")
        pairs.append((pci_address(row[0]), drm_card(row[1])))
    return unique_pairs(pairs, "DRM inventory")


def mapping(selection, nvidia, drm, sensors):
    """Resolve selected identities from PCI-to-UUID and PCI-to-DRM inventories.

    Inventory keys are normalized and must map one to one. The result gives
    each selected label its PCI address, DRM card, sensor IDs and sensor prefix.
    ``NotReady`` permits a bounded retry for absent observations at startup.
    """
    nvidia = unique_pairs(((pci_address(pci), gpu_uuid(uuid)) for pci, uuid in nvidia.items()), "NVIDIA inventory")
    drm = unique_pairs(((pci_address(pci), drm_card(card)) for pci, card in drm.items()), "DRM inventory")
    reported_uuids = set(nvidia.values())
    if not isinstance(selection, dict) or set(selection) != {"cards", "metrics"}:
        raise MappingError("Select cards and metrics")
    cards, metrics = selection["cards"], selection["metrics"]
    if not isinstance(cards, list) or not cards or not isinstance(metrics, list) or not metrics:
        raise MappingError("Select at least one card and one metric")
    for metric in metrics:
        if not isinstance(metric, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", metric):
            raise MappingError("Select literal Plasma sensor suffixes")
    if len(set(metrics)) != len(metrics):
        raise MappingError("Each requested metric must appear once")

    selected = []
    labels = set()
    addresses = set()
    uuids = set()
    for card in cards:
        if not isinstance(card, dict) or set(card) != {"label", "pci", "uuid"}:
            raise MappingError("Each selected card needs a label, PCI address and UUID")
        label, pci, uuid = card["label"], card["pci"], card["uuid"]
        if not all(isinstance(value, str) and value.strip() for value in (label, pci, uuid)):
            raise MappingError("Card identity values must be nonempty strings")
        address = pci_address(pci)
        identity = gpu_uuid(uuid)
        if label in labels or address in addresses or identity in uuids:
            raise MappingError("Select each label, PCI address and UUID once")
        labels.add(label)
        addresses.add(address)
        uuids.add(identity)
        selected.append((label, address, identity))

    result = {}
    pending = []
    for label, address, identity in selected:
        observed = nvidia.get(address)
        if observed is None:
            if identity in reported_uuids:
                raise MappingError("The selected NVIDIA UUID moved from " + address)
            pending.append("No NVIDIA inventory entry for " + label)
            continue
        if observed != identity:
            raise MappingError("The selected NVIDIA UUID changed at " + address)
        if address not in drm:
            pending.append("No matching DRM card for " + label)
            continue
        card = drm[address]
        prefix = "gpu/gpu" + card[4:]
        expected = [prefix + "/" + metric for metric in metrics]
        if not set(expected).issubset(sensors):
            pending.append("Requested Plasma sensors are unavailable for " + label)
        result[label] = {"pci": address, "drm": card, "sensors": expected, "prefix": prefix}
    if pending:
        raise NotReady("; ".join(pending))
    return result
