from dataclasses import dataclass, field


@dataclass
class Preferences:
    size_warning_mb: int = 25
    keep_previous_geometry: bool = True
    default_unit: str = "centimeter"
    default_export_format: str = "binary"
    mouse_mapping: dict = field(default_factory=lambda: {
        "left_drag": "rotate_view",
        "right_drag": "pan_view",
        "scroll": "zoom_view",
    })

    @classmethod
    def defaults(cls):
        return cls()
