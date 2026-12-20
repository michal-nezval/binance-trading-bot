import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

from history24_mobile import site_host
from history24_pair import TARGET, main


class PairTest(unittest.TestCase):
    def test_mobile_host_is_local_and_restricted(self):
        with TemporaryDirectory() as tmp, patch("history24_mobile.ROOT", Path(tmp)):
            config = Path(tmp)/"mobile-site.txt"
            with self.assertRaises(FileNotFoundError):
                site_host()
            config.write_text("demo.example.chatgpt.site\n", encoding="ascii")
            self.assertEqual(site_host(), "demo.example.chatgpt.site")
            for value in ("demo.chatgpt.site.example.org", "other.org/demo.chatgpt.site",
                          "user@demo.chatgpt.site", "https://demo.chatgpt.site"):
                config.write_text(value, encoding="ascii")
                with self.assertRaises(ValueError):
                    site_host()

    def simulate(self, bad):
        offer = {"id":"test","pub":"test"}
        notify = Mock(return_value=True)
        client = Mock()
        client.hour.return_value = b"invalid" if bad else b"PAR1samplePAR1"
        with patch("history24_pair.challenge",return_value=(None,offer)), \
                patch("history24_pair.notify",notify),patch("history24_pair.time.sleep"), \
                patch("history24_pair.site",return_value={"id":"test","state":"submitted"}), \
                patch("history24_pair.status"),patch("history24_pair.decode",return_value="test-credential"), \
                patch("history24_pair.Transfer",return_value=client), \
                patch("history24_pair.session_token",return_value="test-credential") as vault:
            main()
        self.assertNotIn("test-credential",repr(notify.call_args_list))
        return vault,notify.call_args.args[0]["state"]

    def test_bad_download_never_activates(self):
        vault,state = self.simulate(True)
        vault.assert_not_called()
        self.assertEqual(state,"closed")

    def test_verified_download_activates_only_archive_target(self):
        vault,state = self.simulate(False)
        vault.assert_any_call("test-credential",target=TARGET)
        self.assertEqual(state,"connected")
