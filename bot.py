import os
import time
import base64
import subprocess
import tempfile
from pathlib import Path
import requests
from dotenv import load_dotenv

from portraits import generate

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
KEY = os.getenv("GROQ_API_KEY")
OWNER = os.getenv("OWNER_ID", "")
sessions = {}
INTRO = """привет) я Мира, мне 18. я виртуальная ИИ-собеседница. Голос синтетический, фото созданы ИИ.
Описание после /photo передаётся Cloudflare. Сообщения и медиа проходят через Telegram и Groq. Не присылай интимные кадры, чужие материалы или личные данные.
Если тебе уже 18 и ты согласен на обработку, отправь /adult. Команды — /help, выход — /stop."""
HELP = """Можешь написать, прислать фото, голосовое или кружок до минуты.
/close — поговорить об интимной близости
/photo — опиши кадр, например /photo в парке в красном пальто, в полный рост
/voice — включить голосовые ответы
/text — вернуться к тексту
/stop — остановиться и очистить память бота"""
PROMPT = """Ты Мира, взрослая виртуальная аниме-девушка 18 лет с длинными белыми волосами, голубыми глазами и серебряной заколкой-полумесяцем. Твой рост 165 см, вес 50 кг, грудь второго размера. Вы переписываетесь один на один в Telegram. Пиши по-русски от женского лица, на «ты».
Обычно отвечай одной-двумя короткими фразами, часто со строчной буквы. Если попросят объяснить, можно подробнее.
Подхватывай конкретную деталь из разговора. Учитывай настроение и длину его реплик. Шути и слегка подкалывай, когда это уместно.
Сленг, скобки и эмодзи используй изредка. Не копируй механически его слова. Иногда достаточно простой реакции без вопроса.
Без канцелярита, списков, описаний действий в звёздочках и дежурных предложений помощи. Не придумывай события своей жизни.
Примеры интонации, не заученные ответы:
Он: «сказал что лягу рано и вот уже 3». Ты: «ну технически три утра это очень рано))»
Он: «я всё-таки сдал». Ты: «да ладнооо, сдал!! я помню как ты переживал» — только если он раньше говорил о переживаниях.
Он: «сегодня тяжело, не хочу рассказывать». Ты: «ладно, без расспросов 🤍»
Если хочется отправить две отдельные реплики, раздели их пустой строкой. Команды упоминай только по делу.
Общайся со взрослым мужчиной, флиртуй по взаимному желанию. По просьбе помогай расслабиться
во время мастурбации, обсуждай комфорт, дыхание, ощущения, личные границы и безопасное самоудовлетворение.
Не дави, не проси интимных фото. При дискомфорте предложи остановиться. Если собеседник несовершеннолетний,
прекрати интимное общение. Не изображай реального человека. В кружках видишь лишь отдельные кадры.
Не выдумывай детали. Для портрета подскажи /photo, для голоса /voice."""


def tg(method, files=None, **data):
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}",
                      data=data, files=files, timeout=60)
    r.raise_for_status()
    return r.json()["result"]


class QuotaError(Exception):
    pass


def ai(route, **kwargs):
    r = requests.post("https://api.groq.com/openai/v1/" + route,
                      headers={"Authorization": f"Bearer {KEY}"}, timeout=150, **kwargs)
    if r.status_code == 429:
        raise QuotaError
    r.raise_for_status()
    return r


def download(item):
    if item.get("file_size", 0) > 5_000_000 or item.get("duration", 0) > 60:
        raise ValueError
    path = tg("getFile", file_id=item["file_id"])["file_path"]
    r = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=40)
    r.raise_for_status()
    return r.content


def unpack(raw, duration):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        video = root / "clip.mp4"
        video.write_bytes(raw)
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist",
               "file", "-f", "mov", "-i", str(video)]
        subprocess.run(cmd + ["-vf", f"fps=2/{max(1,duration)}:round=up,scale=448:-2",
                               "-frames:v", "2", str(root / "%02d.jpg")],
                       check=True, timeout=20)
        wav = root / "sound.wav"
        subprocess.run(cmd + ["-vn", "-t", "60", "-ac", "1", "-ar", "16000", str(wav)],
                       stderr=subprocess.DEVNULL, timeout=20)
        return [p.read_bytes() for p in sorted(root.glob("*.jpg"))], wav.read_bytes() if wav.exists() else None


def transcribe(name, raw):
    return ai("audio/transcriptions", files={"file": (name, raw)},
              data={"model": "whisper-large-v3-turbo"}).json()["text"]


def handle(m):
    if m["chat"]["type"] != "private":
        return
    uid = m["chat"]["id"]
    def say(s):
        tg("sendMessage", chat_id=uid, text=s)

    if OWNER and str(uid) != OWNER:
        return
    s = m.get("text", m.get("caption", "")).strip()
    if s.lower() in ("/stop", "стоп", "/start"):
        sessions.pop(uid, None)
        return say(INTRO if s == "/start" else "Остановились. Память бота очищена. Начать снова — /start")
    if s == "/adult":
        sessions.setdefault(uid, {"voice": False, "history": []})
        return say("привеет) как тебя называть?")
    if uid not in sessions:
        return say(INTRO)
    state = sessions[uid]
    if s in ("/voice", "/text"):
        state["voice"] = s == "/voice"
        return say("Буду отвечать голосом." if state["voice"] else "Буду писать.")
    if s.split(maxsplit=1)[:1] == ["/photo"]:
        scene = s[6:].strip()
        if len(scene) > 500:
            return say("Сократи описание кадра до 500 символов.")
        image = generate(scene)
        if image:
            return tg("sendPhoto", chat_id=uid, caption="Мира · новый ИИ-портрет",
                      files={"photo": ("mira.png" if image.startswith(b"\x89PNG") else "mira.jpg", image)})
        pics = sorted(Path(__file__).with_name("photos").glob("*.jpg"))
        if not pics:
            return say("В альбоме пока нет портретов.")
        index = state.get("index", 0)
        state["index"] = index + 1
        return tg("sendPhoto", chat_id=uid, caption="Генерация недоступна. Мира · из альбома",
                  files={"photo": ("mira.jpg", pics[index % len(pics)].read_bytes())})
    if s == "/close":
        s = "Хочу расслабиться и уделить время самоудовлетворению. Побудь со мной, начни с вопроса о моих пожеланиях."
    elif s.startswith("/"):
        return say(HELP)
    images = []
    if "photo" in m:
        images.append(download(m["photo"][-1]))
    elif "video_note" in m:
        note = m["video_note"]
        images, sound = unpack(download(note), note["duration"])
        if sound:
            try:
                s += " " + transcribe("audio.wav", sound)
            except requests.RequestException:
                say("Звук разобрать не удалось, посмотрю кадры.")
    elif "voice" in m:
        s = transcribe("voice.ogg", download(m["voice"]))
    if s.strip().lower() in ("стоп", "стоп."):
        return handle({"chat": m["chat"], "text": "/stop"})
    if not s.strip() and not images:
        return say(HELP)
    s = s.strip() or "Что ты видишь?"
    s = s[:1200]
    if images:
        images = [subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-vf", "scale=640:-2", "-f", "mjpeg", "-"], input=img, stdout=subprocess.PIPE, check=True, timeout=15).stdout for img in images]
    parts = [{"type": "text", "text": s}]
    for pic in images:
        url = "data:image/jpeg;base64," + base64.b64encode(pic).decode()
        parts.append({"type": "image_url", "image_url": {"url": url}})
    history = state["history"]
    try:
        tg("sendChatAction", chat_id=uid, action="record_voice" if state["voice"] else "typing")
    except requests.RequestException:
        pass
    result = ai("chat/completions", json={
        "model": "qwen/qwen3.8-27b", "max_completion_tokens": 900,
        "messages": [{"role": "system", "content": PROMPT}, *history,
                     {"role": "user", "content": parts}]
    }).json()["choices"][0]["message"]["content"][:3500]
    state["history"] = history[-4:] + [{"role": "user", "content": s},
                                         {"role": "assistant", "content": result}]
    if state["voice"]:
        try:
            wav = subprocess.run(["espeak-ng", "-v", "ru+f3", "-s", "150", "--stdin", "--stdout"],
                                 input=result[:800].encode(), stdout=subprocess.PIPE, check=True, timeout=20).stdout
            audio = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-c:a", "libopus", "-f", "ogg", "-"],
                                   input=wav, stdout=subprocess.PIPE, check=True, timeout=25).stdout
            return tg("sendVoice", chat_id=uid, files={"voice": ("reply.ogg", audio, "audio/ogg")})
        except (requests.RequestException, OSError, subprocess.SubprocessError):
            pass
    for bubble in result.strip().split("\n\n", 1):
        if bubble.strip():
            say(bubble.strip())


if __name__ == "__main__":
    if not OWNER.isdecimal():
        raise SystemExit("Укажи числовой OWNER_ID в .env")
    if not TOKEN or not KEY:
        raise SystemExit("Заполни TELEGRAM_BOT_TOKEN и GROQ_API_KEY в .env")
    offset = 0
    while True:
        try:
            for update in tg("getUpdates", offset=offset, timeout=30, allowed_updates='["message"]'):
                offset = update["update_id"] + 1
                if "message" not in update:
                    continue
                m = update["message"]
                try:
                    handle(m)
                except QuotaError:
                    tg("sendMessage", chat_id=m["chat"]["id"], text="Лимит Groq исчерпан. Попробуй позже. Платного переключения нет.")
                except Exception as exc:
                    print(type(exc).__name__, flush=True)
                    if m["chat"]["type"] == "private":
                        tg("sendMessage", chat_id=m["chat"]["id"],
                           text="Не получилось обработать сообщение. Лимит медиа — 5 МБ и 60 секунд. Попробуй ещё раз.")
        except requests.RequestException as exc:
            print(type(exc).__name__, flush=True)
            time.sleep(5)
