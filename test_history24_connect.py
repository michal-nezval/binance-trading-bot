import io
import time
import unittest
from unittest.mock import patch, Mock
from urllib.error import HTTPError
import history24_connect as connect
import history24_transfer as net


class Enrollment(unittest.TestCase):
    def test_login_and_real_sleep_callback(self):
        with patch.object(net, "authenticated", side_effect=[b'{"jwt_token":"sample"}',b'PAR1testPAR1']) as req, \
                patch.object(connect, "session_token", return_value="sample") as vault:
            self.assertEqual(connect.verify("sample"), "verified")
            self.assertTrue(req.call_args.args[0].endswith("ADAUSDC_orderbook.parquet"))
            vault.assert_any_call("sample", target=net.TARGET)

    def test_no_store_on_invalid_download(self):
        with patch.object(net, "authenticated", side_effect=[b'{"jwt_token":"sample"}',b'html']), \
                patch.object(connect, "session_token") as vault:
            self.assertEqual(connect.verify("sample"), "invalid_file")
            vault.assert_not_called()

    def test_storage_redirect_never_forwards_auth(self):
        file = "binance_spot/2026-11-01/00/ADAUSDC_orderbook.parquet"
        origin = net.DOWNLOAD + file
        url = "https://"+net.STORAGE+"/cryptohftdata-processed/"+file+"?signed=test"
        headers = {"Authorization":"Bearer sample"}
        compressed = url.replace(".parquet?", ".parquet.zst?")
        for location in (url, compressed, compressed.replace("ADA","BTC"), url.replace(".parquet?",".parquet.zip?"),
                         url.replace("https:", "http:"), url.replace("ADA","BTC"),
                         url.replace(net.STORAGE,"example.org"), url.replace(net.STORAGE, net.STORAGE+"@example.org")):
            redirect = HTTPError(origin,302,"redirect",{"Location":location},io.BytesIO())
            opener = Mock()
            opener.open.side_effect = [redirect, io.BytesIO(b"data")]
            with patch.object(net,"build_opener", return_value=opener):
                if location in (url, compressed):
                    self.assertEqual(net.authenticated(origin,headers,20,"GET"), b"data")
                    second = opener.open.call_args.args[0]
                    self.assertEqual(second.full_url, location)
                    self.assertFalse(second.header_items())
                else:
                    with self.assertRaises(ValueError):
                        net.authenticated(origin,headers,20,"GET")
                    self.assertEqual(opener.open.call_count, 1)

    def test_refresh_and_counter(self):
        client = net.Transfer(time.sleep, "sample", quote="USDC")
        with patch.object(net, "authenticated", side_effect=[b'{"jwt_token":"one"}',b'abc',
                                                            b'{"jwt_token":"two"}',b'def']) as req:
            client.hour(net.DOWNLOAD+"binance_spot/one",100)
            client.expiry = 0
            client.hour(net.DOWNLOAD+"binance_spot/two",100)
            self.assertEqual(req.call_args.args[1], {"Authorization":"Bearer two"})
            self.assertEqual(client.authenticated_files,2)
