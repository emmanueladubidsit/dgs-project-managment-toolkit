"""The component registry as JSON for ``GET /api/design-components`` (the editor is generated
from this; nothing is hard-coded in the interface)."""

from app.services.design_document import registry as R
from app.services.design_document import spec as S


def _component(c: R.Component) -> dict:
    return {
        "type": c.type,
        "label": c.label,
        "category": c.category,
        "description": c.description,
        "props": [p.to_dict() for p in c.all_props],
        "allowed_children": R.allowed_children(c),
        "min_children": c.min_children,
        "max_children": c.max_children if R.allowed_children(c) else 0,
        "allowed_parents": list(c.parents) if c.parents else None,
        "actions": {event: list(types) for event, types in c.actions},
    }


def components_schema() -> dict:
    return {
        "spec_version": S.SPEC_VERSION,
        "limits": {
            "max_spec_bytes": S.MAX_SPEC_BYTES,
            "max_nodes": S.MAX_NODES,
            "max_depth": S.MAX_DEPTH,
            "max_screens": S.MAX_SCREENS,
            "max_actions_per_node": S.MAX_ACTIONS,
            "max_title_length": S.MAX_TITLE,
        },
        "id_pattern": R.ID_PATTERN,
        "state_key_pattern": R.STATE_KEY_PATTERN,
        "image_id_pattern": R.IMAGE_ID_PATTERN,
        "kinds": list(R.KINDS),
        "settings": [
            {
                "name": "viewport",
                "kind": "enum",
                "options": list(R.VIEWPORTS),
                "default": "desktop",
            },
            {"name": "wireframe_default", "kind": "bool", "default": False},
            {"name": "show_controls", "kind": "bool", "default": True},
            {"name": "web_fonts", "kind": "bool", "default": False},
            {"name": "page_size", "kind": "enum", "options": list(R.PAGE_SIZES), "default": "A4"},
            {
                "name": "orientation",
                "kind": "enum",
                "options": list(R.ORIENTATIONS),
                "default": "portrait",
            },
            {"name": "margins", "kind": "enum", "options": list(R.MARGINS), "default": "normal"},
        ],
        "vocabularies": {
            "colour_roles": list(R.ROLES),
            "space": list(R.SPACE),
            "radius": list(R.RADIUS),
            "shadow": list(R.SHADOW),
            "width": list(R.WIDTH),
            "tones": list(R.TONES),
            "events": list(R.EVENTS),
            "image_fit": list(R.IMAGE_FITS),
        },  # fmt: skip
        "categories": list(R.CATEGORIES),
        "root_types": list(R.ROOT_TYPES),
        "components": [_component(c) for c in R.COMPONENTS.values()],
        "actions": [a.to_dict() for a in R.ACTIONS.values()],
    }
