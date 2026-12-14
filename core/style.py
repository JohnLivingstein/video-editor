"""Style profiles: the schema, `check-style` and `new-style`.

A profile is a folder styles/<name>/ with style.md, config.yaml and examples/.
SCHEMA below lists every key a profile's config.yaml must have. When a later
phase needs a new editorial setting, add it here and to the profiles.
"""
import re
import shutil
from pathlib import Path

from core.config import ROOT, folder, load_config, load_yaml

NUM = (int, float)


def _fps(value):
    """fps is a positive number or the word "source"."""
    if value == "source" or (isinstance(value, NUM) and not isinstance(value, bool) and value > 0):
        return None
    return 'must be a positive number or "source"'


def _range(value):
    """A [low, high] pair of numbers."""
    ok = (isinstance(value, list) and len(value) == 2
          and all(isinstance(v, NUM) for v in value) and value[0] <= value[1])
    return None if ok else "must be two numbers like [3, 5]"


def _color(value):
    """A hex color like "#FFFFFF"."""
    ok = isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value)
    return None if ok else 'must be a hex color in quotes like "#FFFFFF"'


# What each leaf means:
#   a type or tuple of types -> the value must be of that type
#   a list                   -> the value must be one of these choices
#   a function               -> returns an error message, or None if the value is fine
SCHEMA = {
    "format": {"width": int, "height": int, "fps": _fps},
    "pacing": {"new_thing_every_s": _range},
    "silence": {"threshold_db": NUM, "min_duration_s": NUM},
    "cuts": {"padding_ms": NUM, "audio_fade_ms": NUM, "keep_setup_s": NUM},
    "audio": {
        "game_volume": NUM,
        "ducking": {"enabled": bool, "amount_db": NUM},
    },
    "matching": {"unsure_below": NUM},
    "overlay": {
        "position": ["upper-center", "center", "lower-center"],
        "max_width_pct": NUM,
        "animation": str,
        "animation_params": dict,   # free-form: depends on the animation
        "hold_after_read_s": NUM,
        "min_duration_s": NUM,
    },
    "zoom": {"enabled": bool, "max_zoom": NUM, "ease_s": NUM,
             "scaling": ["nearest", "bilinear", "bicubic"]},
    "callouts": {
        "enabled": bool, "font": str, "font_weight": str, "font_size": int,
        "color": _color, "outline_color": _color, "outline_px": NUM,
        "position": ["top-center", "center", "bottom-center"],
        "max_lines": int, "max_words_per_line": int,
    },
    "chapters": {"enabled": bool},
    "filmora_export": {"enabled": bool},
    "claude": {"cutlist_model": (str, type(None))},
}


def _type_name(t) -> str:
    types = t if isinstance(t, tuple) else (t,)
    if types == NUM:
        return "a number"
    names = {int: "a whole number", float: "a number", str: "text", bool: "true or false",
             dict: "a group of settings", type(None): "null"}
    return " or ".join(dict.fromkeys(names.get(x, x.__name__) for x in types))


def _check(schema: dict, data, prefix: str, errors: list[str]) -> None:
    """Compare one level of a profile config against the schema (recursive)."""
    if not isinstance(data, dict):
        errors.append(f"{prefix or 'config.yaml'}: should be a group of settings")
        return
    for key in data:
        if key not in schema:
            errors.append(f"unknown key: {prefix}{key}")
    for key, rule in schema.items():
        name = f"{prefix}{key}"
        if key not in data:
            errors.append(f"missing key: {name}")
            continue
        value = data[key]
        if isinstance(rule, dict):
            _check(rule, value, name + ".", errors)
        elif isinstance(rule, list):
            if value not in rule:
                errors.append(f"{name}: {value!r} is not one of {rule}")
        elif callable(rule) and not isinstance(rule, type):
            problem = rule(value)
            if problem:
                errors.append(f"{name}: {problem} (got {value!r})")
        else:
            # bool is technically an int in Python; don't accept true/false as a number.
            wrong_bool = isinstance(value, bool) and rule is not bool and bool not in (
                rule if isinstance(rule, tuple) else ())
            if wrong_bool or not isinstance(value, rule):
                errors.append(f"{name}: should be {_type_name(rule)} (got {value!r})")


def profile_dir(name: str) -> Path:
    return folder(load_config(), "styles") / name


def check_profile(name: str) -> tuple[list[str], list[str]]:
    """Validate styles/<name>/. Returns (errors, warnings); no errors = valid."""
    errors: list[str] = []
    warnings: list[str] = []
    pdir = profile_dir(name)
    if not pdir.is_dir():
        return [f"profile folder not found: {pdir}"], warnings

    style_md = pdir / "style.md"
    if not style_md.is_file() or not style_md.read_text(encoding="utf-8").strip():
        errors.append("style.md is missing or empty")

    cfg_path = pdir / "config.yaml"
    if not cfg_path.is_file():
        errors.append("config.yaml is missing")
        return errors, warnings
    try:
        data = load_yaml(cfg_path)
    except Exception as e:  # a YAML typo: show where
        errors.append(f"config.yaml can't be read: {e}")
        return errors, warnings
    _check(SCHEMA, data, "", errors)

    # Things that don't block the early phases, but that you should know about.
    font = data.get("callouts", {}).get("font") if isinstance(data.get("callouts"), dict) else None
    if isinstance(font, str) and not (ROOT / font).is_file():
        warnings.append(f"callout font not found: {font} (needed from Phase 5; "
                        "put the .ttf in fonts/ and set callouts.font)")
    examples = pdir / "examples"
    count = len([p for p in examples.glob("*") if p.suffix in (".txt", ".md")
                 and p.name != "README.md"]) if examples.is_dir() else 0
    if count < 2:
        warnings.append(f"examples/ has {count} transcript(s); 2-3 make Claude's cuts better")
    return errors, warnings


def print_check(name: str) -> bool:
    """`check-style` command. Prints the result; returns True if valid."""
    errors, warnings = check_profile(name)
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        print(f"Profile '{name}' has {len(errors)} problem(s).")
        return False
    print(f"Profile '{name}' is valid.")
    return True


def new_style(name: str, source: str) -> bool:
    """`new-style` command: copy styles/<source>/ to styles/<name>/."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        print("Style names can only use letters, numbers, - and _.")
        return False
    src, dst = profile_dir(source), profile_dir(name)
    if not src.is_dir():
        print(f"Can't find the profile to copy from: {src}")
        return False
    if dst.exists():
        print(f"A profile named '{name}' already exists: {dst}")
        return False
    shutil.copytree(src, dst)
    md = dst / "style.md"
    if md.is_file():
        text = md.read_text(encoding="utf-8")
        md.write_text(text.replace(f"# Style: {source}", f"# Style: {name}", 1), encoding="utf-8")
    print(f"Created {dst}")
    print("Next: edit its style.md and config.yaml, then run:")
    print(f"  python pipeline.py check-style {name}")
    return True
