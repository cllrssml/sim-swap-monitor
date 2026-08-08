def build_event(swap, sim_row, vacated_label, landed_label, classification,
                old_mb, detected_at):
    """Assemble an EarthRanger-ready sim_swap event dict. All values are supplied
    by the caller (no clock/IO here) so the function is deterministic."""
    desc = sim_row.get("description") or sim_row.get("desc") or ""
    new_mb = float(sim_row.get("data_balance_in_mb") or 0)
    cls = classification
    title = f"SIM swap: {desc or swap['iccid']} → {cls['model']} ({cls['class']})"
    return {
        "event_type": "sim_swap",
        "priority": cls["priority"],
        "title": title,
        "event_details": {
            "sim_label": desc,
            "msisdn": sim_row.get("msisdn") or "",
            "iccid": swap["iccid"],
            "old_imei": swap["old_imei"],
            "new_imei": swap["new_imei"],
            "new_device_model": cls["model"],
            "new_device_class": cls["class"],
            "vacated_device": vacated_label or "(unknown / not in WPS or Miradore)",
            "landed_in_known_device": landed_label or "(unknown / not in WPS or Miradore)",
            "data_balance_change_mb": round(new_mb - (old_mb or 0), 2),
            "detected_at": detected_at,
        },
    }
