"""Shared code of the two experiments (modality and strategy).

Task: two-alternative forced choice. Each trial plays two clips one after the other
(first / second) and the participant says which one has the better synchronisation
(parameter "synch") or the higher racket-head speed at impact (parameter "speed").

Pairs:
- Uses explicit pairs per parameter shown in both orders (AB and BA) -> 50 test trials
  per block, cut into mini-blocks of MINI_BLOCK_SIZE (5) consecutive trials holding
  5 different deltas (|a - b|), with as few repeated stimuli per mini-block as possible.
- Practice trials are drawn from non-test pairs (preferring practice_extra_ids first).
"""
import argparse
import csv
import os
import queue
import random
import re
import subprocess
import tempfile
import threading
import time
import wave
from collections import namedtuple
from datetime import datetime
from itertools import combinations
from pathlib import Path

import intro_texts

from appdir import (app_dir, find_ffmpeg, probe_video, has_audio_stream,
                    run_quiet, popen_quiet)

try:
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
    import pygame
except ImportError:
    raise SystemExit("Missing package: pygame. Install with:\n  pip install pygame")

# ---------------- configuration ----------------
HERE = app_dir()
MEDIA_ROOT = HERE / "media"
VOLUME_ROOT = MEDIA_ROOT / "Volume"

MINI_BLOCK_SIZE = 5              # test trials per mini-block

USE_PRACTICE = True
PRACTICE_MIN = 5                 # practice trials before the participant may skip to the test
PRACTICE_N = 10                  # practice trials drawn per block
ALLOW_MISSING_AUDIO = False      # True = play clips without an audio track silently (testing only)

_PAGE_ANSWER = ("Si vous pensez que c'est le service 1, tapez 1.\n\n"
                "Si vous pensez que c'est le service 2, tapez 2.")

# Explicit pair lists (25 pairs each; shown in both AB and BA orders = 50 trials)
SYNCH_PAIRS = [
    (0, 50),
    (50, 100),
    (150, 200),
    (300, 350),
    (400, 450),
    (0, 100),
    (50, 150),
    (250, 350),
    (300, 400),
    (350, 450),
    (0, 150),
    (50, 200),
    (100, 250),
    (250, 400),
    (300, 450),
    (0, 200),
    (100, 300),
    (150, 350),
    (200, 400),
    (250, 450),
    (0, 250),
    (50, 300),
    (100, 350),
    (150, 400),
    (200, 450),
]

SPEED_PAIRS = [
    (35, 37),
    (37, 39),
    (41, 43),
    (47, 49),
    (51, 53),
    (35, 39),
    (37, 41),
    (45, 49),
    (47, 51),
    (49, 53),
    (35, 41),
    (37, 43),
    (39, 45),
    (45, 51),
    (47, 53),
    (35, 43),
    (39, 47),
    (41, 49),
    (43, 51),
    (45, 53),
    (35, 45),
    (37, 47),
    (39, 49),
    (41, 51),
    (43, 53),
]

PRACTICE_EXTRA_IDS = {
    "synch": [75],
    "speed": [32, 34, 50],
}

PARAMETERS = {
    "synch": {
        "prefix": "synch",
        "question": "Quel service présente, selon vous,\nla meilleure synchronisation entre \n"
                    "la flexion maximale du genou et \nla position verticale maximale de la tête de raquette ?",
        "instructions": [
            ("PHASE ENTRAINEMENT\n\n"
             "Pour chaque essai, deux services vous seront successivement présentés.\n\n"
             "Après avoir visionné le second service,\nvous devrez dire lequel des deux présentait\n"
             "la meilleure synchronisation temporelle entre\n"
             "la flexion maximale du genou et\n la position verticale maximale de la tête de raquette."),
            _PAGE_ANSWER,
            
        ],
        "pairs": SYNCH_PAIRS,
        "practice_extra_ids": PRACTICE_EXTRA_IDS["synch"],
    },
    "speed": {
        "prefix": "speed",
        "question": "Quel service a la vitesse de tête de raquette à l'impact la plus élevée ?",
        "instructions": [
            ("PHASE EXPERIMENTALE\n\n"
             "Pour chaque essai, deux services vous seront successivement présentés.\n\n"
             "Après avoir visionné le second service, vous devrez dire lequel des deux présentait "
             "la vitesse de tête de raquette la plus élevée au moment de l'impact avec la balle."),
            _PAGE_ANSWER,
        ],
        "pairs": SPEED_PAIRS,
        "practice_extra_ids": PRACTICE_EXTRA_IDS["speed"],
    },
}

BEEP_FILE = VOLUME_ROOT / "bip.wav"
SLIDER_QUESTION = ("Sur quel sens vous êtes-vous le plus appuyé(e)\n"
                   "pour effectuer vos jugements ?")
SLIDER_LEFT = "Audio"
SLIDER_RIGHT = "Visuel"

CHOICE_LABELS = {1: "le PREMIER", 2: "le DEUXIÈME"}

ITI_MS = 500                     # fixation before each trial
CUE_MS = 500                     # "1" / "2" cue before each clip
ISI_MS = 1000                    # pause between the two clips

CANVAS = (1920, 1080)             # render size
MAX_PLAY_FPS = 60                # no point decoding more frames per second than the screen can show
QUEUE_FRAMES = 60                # decode-ahead buffer (frames)
PREBUFFER_FRAMES = 15            # frames to have ready before playback starts

MIXER_FREQ = 44100               # sample rate
MIXER_BUFFER = 512               # buffer size

RESULT_COLUMNS = ["participant", "age", "sex", "level", "parameter",
                  "block", "phase", "first", "second", "pair", "response", "chosen", "status",
                  "block_order_pos", "trial_in_block", "trial_global",
                  "rt_after_playback_s", "timestamp",
                  "first_id", "second_id", "chosen_id", "chosen_role",
                  "mini_block", "delta"]
DESIGN_COLUMNS = ["participant", "age", "sex", "level", "parameter",
                  "block_order_pos", "block", "phase", "trial_in_block", "first", "second",
                  "first_id", "second_id", "mini_block", "delta"]

for _pname, _pcfg in PARAMETERS.items():
    for a, b in _pcfg["pairs"]:
        if a == b:
            raise ValueError(f"PARAMETERS['{_pname}']: identical stimuli in pair ({a}, {b})")

Item = namedtuple("Item", "id role path")      # role: "experimental" or "practice"


class Abort(Exception):
    pass


# ---------- stimuli and trial lists ----------
def find_media(folder, ext, prefix, suffix, ids):
    if not folder.is_dir():
        raise SystemExit(f"Folder not found: {folder}")
    ids_set = set(ids)
    pat = re.compile(rf"^{re.escape(prefix)}_(\d+){re.escape(suffix)}$", re.IGNORECASE)
    found = {}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() != ext:
            continue
        m = pat.match(p.stem)
        if not m or int(m.group(1)) not in ids_set:
            continue
        sid = int(m.group(1))
        if sid in found:
            raise SystemExit(f"{folder}: two files match {prefix}_{sid}{suffix}{ext}: "
                             f"{found[sid].name} and {p.name}")
        found[sid] = p
    missing = [f"{prefix}_{i}{suffix}{ext}" for i in ids if i not in found]
    if missing:
        raise SystemExit(f"{folder}: missing file(s): {', '.join(missing)}")
    return found


def _delta(a, b):
    return abs(a - b)


def _same_ids(t1, t2):
    return {t1[0], t1[1]} == {t2[0], t2[1]}


def _shuffle_inside(block, prev_last, rng, tries=200):
    """Shuffle a mini-block so that its first trial is not the same pair as the previous trial."""
    block = list(block)
    for _ in range(tries):
        rng.shuffle(block)
        if prev_last is None or not _same_ids(prev_last, block[0]):
            break
    return block


def delta_levels(pairs, block_size=MINI_BLOCK_SIZE):
    """Pair indices of each delta level (level 1 = smallest delta)."""
    n = len(pairs)
    if n % block_size:
        raise ValueError(f"Ordering needs a number of pairs divisible by {block_size} (got {n})")
    per_level = n // block_size
    ranked = sorted(range(n), key=lambda k: (_delta(pairs[k][0], pairs[k][1]), k))
    return [ranked[i * per_level:(i + 1) * per_level] for i in range(block_size)]


def _block_cost(trials):
    counts = {}
    for a, b in trials:
        counts[a] = counts.get(a, 0) + 1
        counts[b] = counts.get(b, 0) + 1
    return sum(v * (v - 1) // 2 for v in counts.values())


def order_trials_pairs(pairs, rng, block_size=MINI_BLOCK_SIZE, restarts=40, iters=3000):
    """Order explicit pairs into mini-blocks of `block_size` with distinct deltas and minimal repeats."""
    levels = []
    for idx in delta_levels(pairs, block_size):
        tr = []
        for k in idx:
            a, b = pairs[k]
            tr += [(a, b), (b, a)]
        levels.append(tr)
    n_blocks = len(levels[0])                     # 2 x pairs per level
    best_grid, best_cost = None, None
    for _ in range(restarts):
        grid = [rng.sample(tr, len(tr)) for tr in levels]
        cost = [_block_cost([grid[l][b] for l in range(block_size)]) for b in range(n_blocks)]
        for _ in range(iters):
            l = rng.randrange(block_size)
            b1, b2 = rng.sample(range(n_blocks), 2)
            old = cost[b1] + cost[b2]
            grid[l][b1], grid[l][b2] = grid[l][b2], grid[l][b1]
            c1 = _block_cost([grid[x][b1] for x in range(block_size)])
            c2 = _block_cost([grid[x][b2] for x in range(block_size)])
            if c1 + c2 <= old:
                cost[b1], cost[b2] = c1, c2
            else:
                grid[l][b1], grid[l][b2] = grid[l][b2], grid[l][b1]
        if best_cost is None or sum(cost) < best_cost:
            best_grid, best_cost = [row[:] for row in grid], sum(cost)
    blocks = [[best_grid[l][b] for l in range(block_size)] for b in range(n_blocks)]
    rng.shuffle(blocks)
    trials, prev = [], None
    for blk in blocks:
        blk = _shuffle_inside(blk, prev, rng)
        trials += blk
        prev = blk[-1]
    return trials


def build_random_practice_trials(all_ids, test_pairs, extra_ids, n, items_by_id, rng):
    """Build up to `n` practice trials from unordered non-test pairs, preferring `extra_ids`."""
    test_set = {frozenset(p) for p in test_pairs}
    extra = set(extra_ids)
    pool = [frozenset(c) for c in combinations(sorted(all_ids), 2) if frozenset(c) not in test_set]
    preferred = [p for p in pool if p & extra]
    others = [p for p in pool if not (p & extra)]
    rng.shuffle(preferred)
    rng.shuffle(others)
    chosen = (preferred + others)[:n]
    rng.shuffle(chosen)
    trials = []
    for p in chosen:
        a, b = sorted(p)
        trials.append((items_by_id[a], items_by_id[b]) if rng.random() < 0.5
                      else (items_by_id[b], items_by_id[a]))
    return trials


def pair_label(a, b):
    return " vs ".join(sorted([a.path.stem, b.path.stem]))


def append_row_safely(path, row):
    with open(path, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)
        f.flush()
        os.fsync(f.fileno())


def wav_is_usable_directly(path):
    if path.suffix.lower() != ".wav":
        return False
    try:
        with wave.open(str(path), "rb") as w:
            return w.getsampwidth() == 2 and w.getframerate() == MIXER_FREQ
    except Exception:
        return False


def frame_reader(proc, frame_bytes, q, stop, done):
    try:
        while not stop.is_set():
            d = proc.stdout.read(frame_bytes)
            if len(d) < frame_bytes:
                break
            while not stop.is_set():
                try:
                    q.put(d, timeout=0.05)
                    break
                except queue.Full:
                    continue
    finally:
        done.set()


class BaseExperiment:
    results_dir = None

    @classmethod
    def block_names(cls, parameter):
        raise NotImplementedError

    def locate(self, name):
        raise NotImplementedError

    def __init__(self, participant, age, sex, level, parameter, seed=None, start_block=None):
        self.ffmpeg = find_ffmpeg()
        if not self.ffmpeg:
            raise SystemExit("ffmpeg not found. Run: pip install imageio-ffmpeg "
                             "(or place ffmpeg in a 'bin' folder next to the app).")

        self.beep_path = next((p for p in (BEEP_FILE, HERE / BEEP_FILE.name) if p.is_file()), None)
        if self.beep_path is None:
            raise SystemExit(f"Sound file not found: {BEEP_FILE}\n"
                             f"Put it in: {VOLUME_ROOT}")

        if parameter not in PARAMETERS:
            raise ValueError(f"Unknown parameter '{parameter}'. Expected one of: {sorted(PARAMETERS)}")

        self.participant = participant
        self.age = age
        self.sex = sex
        self.level = level
        self.parameter = parameter
        self.cfg = PARAMETERS[parameter]

        exp_ids = [sid for pair in self.cfg["pairs"] for sid in pair]
        self.all_ids = list(dict.fromkeys(exp_ids + list(self.cfg.get("practice_extra_ids", []))))

        self.rng = random.Random(seed)
        self.start_block = start_block

        self.results_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = f"pairwise_{parameter}_{participant}_{stamp}"
        self.out_path = self.results_dir / f"{prefix}.csv"
        self.design_path = self.results_dir / f"{prefix}_design.csv"
        self.sense_path = self.results_dir / f"{prefix}_sense.csv"

        self.plan = self._make_plan()
        self._write_design()
        append_row_safely(self.out_path, RESULT_COLUMNS)

        self.trial_global = 0
        self.cur = None
        self.block = None
        self.trial_open = False
        self.sounds = {}
        self.video_info = {}
        self.tmpdir = tempfile.TemporaryDirectory()

        pygame.mixer.pre_init(MIXER_FREQ, -16, 2, MIXER_BUFFER)
        pygame.init()
        pygame.mixer.set_num_channels(2)
        flags = pygame.SCALED | pygame.FULLSCREEN
        try:
            self.screen = pygame.display.set_mode(CANVAS, flags, vsync=1)
        except pygame.error:
            self.screen = pygame.display.set_mode(CANVAS, flags)
        pygame.display.set_caption("Experiment")
        pygame.mouse.set_visible(False)
        self.W, self.H = CANVAS
        self.font = pygame.font.SysFont("helveticaneue,helvetica,arial", 40)
        self.big_font = pygame.font.SysFont("helveticaneue,helvetica,arial", 160)
        self.counter_font = pygame.font.SysFont("helveticaneue,helvetica,arial", 28)
        self.clock = pygame.time.Clock()

    # ---------- planning ----------
    def _make_plan(self):
        names = list(self.block_names(self.parameter))
        located = {n: self.locate(n) for n in names}

        av = [n for n in names if located[n][0] == "both"]
        others = [n for n in names if n not in av]
        pool = others if others else av

        self.rng.shuffle(pool)
        if self.start_block:
            if others and self.start_block in [n.lower() for n in av]:
                raise SystemExit("--start-block cannot be the audiovisual block: it is always last.")
            first = next(n for n in pool if n.lower() == self.start_block)
            pool.remove(first)
            pool.insert(0, first)
        names = pool + av if others else pool

        plan = []
        for pos, name in enumerate(names, 1):
            mode, found = located[name]
            exp_ids_set = {sid for pair in self.cfg["pairs"] for sid in pair}
            items_by_id = {
                sid: Item(sid, "experimental" if sid in exp_ids_set else "practice", found[sid])
                for sid in found
            }
            practice_trials = (
                build_random_practice_trials(
                    self.all_ids, self.cfg["pairs"], self.cfg.get("practice_extra_ids", []),
                    PRACTICE_N, items_by_id, self.rng)
                if USE_PRACTICE else []
            )
            test_trials = [(items_by_id[a], items_by_id[b])
                           for a, b in order_trials_pairs(self.cfg["pairs"], self.rng)]

            plan.append({"pos": pos, "name": name, "mode": mode,
                         "practice": practice_trials, "trials": test_trials})
        return plan

    def _write_design(self):
        append_row_safely(self.design_path, DESIGN_COLUMNS)
        for b in self.plan:
            for phase, trials in (("practice", b["practice"]), ("test", b["trials"])):
                for i, (first, second) in enumerate(trials, 1):
                    append_row_safely(self.design_path, [
                        self.participant, self.age, self.sex, self.level, self.parameter,
                        b["pos"], b["name"], phase, i,
                        first.path.name, second.path.name,
                        first.id, second.id,
                        self._mini_block(phase, i), self._delta(first.id, second.id)])

    def _mini_block(self, phase, trial_in_block):
        return (trial_in_block - 1) // MINI_BLOCK_SIZE + 1 if phase == "test" else ""

    def _delta(self, first_id, second_id):
        return _delta(first_id, second_id)

    # ---------- screens & intro ----------
    def show_title_screen(self):
        if self.beep_path not in self.sounds:
            self.sounds[self.beep_path] = self._prepare_audio(self.beep_path)
        beep = self.sounds[self.beep_path]
        if beep is None:
            raise SystemExit(f"{BEEP_FILE} has no audio track.")

        self.draw_text("Réglage du volume sonore\n\n"
                       "Vous allez entendre un bip.\n"
                       "Ajustez le volume de votre appareil à un niveau confortable.\n\n"
                       "Barre d'espace : réécouter le bip\n"
                       "Entrée : continuer")
        pygame.event.clear()
        pygame.time.wait(500)
        beep.play()
        try:
            while True:
                for e in self.pump():
                    if e.key == pygame.K_SPACE:
                        beep.stop()
                        beep.play()
                    elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        return
                self.clock.tick(60)
        finally:
            beep.stop()

    def show_instructions(self, instructions):
        pages = [instructions] if isinstance(instructions, str) else instructions
        for i, page in enumerate(pages):
            footer = ("Pressez la barre d'espace pour continuer"
                      if i < len(pages) - 1
                      else "Pressez la barre d'espace pour commencer")
            self.wait_space(f"{page}\n\n{footer}")

    def _prepare_clip(self, path, mode):
        if path is None or not path.is_file():
            return None
        if mode in ("audio", "both") and path not in self.sounds:
            self.sounds[path] = self._prepare_audio(path)
        if mode in ("video", "both") and path not in self.video_info:
            self.video_info[path] = self._prepare_video(path)
        return path

    def _find_volume_stem(self, stem, mode):
        """Find `stem` (str) in VOLUME_ROOT (matching mode's extension preference) and prepare it."""
        if not isinstance(stem, str) or not stem or not VOLUME_ROOT.is_dir():
            return None
        pat = re.compile(rf"^{re.escape(stem)}$", re.IGNORECASE)
        ext_rank = (
            {".wav": 0} if mode == "audio"
            else {".mp4": 0} if mode == "video"
            else {".mp4": 0, ".wav": 1}
        )
        matches = [
            p for p in sorted(VOLUME_ROOT.iterdir())
            if p.is_file() and pat.match(p.stem)
        ]
        if not matches:
            return None
        matches.sort(key=lambda p: (ext_rank.get(p.suffix.lower(), 9), p.name.lower()))
        return self._prepare_clip(matches[0], mode)

    def _example_clip_for_block(self, block_name, mode, found):
        """Return a prepared example Path for the current parameter and block."""
        ex_id = intro_texts.EXAMPLE_ID.get(self.parameter)
        if ex_id is None or not found:
            return None

        prefix = self.cfg["prefix"]
        folder = next(iter(found.values())).parent
        sample_ext = next(iter(found.values())).suffix.lower()
        b_lower = block_name.lower()
        path = None

        if self.parameter == "synch":
            vol_entry = getattr(intro_texts, "SYNCH_VOLUME_EXAMPLES", {}).get(b_lower)
            normal_stem = vol_entry[0] if isinstance(vol_entry, tuple) else vol_entry
            if normal_stem:
                path = self._find_volume_stem(normal_stem, mode)

        if path is None and self.parameter == "speed" and mode in ("audio", "both") and b_lower in ("audio", "audiovisual"):
            target_ext = ".wav" if mode == "audio" else ".mp4"
            pat = re.compile(rf"^{re.escape(prefix)}_{ex_id}_step$", re.IGNORECASE)
            for p in sorted(folder.iterdir()):
                if p.is_file() and p.suffix.lower() == target_ext and pat.match(p.stem):
                    path = p
                    break

        if path is None and self.parameter == "speed" and b_lower in ("step", "osc", "bpf"):
            pat = re.compile(rf"^{re.escape(prefix)}_{ex_id}_{re.escape(b_lower)}$", re.IGNORECASE)
            preferred = [p for p in sorted(folder.iterdir()) if p.is_file() and pat.match(p.stem) and p.suffix.lower() == sample_ext]
            fallback = [p for p in sorted(folder.iterdir()) if p.is_file() and pat.match(p.stem)]
            path = (preferred or fallback or [None])[0]

        if path is None:
            path = found.get(ex_id)

        if path is None:
            pat = re.compile(rf"^{re.escape(prefix)}_{ex_id}(?:_.*)?$", re.IGNORECASE)
            for p in sorted(folder.iterdir()):
                if p.is_file() and pat.match(p.stem):
                    path = p
                    break

        return self._prepare_clip(path, mode)

    def show_intro_presentation(self):
        param_intro_tpl = intro_texts.PARAMETER_INTRO.get(self.parameter)
        n_blocks = len(self.plan)
        n_trials = len(self.plan[0]["trials"]) if self.plan else 0

        if param_intro_tpl:
            intro_text = param_intro_tpl.format(n_blocks=n_blocks, n_trials=n_trials)
            self.wait_space(f"{intro_text}\n\nPressez la barre d'espace pour continuer")

        raw_block_texts = intro_texts.BLOCK_TEXTS.get(self.parameter, {})
        block_texts_lower = {k.lower(): v for k, v in raw_block_texts.items()}
        plan_names = [b["name"] for b in self.plan]
        plan_lower_map = {n.lower(): n for n in plan_names}

        modality_order = [n.lower() for n in intro_texts.BLOCK_INTRO_ORDER]
        strategy_order = [
            n.lower()
            for n in getattr(intro_texts, "STRATEGY_INTRO_ORDER", {}).get(self.parameter, [])
        ]

        ordered_names = []
        for target in modality_order + strategy_order:
            if target in plan_lower_map and target in block_texts_lower:
                actual = plan_lower_map[target]
                if actual not in ordered_names:
                    ordered_names.append(actual)

        for actual in plan_names:
            if actual not in ordered_names and actual.lower() in block_texts_lower:
                ordered_names.append(actual)

        for b_name in ordered_names:
            title, desc = block_texts_lower[b_name.lower()]
            mode, found = self.locate(b_name)
            ex_path = self._example_clip_for_block(b_name, mode, found)

            b_lower = b_name.lower()
            use_slowmo_seq = (
                self.parameter == "synch"
                and b_lower in getattr(intro_texts, "SYNCH_SLOWMO_BLOCKS", set())
            )
            slowmo_note = getattr(intro_texts, "SYNCH_SLOWMO_EXAMPLE_NOTE", "")
            full_desc = f"{desc}\n\n{slowmo_note}" if (use_slowmo_seq and slowmo_note) else desc

            self.wait_space(
                f"{title}\n\n{full_desc}\n\n"
                "Pressez la barre d'espace pour voir/écouter l'exemple"
            )

            if use_slowmo_seq:
                vol_pair = getattr(intro_texts, "SYNCH_VOLUME_EXAMPLES", {}).get(b_lower)
                normal_stem, half_stem = vol_pair if isinstance(vol_pair, tuple) else (vol_pair, None)
                normal_path = self._find_volume_stem(normal_stem, mode) or ex_path
                half_path = self._find_volume_stem(half_stem, mode)

                if normal_path is not None:
                    self.play_clip(normal_path, mode)
                if normal_path is not None and half_path is not None:
                    self.screen.fill((0, 0, 0))
                    pygame.display.flip()
                    self.wait_ms(ISI_MS)
                if half_path is not None:
                    self.play_clip(half_path, mode)

                if normal_path is not None or half_path is not None:
                    while True:
                        self.draw_text(
                            f"{title}\n\n{full_desc}\n\n"
                            "1 : revoir à vitesse normale\n"
                            "2 : revoir à demi-vitesse\n"
                            "Barre d'espace : continuer"
                        )
                        pygame.event.clear()
                        choice = None
                        while choice is None:
                            for e in self.pump():
                                if e.key in (pygame.K_1, pygame.K_KP1) or e.unicode == "1":
                                    choice = normal_path
                                    break
                                if e.key in (pygame.K_2, pygame.K_KP2) or e.unicode == "2":
                                    choice = half_path
                                    break
                                if e.key == pygame.K_SPACE:
                                    choice = "continue"
                                    break
                            else:
                                self.clock.tick(60)
                        if choice == "continue":
                            break
                        if choice is not None:
                            self.play_clip(choice, mode)
            elif ex_path is not None:
                while True:
                    self.play_clip(ex_path, mode)
                    self.draw_text(
                        f"{title}\n\n{full_desc}\n\n"
                        "Barre d'espace : réécouter / revoir l'exemple\n"
                        "Entrée : passer à la suite"
                    )
                    pygame.event.clear()
                    replay = False
                    while True:
                        for e in self.pump():
                            if e.key == pygame.K_SPACE:
                                replay = True
                                break
                            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                                replay = False
                                break
                        else:
                            self.clock.tick(60)
                            continue
                        break
                    if not replay:
                        break

        self.show_instructions(self.cfg["instructions"])

    def ask_sense_reliance(self):
        x0, x1 = int(self.W * 0.15), int(self.W * 0.85)
        y = int(self.H * 0.58)
        value = 50
        dragging = False
        small = pygame.font.SysFont("helveticaneue,helvetica,arial", 32)

        def x_of(v):
            return x0 + (x1 - x0) * v / 100

        def v_of(x):
            return int(round(min(max((x - x0) / (x1 - x0), 0), 1) * 100))

        pygame.mouse.set_visible(True)
        pygame.event.clear()
        try:
            while True:
                for e in pygame.event.get():
                    if e.type == pygame.QUIT:
                        raise Abort
                    if e.type == pygame.KEYDOWN:
                        if e.key == pygame.K_ESCAPE:
                            raise Abort
                        step = 10 if e.mod & pygame.KMOD_SHIFT else 1
                        if e.key == pygame.K_LEFT:
                            value = max(0, value - step)
                        elif e.key == pygame.K_RIGHT:
                            value = min(100, value + step)
                        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            return value
                    elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                        if abs(e.pos[1] - y) < 40:
                            dragging = True
                            value = v_of(e.pos[0])
                    elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                        dragging = False
                    elif e.type == pygame.MOUSEMOTION and dragging:
                        value = v_of(e.pos[0])

                self.screen.fill((0, 0, 0))
                lines = SLIDER_QUESTION.split("\n")
                lh = self.font.get_linesize()
                for i, ln in enumerate(lines):
                    s = self.font.render(ln, True, (255, 255, 255))
                    self.screen.blit(s, ((self.W - s.get_width()) // 2, int(self.H * 0.15) + i * lh))
                pygame.draw.line(self.screen, (200, 200, 200), (x0, y), (x1, y), 4)
                for xt in (x0, x1):
                    pygame.draw.line(self.screen, (200, 200, 200), (xt, y - 15), (xt, y + 15), 4)
                pygame.draw.circle(self.screen, (90, 170, 255), (int(x_of(value)), y), 16)
                for text, xt in ((SLIDER_LEFT, x0), (SLIDER_RIGHT, x1)):
                    s = self.font.render(text, True, (255, 255, 255))
                    self.screen.blit(s, (xt - s.get_width() // 2, y + 40))
                hint = small.render("Flèches gauche / droite ou souris pour déplacer le curseur.   "
                                    "Entrée pour valider.", True, (140, 140, 140))
                self.screen.blit(hint, ((self.W - hint.get_width()) // 2, int(self.H * 0.88)))
                pygame.display.flip()
                self.clock.tick(60)
        finally:
            pygame.mouse.set_visible(False)

    def save_sense(self, value):
        if not self.sense_path.exists():
            append_row_safely(self.sense_path, ["participant", "age", "sex", "level", "parameter",
                                                "sense_reliance_0audio_100visual",
                                                "timestamp"])
        append_row_safely(self.sense_path, [self.participant, self.age, self.sex, self.level,
                                            self.parameter, value,
                                            datetime.now().isoformat(timespec="seconds")])

    # ---------- stimulus preparation ----------
    def _prepare_audio(self, path):
        if wav_is_usable_directly(path):
            return pygame.mixer.Sound(str(path))
        if not has_audio_stream(self.ffmpeg, path):
            if ALLOW_MISSING_AUDIO:
                print(f"[warning] no audio track in {path}; it will play silently")
                return None
            raise SystemExit(f"No audio track found in: {path}\n"
                             "Re-export it with audio (needed for the audiovisual block), "
                             "or set ALLOW_MISSING_AUDIO = True to play it silently.")
        out = Path(self.tmpdir.name) / f"clip_{len(self.sounds)}.wav"
        res = run_quiet([self.ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-i", str(path), "-vn",
                         "-ac", "2", "-ar", str(MIXER_FREQ), "-acodec", "pcm_s16le", str(out)],
                        capture_output=True, text=True, errors="replace", timeout=120)
        if res.returncode != 0:
            raise SystemExit(f"ffmpeg could not extract the audio of {path}:\n{res.stderr[-400:]}")
        return pygame.mixer.Sound(str(out))

    def _prepare_video(self, path):
        w, h, fps = probe_video(self.ffmpeg, path)
        scale = min(self.W / w, self.H / h)
        nw = max(2, int(w * scale) // 2 * 2)
        nh = max(2, int(h * scale) // 2 * 2)
        return {"w": nw, "h": nh, "fps": min(fps, MAX_PLAY_FPS)}
    
    def prepare(self):
        todo = []
        for block in self.plan:
            files = set()
            for trial in block["practice"] + block["trials"]:
                files.update(item.path for item in trial)
            todo += [(block["mode"], f) for f in sorted(files)]

        log = self.results_dir / "prepare_log.txt"
        log.write_text("", encoding="utf-8")
        for n, (mode, f) in enumerate(todo, 1):
            self.draw_text(f"Preparing stimuli… {n}/{len(todo)}")
            self.pump()
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"{n}/{len(todo)} {mode} {f}\n")
            if mode in ("audio", "both") and f not in self.sounds:
                self.sounds[f] = self._prepare_audio(f)
            if mode in ("video", "both") and f not in self.video_info:
                self.video_info[f] = self._prepare_video(f)

    # ---------- drawing / input ----------
    def wrap(self, text):
        words, lines, cur = text.split(" "), [], ""
        for w in words:
            test = (cur + " " + w).strip()
            if self.font.size(test)[0] <= self.W * 0.8:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        return lines

    def _blit_trial_counter(self):
        if not self.trial_open or not self.cur or self.cur["phase"] != "test":
            return
        total = len(self.block["trials"])
        surf = self.counter_font.render(f"{self.cur['trial']}/{total}", True, (180, 180, 180))
        self.screen.blit(surf, (self.W - surf.get_width() - 30,
                                self.H - surf.get_height() - 20))

    def draw_text(self, text):
        self.screen.fill((0, 0, 0))
        lines = []
        for para in text.split("\n"):
            lines += self.wrap(para) if para else [""]
        lh = self.font.get_linesize()
        y = (self.H - lh * len(lines)) // 2
        for ln in lines:
            surf = self.font.render(ln, True, (255, 255, 255))
            self.screen.blit(surf, ((self.W - surf.get_width()) // 2, y))
            y += lh
        self._blit_trial_counter()
        pygame.display.flip()
        
    def draw_big(self, text):
        self.screen.fill((0, 0, 0))
        surf = self.big_font.render(text, True, (255, 255, 255))
        self.screen.blit(surf, ((self.W - surf.get_width()) // 2,
                                (self.H - surf.get_height()) // 2))
        self._blit_trial_counter()
        pygame.display.flip()

    def pump(self):
        keys = []
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                raise Abort
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    raise Abort
                keys.append(e)
        return keys

    def wait_space(self, text):
        self.draw_text(text)
        pygame.event.clear()
        while True:
            if any(e.key == pygame.K_SPACE for e in self.pump()):
                return
            self.clock.tick(60)

    def wait_ms(self, ms):
        end = time.perf_counter() + ms / 1000
        while time.perf_counter() < end:
            self.pump()
            self.clock.tick(120)

    # ---------- playback ----------
    def play_clip(self, file, mode, label=None):
        use_video = mode in ("video", "both")
        use_audio = mode in ("audio", "both") and self.sounds.get(file) is not None
        proc = reader = channel = None
        stop, done = threading.Event(), threading.Event()
        q = queue.Queue(maxsize=QUEUE_FRAMES)

        try:
            self.screen.fill((0, 0, 0))
            if use_video:
                info = self.video_info[file]
                fps, nw, nh = info["fps"], info["w"], info["h"]
                frame_bytes = nw * nh * 3
                pos = ((self.W - nw) // 2, (self.H - nh) // 2)
                proc = popen_quiet(
                    [self.ffmpeg, "-nostdin", "-loglevel", "error", "-i", str(file), "-an",
                     "-vf", f"fps={fps:.6f},scale={nw}:{nh}:flags=lanczos+accurate_rnd+full_chroma_int",
                     "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    bufsize=frame_bytes * 2)
                reader = threading.Thread(target=frame_reader,
                                          args=(proc, frame_bytes, q, stop, done),
                                          daemon=True)
                reader.start()

                t_wait = time.perf_counter()
                while (q.qsize() < PREBUFFER_FRAMES and not done.is_set()
                       and time.perf_counter() - t_wait < 3):
                    self.pump()
                    time.sleep(0.005)
                try:
                    first = q.get(timeout=2)
                except queue.Empty:
                    raise SystemExit(f"Could not decode video: {file}")
                self.screen.blit(pygame.image.frombuffer(first, (nw, nh), "RGB"), pos)
            else:
                fps = 25.0
                font = self.big_font if label else self.font
                surf = font.render(label or "+", True, (255, 255, 255))
                self.screen.blit(surf, ((self.W - surf.get_width()) // 2,
                                        (self.H - surf.get_height()) // 2))
            pygame.display.flip()

            if use_audio:
                channel = pygame.mixer.Channel(0)
                channel.play(self.sounds[file])
            t0 = time.perf_counter()
            frame_idx = 0
            video_done = not use_video

            while True:
                self.pump()
                audio_done = (channel is None) or (not channel.get_busy())
                if not video_done:
                    target = int((time.perf_counter() - t0) * fps)
                    data = None
                    while frame_idx < target:
                        try:
                            data = q.get_nowait()
                            frame_idx += 1
                        except queue.Empty:
                            break
                    if data is not None:
                        self.screen.blit(pygame.image.frombuffer(data, (nw, nh), "RGB"), pos)
                        pygame.display.flip()
                    elif done.is_set() and q.empty():
                        video_done = True
                if video_done and audio_done:
                    break
                self.clock.tick(240)
        finally:
            stop.set()
            if proc is not None:
                proc.kill()
                proc.wait()
            if reader is not None:
                reader.join(timeout=1)
            if channel is not None:
                channel.stop()

    # ---------- responses ----------
    def get_choice(self):
        self.draw_text(f"{self.cfg['question']}\n\n"
                       f"1 = {CHOICE_LABELS[1]}          2 = {CHOICE_LABELS[2]}")
        pygame.event.clear()
        t_start = time.perf_counter()
        while True:
            for e in self.pump():
                if e.unicode in ("1", "2"):
                    return int(e.unicode), time.perf_counter() - t_start
            self.clock.tick(120)

    def ask_continue_practice(self, done):
        self.draw_text(f"{done} essais d'entraînement effectués.\n\n"
                       "Pour faire un autre essai d'entraînement,\nappuyez sur la barre d'espace.\n\n"
                       "Pour passer aux essais expérimentaux,\nappuyez sur Entrée.")
        pygame.event.clear()
        while True:
            for e in self.pump():
                if e.key == pygame.K_SPACE:
                    return True
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    return False
            self.clock.tick(60)

    # ---------- trial / main flow ----------
    def run_trial(self, trial, phase, idx):
        first, second = trial
        mode = self.block["mode"]
        if phase == "test":
            self.trial_global += 1
        self.cur = {"phase": phase, "trial": idx, "first": first, "second": second,
                    "global": self.trial_global if phase == "test" else ""}
        self.trial_open = True

        self.draw_text("+")
        self.wait_ms(ITI_MS)
        self.draw_big("1")
        self.wait_ms(CUE_MS)
        self.play_clip(first.path, mode, "1")
        self.draw_text("+")
        self.wait_ms(ISI_MS)
        self.draw_big("2")
        self.wait_ms(CUE_MS)
        self.play_clip(second.path, mode, "2")
        response, rt = self.get_choice()

        self.save(response, "completed", rt)
        self.trial_open = False

    def run(self):
        try:
            self.prepare()
            self.show_title_screen()
            self.show_intro_presentation()
            n_blocks = len(self.plan)
            for bi, block in enumerate(self.plan):
                self.block = block
                if block["practice"]:
                    self.wait_space("PHASE EXPERIMENTALE\n\n"f"Bloc {bi + 1} sur {n_blocks}.\n\n"
                                    "Commencez par un entraînement pour vous familiariser avec la tâche. "
                                    "Il ne fait pas partie du test.\n\n"
                                    f"Après au moins {PRACTICE_MIN} essais, vous pourrez passer aux essais "
                                    "expérimentaux.\n\n"
                                    "Appuyez sur la barre d'espace pour commencer l'entraînement.")
                    n_practice = len(block["practice"])
                    for i, trial in enumerate(block["practice"], 1):
                        self.run_trial(trial, "practice", i)
                        if PRACTICE_MIN <= i < n_practice and not self.ask_continue_practice(i):
                            break
                    self.wait_space("L'entraînement est terminé.\n\nLa série de tests commence maintenant.\n\n"
                                    "Appuyez sur la barre d'espace pour continuer.")
                else:
                    self.wait_space("PHASE EXPÉRIMENTALE\n\n"f"Bloc {bi + 1} sur {n_blocks}.\n\n"
                                    "Appuyez sur la barre d'espace pour commencer.")

                for i, trial in enumerate(block["trials"], 1):
                    self.run_trial(trial, "test", i)

                if bi < n_blocks - 1:
                    self.wait_space(f"Le bloc {bi + 1} sur {n_blocks} est terminé.\n\n"
                                    "Faites une petite pause. Appuyez sur la barre d'espace pour continuer.")
                else:
                    self.save_sense(self.ask_sense_reliance())
            self.wait_space("L'expérience est terminée. Merci ! Appuyez sur la barre d'espace pour quitter.")

        except Abort:
            pass
        finally:
            self.shutdown()

    # ---------- saving / shutdown ----------
    def save(self, response, status, rt=None):
        c = self.cur
        first, second = c["first"], c["second"]
        chosen = first if response == 1 else second if response == 2 else None
        append_row_safely(self.out_path, [
            self.participant, self.age, self.sex, self.level, self.parameter,
            self.block["name"], c["phase"], first.path.name, second.path.name,
            pair_label(first, second), response, chosen.path.name if chosen else "", status,
            self.block["pos"], c["trial"], c["global"],
            "" if rt is None else f"{rt:.3f}",
            datetime.now().isoformat(timespec="seconds"),
            first.id, second.id,
            chosen.id if chosen else "", chosen.role if chosen else "",
            self._mini_block(c["phase"], c["trial"]), self._delta(first.id, second.id)])

    def shutdown(self):
        try:
            if self.trial_open and self.cur is not None:
                self.save("", "aborted")
                self.trial_open = False
        except Exception:
            pass
        try:
            pygame.mixer.stop()
            pygame.quit()
        except Exception:
            pass
        try:
            self.tmpdir.cleanup()
        except Exception:
            pass


def main(experiment_cls):
    ap = argparse.ArgumentParser()
    ap.add_argument("--participant", required=True)
    ap.add_argument("--age", required=True)
    ap.add_argument("--sex", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--parameter", required=True, type=str.lower, choices=sorted(PARAMETERS),
                    help="synch = temporal alignment (knee flexion / racket head); "
                         "speed = racket-head speed at impact")
    ap.add_argument("--start-block", type=str.lower, default=None,
                    help="block to run first (the others stay in random order)")
    ap.add_argument("--seed", type=int, default=None, help="optional, for reproducible order")
    args = ap.parse_args()

    valid = [n.lower() for n in experiment_cls.block_names(args.parameter)]
    if args.start_block and args.start_block not in valid:
        ap.error(f"--start-block for '{args.parameter}' must be one of: {', '.join(valid)}")

    experiment_cls(args.participant, args.age, args.sex, args.level,
                   args.parameter, args.seed, args.start_block).run()