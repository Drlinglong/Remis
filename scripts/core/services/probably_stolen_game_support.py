"""Discoverable Probably Stolen preparation, export and local-install contracts."""


def probably_stolen_delivery_support():
    base = "/api/agent/probably-stolen"
    return {
        "native_overlay_export": {
            "plan_endpoint": base + "/export/plan", "export_endpoint": base + "/export",
            "requires_approval": True, "deployment_supported": False, "steam_app_id": "4348910",
            "delivery_mode": "independent_translation_mod", "requires_original_mod": True,
            "includes_source_assets": False, "multiple_languages_per_package": True,
            "project_selection_fields": ["translation_file_ids", "target_languages"],
            "binding_refresh_field": "source_binding_project_id",
            "binding_refresh_requires_identical_sources": True,
        },
        "local_install": {
            "supported": True, "plan_endpoint": base + "/install/plan", "install_endpoint": base + "/install",
            "requires_approval": True, "update_field": "replace_existing", "retains_update_backup": True,
            "modifies_original": False, "publishes_to_steam": False,
        },
        "managed_text": {
            "inspect_endpoint": base + "/managed/inspect", "prepare_plan_endpoint": base + "/managed/prepare/plan",
            "prepare_endpoint": base + "/managed/prepare", "executes_mod_code": False,
            "requires_candidate_review": True, "runtime_verified": False,
        },
    }
