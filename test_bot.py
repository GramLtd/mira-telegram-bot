import subprocess
import unittest
from unittest.mock import patch
import bot


class Tests(unittest.TestCase):
    def test_video(self):
        raw = subprocess.check_output("ffmpeg -loglevel error -f lavfi -i testsrc=size=320x320 -f lavfi -i sine -t 2 -pix_fmt yuv420p -movflags frag_keyframe+empty_moov -f mp4 pipe:1".split())
        frames, sound = bot.unpack(raw, 2)
        self.assertEqual(len(frames), 2)
        self.assertTrue(sound.startswith(b"RIFF"))

    @patch("bot.tg")
    @patch("bot.ai")
    def test_chat(self, ai, tg):
        owner = patch("bot.OWNER", "42")
        owner.start()
        self.addCleanup(owner.stop)
        m = {"chat": {"type": "private", "id": 42}}
        bot.handle(dict(m, photo=[{}]))
        ai.assert_not_called()
        tg.assert_called_once_with("sendMessage", chat_id=42, text=bot.INTRO)
        for text in ["/adult", "/voice"]:
            bot.handle(dict(m, text=text))
        ai.return_value.json.return_value = {"choices": [{"message": {"content": "Привет"}}]}
        with patch("bot.subprocess.run") as run:
            run.return_value.stdout = b"audio"
            bot.handle(dict(m, text="Привет"))
        self.assertEqual(tg.call_args.args[0], "sendVoice")
        bot.handle(dict(m, text="/stop"))
        self.assertNotIn(42, bot.sessions)

    @patch("bot.OWNER", "42")
    @patch("bot.tg")
    def test_owner(self, tg):
        bot.handle({"chat": {"type": "private", "id": 13}, "text": "/adult"})
        tg.assert_not_called()

    @patch("bot.requests.post")
    def test_limit(self, post):
        post.return_value.status_code = 429
        with self.assertRaises(bot.QuotaError):
            bot.ai("chat/completions")
        post.assert_called_once()

    @patch.dict("os.environ", CF_ACCOUNT_ID="a"*32, CF_API_TOKEN="test")
    @patch("portraits.requests.post")
    def test_portrait(self, post):
        import portraits
        post.return_value.json.return_value = {"result": {"image": "/9j/"}}
        self.assertEqual(portraits.generate("море"), bytes.fromhex("ffd8ff"))
        prompt = post.call_args.kwargs["data"]["prompt"]
        ref = post.call_args.kwargs["files"]["input_image_0"][1]
        self.assertTrue(ref.startswith(bytes.fromhex("ffd8ff")))
        for term in ("seaside", "white hair", "blue eyes"):
            self.assertIn(term, prompt)
        post.return_value.raise_for_status.side_effect = bot.requests.HTTPError()
        self.assertIsNone(portraits.generate())

    @patch("bot.OWNER", "71")
    @patch("bot.tg")
    @patch("bot.ai")
    def test_private_bubbles(self, ai, tg):
        m = {"chat": {"type": "private", "id": 71}}
        bot.handle(dict(m, text="/adult"))
        ai.return_value.json.return_value = {"choices": [{"message": {"content": "ого\n\nты всё-таки решился)"}}]}
        bot.handle(dict(m, text="я записался"))
        self.assertEqual([c.kwargs["text"] for c in tg.call_args_list[-2:]], ["ого", "ты всё-таки решился)"])
        self.assertIn("18 лет", ai.call_args.kwargs["json"]["messages"][0]["content"])
        self.assertEqual(ai.call_count, 1)
        bot.sessions.pop(71)

    @patch("bot.OWNER", "71")
    @patch("bot.tg")
    @patch("bot.generate", return_value=b"jpeg")
    def test_custom_scene(self, generate, tg):
        m = {"chat": {"type": "private", "id": 71}}
        bot.handle(dict(m, text="/adult"))
        bot.handle(dict(m, text="/photo Вечер в Токио, полный рост"))
        bot.handle(dict(m, text="/photo " + "я"*501))
        generate.assert_called_once_with("Вечер в Токио, полный рост")
        bot.sessions.pop(71)
