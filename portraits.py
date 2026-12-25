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
    setting = SCENES[scene] if scene else random.choice(list(SCENES.values()))
    prompt = ("Detailed hand-drawn anime portrait of Mira, mature 28-year-old woman, "
              "long snow white hair, sky blue eyes, silver crescent hair clip, "
              "fully dressed in a cobalt blue turtleneck sweater, warm smile, "
              "cinematic cel shading, " + setting)
    try:
        response = requests.post(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell",
            headers={"Authorization": f"Bearer {token}"},
            json={"prompt": prompt, "steps": 4}, timeout=60)
        response.raise_for_status()
        image = base64.b64decode(response.json()["result"]["image"], validate=True)
        if image.startswith((b"\xff\xd8\xff", b"\x89PNG")) and len(image) < 10_000_000:
            return image
    except (requests.RequestException, ValueError, TypeError, KeyError):
        pass
    return None
