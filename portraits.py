from pathlib import Path
import base64
import os
import random
import re

import requests

SCENES = {
    "кафе": "in a cozy cafe by a rainy window, holding a cup",
    "море": "walking along the seaside at sunset, hair flowing in the breeze",
    "ночь": "on a city street at night, neon reflections, looking over her shoulder",
    "сад": "in a sunny rose garden, smiling, dappled light",
    "снег": "in a snowy park, wool coat and scarf, soft snowflakes",
}


def generate(scene=""):
    account = os.getenv("CF_ACCOUNT_ID", "")
    token = os.getenv("CF_API_TOKEN")
    if not token or not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        return None
    setting = SCENES.get(scene.lower(), scene) if scene else random.choice(list(SCENES.values()))
    prompt = ("Draw a new anime illustration of the same adult Mira as in image 0. "
              "Match her oval face, tapered chin, almond-shaped sky blue eyes, lashes, "
              "long snow white hair, side fringe and silver crescent hair clip exactly. "
              "18-year-old adult woman, 165 cm, 50 kg, slim build, natural B cup proportions. "
              "Use the reference for identity and drawing style only. Change framing, pose, "
              "outfit and location according to the scene: " + setting + ". "
              "Keep her adult, fully clothed, single subject, hand-drawn anime only. "
              "Fine clean lines, detailed irises, soft cel shading, coherent lighting, no lettering.")
    try:
        response = requests.post(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-2-klein-4b",
            headers={"Authorization": f"Bearer {token}"},
            data={"prompt": prompt, "width": 896, "height": 1152},
            files={"input_image_0": ("mira.jpg", Path(__file__).with_name("reference.jpg").read_bytes(), "image/jpeg")}, timeout=60)
        response.raise_for_status()
        image = base64.b64decode(response.json()["result"]["image"], validate=True)
        if image.startswith((b"\xff\xd8\xff", b"\x89PNG")) and len(image) < 10_000_000:
            return image
    except (OSError, requests.RequestException, ValueError, TypeError, KeyError):
        pass
    return None
