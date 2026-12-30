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
    "D'abord à vitesse normale, puis à demi-vitesse."
)

SYNCH_SLOWMO_BLOCKS = {"video", "audiovisual", "event", "static", "centroid"}

PARAMETER_INTRO = {
    "synch": (
        "Dans cette expérience, vous devrez juger la synchronisation entre la flexion maximale du genou avant et la position verticale "
        "maximale de la tête de raquette pendant le service. L'expérience se déroule en 3 phases : \n\n"
        "Phase de Démonstration pour vous présenter les stimuli,\n\n"
        "Phase d'Entrainement ou vous devrez répondre sans que vos réponses ne soient enregistrées\n\n"
        "Phase Expérimentale ou vos réponses seront analysées ({n_blocks} blocs de {n_trials} essais).\n\n"
        
    ),
    "speed": (
        "Dans cette expérience, vous devrez juger la vitesse maximale de la raquette au moment de l'impact avec la balle. L'expérience se déroule en 3 phases : \n\n"
        "Phase de Démonstration pour vous présenter les stimuli,\n\n"
        "Phase d'Entrainement ou vous devrez répondre sans que vos réponses ne soient enregistrées\n\n"
        "Phase Expérimentale ou vos réponses seront analysées ({n_blocks} blocs de {n_trials} essais).\n\n"
    ),
}

_EVENTS = "la flexion max. du genou avant et la position verticale max. de la tête de raquette"
_HIGHLIGHT = "Les repères visuels de l'exemple n'apparaîtront pas pendant les essais."
_AV = "Reconstitution visuelle + sonification."
_VIDEO_ONLY = "Reconstitution visuelle seule (sans son)."
_AUDIO_ONLY = "Son seul (sans image)"

BLOCK_TEXTS = {
    "synch": {
        # ---- modality ----
        "Video": (
            "PHASE DE DÉMONSTRATION\n\nBloc Vidéo seule",
            f"{_VIDEO_ONLY} {_HIGHLIGHT}",
        ),
        "Audiovisual": (
            "PHASE DE DÉMONSTRATION\n\nBloc Audiovisuel",
            f"{_AV} Même image, avec un son qui indique la flexion max. du genou avant et un autre son qui indique la position verticale max. de la tête de raquette. Les repères visuels de l'exemple n'apparaîtront pas pendant les essais. {_EVENTS}. {_HIGHLIGHT}",
        ),
        "Audio": (
            "PHASE DE DÉMONSTRATION\n\nBloc Audio seul",
            f"{_AUDIO_ONLY} avec un son qui indique la flexion max. du genou avant et un autre son qui indique la position verticale max. de la tête de raquette. Les repères visuels de l'exemple n'apparaîtront pas pendant les essais. {_EVENTS}.",
        ),
        # ---- strategy ----
        "Event": (
            "PHASE DE DÉMONSTRATION\n\nBloc Stratégie 1",
            f"{_AV} Avec un son qui indique la flexion max. du genou avant et un autre son qui indique la position verticale max. de la tête de raquette. Les repères visuels de l'exemple n'apparaîtront pas pendant les essais. {_HIGHLIGHT}",
        ),
        "Static": (
            "PHASE DE DÉMONSTRATION\n\nloc Stratégie 2",
            f"{_AV} Avec un son qui commence au moment de la position verticale max. de la tête de raquette et qui s'arrête au moment de la flexion max. du genou avant. Les repères visuels de l'exemple n'apparaîtront pas pendant les essais. {_HIGHLIGHT}",
        ),
        "Centroid": (
            "PHASE DE DÉMONSTRATION\n\nBloc Stratégie 3",
            f"{_AV} Son continu encadré par {_EVENTS}, avec un timbre qui évolue. {_HIGHLIGHT}",
        ),
    },
    "speed": {
        # ---- modality ----
        "Video": (
            "PHASE DE DÉMONSTRATION\n\nBloc Vidéo seule",
            _VIDEO_ONLY,
        ),
        "Audiovisual": (
            "PHASE DE DÉMONSTRATION\n\nBloc Audiovisuel",
            f"{_AV} Même image, avec un son qui évolue en fonction de la vitesse de raquette.",
        ),
        "Audio": (
            "PHASE DE DÉMONSTRATION\n\nBloc Audio seule",
            f"{_AUDIO_ONLY} Changements de sons en fonction de la vitesse de la raquette. Sonification seule (sans image). Le son évolue en fonction de la vitesse de raquette.",
        ),
        # ---- strategy ----
        "Step": (
            "PHASE DE DÉMONSTRATION\n\nBloc Stratégie 1",
            f"{_AV} Première stratégie d'évolution du son en fonction de la vitesse de raquette.",
        ),
        "OSC": (
            "PHASE DE DÉMONSTRATION\n\nBloc Stratégie 2",
            f"{_AV} Stratégie 2 de changement de sons en fonction de la vitesse de la raquette.",
        ),
        "BPF": (
            "PHASE DE DÉMONSTRATION\n\nBloc Stratégie 3",
            f"{_AV} Stratégie 3 de changement de sons en fonction de la vitesse de la raquette.",
        ),
    },
}