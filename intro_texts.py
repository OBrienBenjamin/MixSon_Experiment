EXAMPLE_ID = {"synch": 75, "speed": 50}

BLOCK_INTRO_ORDER = ["Video", "Audiovisual", "Audio"]

STRATEGY_INTRO_ORDER = {
    "synch": ["Event", "Static", "Centroid"],
    "speed": ["Step", "OSC", "BPF"],
}

# {n_blocks} and {n_trials} are filled in from the actual plan.
PARAMETER_INTRO = {
    "synch": (
        "Dans cette expérience, vous allez juger la performance de services de tennis. "
        "Plus précisément, vous allez juger la synchronisation entre la flexion maximale du genou avant "
        "et la position verticale maximale de la tête de raquette pendant la phase de chargement.\n\n"
        "Vous allez réaliser {n_blocks} blocs de {n_trials} essais. Pour chaque essai, des stimuli dérivés "
        "de la synchronisation de ces deux événements vous seront présentés et vous devrez juger quel "
        "service de tennis présentait la meilleure synchronisation. "
        "Chaque bloc contient un seul type de stimuli."
    ),
    "speed": (
        "Dans cette expérience, vous allez juger la performance de services de tennis. "
        "Plus précisément, vous allez juger la vitesse maximale de la raquette.\n\n"
        "Vous allez réaliser {n_blocks} blocs de {n_trials} essais. Pour chaque essai, des stimuli dérivés "
        "de la vitesse de la raquette vous seront présentés et vous devrez juger quel service de tennis "
        "présentait la vitesse maximale de raquette la plus élevée. "
        "Chaque bloc contient un seul type de stimuli."
    ),
}

# ---- building blocks of the synch texts ----
_EVENTS = ("la flexion maximale du genou avant et la position verticale maximale de la tête de raquette "
           "pendant la phase de chargement")
_HIGHLIGHT = ("Dans cet exemple, nous avons mis en évidence le moment de la flexion maximale du genou avant "
              "et celui de la position verticale maximale de la tête de raquette pendant la phase de "
              "chargement. Cette mise en évidence visuelle sera toutefois absente pendant les essais.")
_AV = ("Les stimuli présentés dans ce bloc contiennent à la fois une reconstitution du service de tennis "
       "et du son. ")
_VIDEO_ONLY = ("Les stimuli présentés dans ce bloc sont une reconstitution du service de tennis. "
               "Ils ne contiennent que de l'information visuelle : il n'y a pas de son.")
_AUDIO_ONLY = ("Les stimuli présentés dans ce bloc ne contiennent que du son : aucune information visuelle "
               "associée au service de tennis n'est fournie. ")

# BLOCK_TEXTS[parameter][block name] = (title, text)
BLOCK_TEXTS = {
    "synch": {
        # ---- modality ----
        "Video": (
            "Bloc Vidéo seule",
            _VIDEO_ONLY + " " + _HIGHLIGHT,
        ),
        "Audiovisual": (
            "Bloc Audiovisuel",
            _AV + "Comme dans le bloc précédent, les mêmes informations visuelles sont fournies, mais elles "
            "sont complétées par deux sons associés à chacun des événements : " + _EVENTS + ". "
            "Comme précédemment, la mise en évidence visuelle sera absente pendant les essais.",
        ),
        "Audio": (
            "Bloc Audio seule",
            _AUDIO_ONLY + "Comme précédemment, le son fourni est associé à chacun des événements : "
            + _EVENTS + ".",
        ),
        # ---- strategy ----
        "Event": (
            "Bloc Event",
            _AV + "La reconstitution visuelle est complétée par deux sons associés à chacun des "
            "événements : " + _EVENTS + ". " + _HIGHLIGHT,
        ),
        "Static": (
            "Bloc Static",
            _AV + "La reconstitution visuelle est complétée par un seul son, dont le début et la fin sont "
            "associés à chacun des événements : " + _EVENTS + ". " + _HIGHLIGHT,
        ),
        "Centroid": (
            "Bloc Centroid",
            _AV + "La reconstitution visuelle est complétée par un son, dont le début et la fin sont "
            "associés à chacun des événements : " + _EVENTS + ". Contrairement au bloc précédent, le "
            "timbre du son change au cours du temps. " + _HIGHLIGHT,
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
            _AV + "Comme dans le bloc précédent, les mêmes informations visuelles sont fournies, mais elles "
            "sont complétées par du son. Les changements de hauteur tonale sont associés au dépassement "
            "de certains seuils de vitesse de la raquette.",
        ),
        "Audio": (
            "Bloc Audio seule",
            _AUDIO_ONLY + "Comme précédemment, le son fourni est associé à la vitesse de la raquette : "
            "les changements de hauteur tonale sont associés au dépassement de certains seuils de "
            "vitesse de la raquette.",
        ),
        # ---- strategy ----
        "Step": (
            "Bloc Step",
            _AV + "Les changements de hauteur tonale sont associés au dépassement de certains seuils de "
            "vitesse de la raquette.",
        ),
        "OSC": (
            "Bloc OSC",
            _AV + "Contrairement au bloc précédent, les changements de hauteur tonale sont continus : "
            "la vitesse de la raquette est associée à la hauteur tonale.",
        ),
        "BPF": (
            "Bloc BPF",
            _AV + "De manière similaire au bloc précédent, les changements de hauteur tonale sont "
            "continus : la vitesse de la raquette est associée à la hauteur tonale.",
        ),
    },
}
