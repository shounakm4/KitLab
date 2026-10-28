from decimal import Decimal


# shared names let later features describe equipment rather than memorise shop ids
EQUIPMENT = {
    "projector": ("Full HD projector", "24.00"),
    "screen": ("Projector screen", "12.00"),
    "speaker": ("Powered speaker", "15.00"),
    "cable": ("Extension cable", "3.00"),
    "light": ("Ambient light", "6.00"),
    "microphone": ("Wireless microphone", "8.00"),
    "table": ("Folding table", "9.00"),
    "chair": ("Folding chair", "2.00"),
    "canopy": ("Portable canopy", "20.00"),
    "fan": ("Portable fan", "7.00"),
    "disco": ("Disco light", "8.00"),
    "bubble": ("Bubble machine", "10.00"),
}

# the category labels match the existing app where a matching category exists
KITS = {
    "Movie night": {"projector": 1, "screen": 1, "speaker": 1},
    "Presentation": {"projector": 1, "speaker": 1},
    "Karaoke": {"speaker": 1, "microphone": 2},
    "Birthday": {"speaker": 1, "disco": 1, "table": 1},
    "Outdoor": {"canopy": 1, "table": 2, "chair": 4},
    "Workshop": {"table": 2, "chair": 6},
}

# these are fictional generation assumptions, not measured customer preferences
AFFINITIES = {
    "Movie night": {"light", "chair", "fan"},
    "Presentation": {"microphone", "screen", "cable"},
    "Karaoke": {"disco", "light", "screen"},
    "Birthday": {"bubble", "light", "chair"},
    "Outdoor": {"fan", "speaker", "light"},
    "Workshop": {"projector", "screen", "microphone"},
}


def money(value):
    # keep fictional prices in exact cents, just like the django money fields
    return format(Decimal(value).quantize(Decimal("0.01")), ".2f")
