"""Shared pacing across all archive readers. Download workers only hold bytes in RAM."""
import json
import threading
import time
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request

from history24_source import get_hour, get_zip, public

INTERVAL = 1.03  # At most 59 anonymous requests in any 60 s.
THREADS = 4
TARGET = "CryptoHFTData/spot-history24"


def local_key():
    import os
    if os.name!="nt":
        return None
    from history24_mobile import session_token
    try:
        return session_token(target=TARGET)
    except OSError:
        return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def authenticated(url,headers,cap,method):
    req=Request(url,headers=headers,method=method)
    with build_opener(NoRedirect()).open(req,timeout=45) as src:
        body=src.read(cap+1)
        if not body or len(body)>cap:
            raise ValueError("Unexpected response size")
        return body


class Transfer:
    def __init__(self,pause,key=None,*,quote="USDT"):
        self.pause=pause
        self.quote=quote
        self.key=key
        self.jwt=None
        self.expiry=0
        self.lock=threading.Lock()
        self.until=0
        self.next_request=0

    def token(self):
        if not self.key:
            return None
        if not self.jwt or time.monotonic()>=self.expiry:
            data=authenticated("https://api.cryptohftdata.com/v1/jwt-token",
                               {"X-API-Key":self.key,"Content-Type":"application/json","Accept":"application/json"},16384,"POST")
            self.jwt=json.loads(data)["jwt_token"]
            if not isinstance(self.jwt,str) or not self.jwt:
                raise ValueError("Invalid archive authorization")
            self.expiry=time.monotonic()+3*3600
        return self.jwt

    def hour(self,url,cap):
        with self.lock:
            self.pause(max(self.until,self.next_request)-time.monotonic())
            token=self.token()
            if token is None:
                self.next_request=time.monotonic()+INTERVAL
        if token is None:
            return public(url,cap)
        url=url.replace("https://api.cryptohftdata.com/download?",
                        "https://api.cryptohftdata.com/v1/download?",1)
        if not url.startswith("https://api.cryptohftdata.com/v1/download?file=binance_spot/"):
            raise ValueError("Unexpected archive URL")
        return authenticated(url,{"Authorization":"Bearer "+token},cap,"GET")

    def get(self,item):
        day,h,a,kind=item
        try:
            self.pause(0)
            if kind in ("agg","raw"):
                self.pause(self.until-time.monotonic())
                return get_zip(day,a,kind,quote=self.quote)
            return get_hour(*item,request=self.hour,quote=self.quote)
        except HTTPError as exc:
            if exc.code in (429,503):
                delay=(exc.headers or {}).get("Retry-After","90")
                with self.lock:
                    self.until=max(self.until,time.monotonic()+max(90,int(delay) if delay.isdigit() else 90))
            raise
