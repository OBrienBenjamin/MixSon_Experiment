EXAMPLE_ID = {"synch": 75, "speed": 50}

BLOCK_INTRO_ORDER = ["Video", "Audiovisual", "Audio"]

STRATEGY_INTRO_ORDER = {
    "synch": ["Event", "Static", "Centroid"],
    "speed": ["Step", "OSC", "BPF"],
}

SYNCH_VOLUME_EXAMPLES = {
    # Modality
    "video": ("Synch_75_enhanced", "Synch_75_enhanced_half"),
    "audiovisual": ("Synch_75_event_enhanced", "Synch_75_event_enhanced_half"),
    # Strategy (audiovisual)
    "event": ("Synch_75_event_enhanced", "Synch_75_event_enhanced_half"),
    "static": ("Synch_75_static_enhanced", "Synch_75_static_enhanced_half"),
    "centroid": ("Synch_75_centroid_enhanced", "Synch_75_centroid_enhanced_half"),
}

SYNCH_SLOWMO_EXAMPLE_NOTE = (
    "D'abord à vitesse normale, puis au ralenti. "
    "Ensuite : 1 = vitesse normale, 2 = ralenti, Espace = continuer."
)

SYNCH_SLOWMO_BLOCKS = {"video", "audiovisual", "event", "static", "centroid"}

PARAMETER_INTRO = {
    "synch": (
        "Jugez la synchronisation entre la flexion maximale du genou avant et la position verticale "
        "maximale de la tête de raquette pendant le chargement.\n\n"
        "{n_blocks} blocs de {n_trials} essais (un seul type de stimuli par bloc). "
        "Choisissez le service le mieux synchronisé."
    ),
    "speed": (
        "Jugez la vitesse maximale de la raquette au service.\n\n"
        "{n_blocks} blocs de {n_trials} essais (un seul type de stimuli par bloc). "
        "Choisissez le service le plus rapide."
    ),
}

_EVENTS = "la flexion max. du genou avant et la position verticale max. de la tête de raquette (chargement)"
_HIGHLIGHT = "Les repères visuels de l'exemple n'apparaîtront pas pendant les essais."
_AV = "Reconstitution visuelle + son. "
_VIDEO_ONLY = "Reconstitution visuelle seule (sans son)."
_AUDIO_ONLY = "Son seul (sans image)."

BLOCK_TEXTS = {
    "synch": {
        # ---- modality ----
        "Video": (
            "Bloc Vidéo seule",
            f"{_VIDEO_ONLY} {_HIGHLIGHT}",
        ),
        "Audiovisual": (
            "Bloc Audiovisuel",
            f"{_AV}Même image, avec deux sons marquant {_EVENTS}. {_HIGHLIGHT}",
        ),
        "Audio": (
            "Bloc Audio seule",
            f"{_AUDIO_ONLY} Deux sons marquant {_EVENTS}.",
        ),
        # ---- strategy ----
        "Event": (
            "Bloc Event",
            f"{_AV}Deux sons marquant {_EVENTS}. {_HIGHLIGHT}",
        ),
        "Static": (
            "Bloc Static",
            f"{_AV}Un son continu encadré par {_EVENTS}. {_HIGHLIGHT}",
        ),
        "Centroid": (
            "Bloc Centroid",
            f"{_AV}Son continu encadré par {_EVENTS}, avec un timbre qui évolue. {_HIGHLIGHT}",
        ),
    },
    "speed": {
        # ---- modality ----
        "Video": (
            "Bloc Vidéo seule",
            _VIDEO_ONLY,
        ),
        "Audiovisual": (
            "Bloc Audiovisuel",
            f"{_AV}Même image, avec des changements de hauteur tonale selon les seuils de vitesse.",
        ),
        "Audio": (
            "Bloc Audio seule",
            f"{_AUDIO_ONLY} Changements de hauteur tonale selon les seuils de vitesse.",
        ),
        # ---- strategy ----
        "Step": (
            "Bloc Step",
            f"{_AV}Hauteur tonale par paliers selon les seuils de vitesse.",
        ),
        "OSC": (
            "Bloc OSC",
            f"{_AV}Hauteur tonale continue proportionnelle à la vitesse.",
        ),
        "BPF": (
            "Bloc BPF",
            f"{_AV}Hauteur tonale continue liée à la vitesse (comme le bloc précédent).",
        ),
    },
}