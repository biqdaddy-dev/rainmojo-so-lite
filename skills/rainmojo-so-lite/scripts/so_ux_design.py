"""Self-contained design previews with a scoped stylesheet and an offline state machine."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isolated_mode  # noqa: F401


import hashlib
import re
from so_ux_templates import COPY, PAGE, labels


def luminance(color):
    if not re.fullmatch("#[a-fA-F0-9]{6}", color):
        raise ValueError()
    rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return sum(
        w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        for v, w in zip(rgb, (0.2126, 0.7152, 0.0722))
    )


def contrast(first, second):
    dark, light = sorted([luminance(first), luminance(second)])
    return (light + 0.05) / (dark + 0.05)


STYLES = {
    "clay": {
        "name": "NARA",
        "paper": "#fff8ee",
        "ink": "#382519",
        "accent": "#9d391f",
        "font": "Georgia",
    },
    "moon": {
        "name": "NARA",
        "paper": "#101e30",
        "ink": "#fff6df",
        "accent": "#bde4d1",
        "font": "Trebuchet MS",
    },
}


def tokens(guide):
    colors = {key: guide[key] for key in ("paper", "ink", "accent")}
    if min(contrast(colors["paper"], colors[k]) for k in ("ink", "accent")) < 4.5:
        raise ValueError()
    if not re.fullmatch("[ A-Za-z0-9-]{1,36}", guide["font"]):
        raise ValueError()
    if not re.fullmatch(r"[a-zA-Z\u0e01-\u0e59 .-]{1,48}", guide["name"]):
        raise ValueError()
    return dict(
        colors, name=guide["name"], font=guide["font"], gap="1rem", target="3rem"
    )


def prototype(data):
    if data.get("baseline_pass") is True and data.get("alternative") is not True:
        return {"status": "KEEP", "choices": []}
    lang = data.get("lang", "th")
    kind = data.get("kind", "service")
    if lang not in ("th", "en") or kind not in COPY:
        raise ValueError()
    options = STYLES
    if data.get("brand_conflict"):
        return {"status": "blocked", "reason": "Resolve conflicting instructions"}
    if "guide" in data:
        guide = data["guide"]
        if (
            guide.get("source") not in ("brand.md", "brand-guidelines.md", "owner")
            or guide.get("confirmed") is not True
        ):
            return {"status": "blocked", "reason": "Confirm guide with owner"}
        options = {"guided": guide}
    elif "choice" in data:
        options = {data["choice"]: STYLES[data["choice"]]}
    samples = []
    for key, guide in options.items():
        style = tokens(guide)
        doc = render(kind, lang, key, style)
        samples.append(
            {
                "id": key,
                "tokens": style,
                "html": doc,
                "sha256": hashlib.sha256(doc.encode()).hexdigest(),
                "source": guide.get("source", "fictional"),
                "states": ["empty", "loading", "error", "success", "disabled"],
            }
        )
    return {
        "status": "choose_brand" if len(samples) == 2 else "preview",
        "choices": samples,
        "scope": "#so-preview",
        "mock": True,
        "handoff": "Local example only. Review copy, rights and accessibility.",
        "change": "Add isolated preview component. No host theme changes.",
        "rollback": "Discard preview. For integration, restore only approved component IDs from the verified snapshot.",
    }


def render(kind, lang, key, style):
    en = lang == "en"
    product = kind == "product"

    def t(th, english):
        return english if en else th

    label, title, intro, field, first, second, action = COPY[kind][int(en)]
    a, b = {"product": (580, 880), "hotel": (2850, 3150), "service": (1250, 1250)}.get(
        kind, (0, 0)
    )
    moon = key == "moon"
    palette = (
        ("#193a50", "#f1e0ae", "#6ca7a9", "#336677", "#214a64", "#112938")
        if moon
        else ("#ffdfba", "#fff0cc", "#d37147", "#ba5335", "#883c2c", "#472530")
    )
    return PAGE.substitute(
        **style,
        lang=lang,
        mode=key,
        label=label,
        title=title.replace("\n", "<br>"),
        flat=title.replace("\n", " "),
        intro=intro,
        field=field,
        first=first,
        second=second,
        a=a,
        b=b,
        action=action,
        shipping=50 if product else 0,
        **labels(t, product, bool(a)),
        sky=palette[0],
        sun=palette[1],
        far=palette[2],
        mid=palette[3],
        near=palette[4],
        land=palette[5],
    )
