"""Line icons, drawn from SVG paths so that they can take any theme color."""

# Content of a 24 x 24 view box, drawn with rounded strokes.
ICONS = {
    "account": '<rect x="3" y="5" width="18" height="14" rx="2"/>'
    '<path d="M3 10h18M7 15h4"/>',
    "bell": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4z"/><path d="M10 21h4"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/>'
    '<path d="M4 10h16M8 3v4M16 3v4"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "chevron-down": '<path d="M7 10l5 5 5-5"/>',
    "chevron-left": '<path d="M14 7l-5 5 5 5"/>',
    "chevron-right": '<path d="M10 7l5 5-5 5"/>',
    "chevron-up": '<path d="M7 14l5-5 5 5"/>',
    "close": '<path d="M7 7l10 10M17 7L7 17"/>',
    "dash": '<path d="M6 12h12"/>',
    "dot": '<path d="M12 12h.01" stroke-width="24"/>',
    "edit": '<path d="M5 19l1-4L16 5l3 3L9 18z"/><path d="M14 7l3 3"/>',
    "envelope": '<rect x="3" y="6" width="18" height="13" rx="2"/>'
    '<path d="M4 7l8 6 8-6"/>',
    "error": '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    "form": '<rect x="3" y="4" width="18" height="6" rx="2"/>'
    '<rect x="3" y="14" width="18" height="6" rx="2"/>',
    "group": '<circle cx="9" cy="8" r="3.5"/><path d="M3 20a6 6 0 0 1 12 0"/>'
    '<path d="M15.5 5a3.5 3.5 0 0 1 0 6.5M17.5 14.5A6 6 0 0 1 21 20"/>',
    "import": '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M4 19h16"/>',
    "inbox": '<path d="M4 13l3-8h10l3 8v6H4z"/><path d="M4 13h5l1.5 3h3L15 13h5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.8v.2"/>',
    "layers": '<path d="M12 4l9 5-9 5-9-5z"/><path d="M4 14l8 4.5 8-4.5"/>',
    "link": '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1"/>'
    '<path d="M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.1M4.5 12h.1M4.5 18h.1"/>',
    "more": '<path d="M6 12h.1M12 12h.1M18 12h.1" stroke-width="2.8"/>',
    "overview": '<rect x="4" y="4" width="7" height="7" rx="1.5"/>'
    '<rect x="13" y="4" width="7" height="7" rx="1.5"/>'
    '<rect x="4" y="13" width="7" height="7" rx="1.5"/>'
    '<rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c2 0 2.2-1.5 1.5-2.5-.8-1.6.2-3 2-3'
    'H18a3 3 0 0 0 3-3C21 7 17 3 12 3z"/>'
    '<path d="M7.5 12h.1M9.5 8h.1M14.5 8h.1" stroke-width="2.4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "pointer": '<path d="M6 4l13 7-5.5 1.8L11 18.5z"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4 4"/>',
    "settings": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/>'
    '<circle cx="16" cy="7" r="2.5"/><circle cx="8" cy="17" r="2.5"/>',
    "success": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5.5-6"/>',
    "tag": '<path d="M4 4h8l8 8-8 8-8-8z"/><path d="M8.5 8.5h.1"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
    "warning": '<path d="M12 4l9 16H3z"/><path d="M12 10v4.5M12 17v.2"/>',
}


def svg(name: str, color: str, stroke_width: float) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" '
        f'stroke-width="{stroke_width}" stroke-linecap="round" '
        f'stroke-linejoin="round">{ICONS[name]}</svg>'
    )
