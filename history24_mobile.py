"""Upload only the archive counters from this machine to the owner's private Site."""
import json
import re
import sys
import time
import ctypes as ct
from ctypes import wintypes as w
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from paper_runner import single_instance
from report import atomic

BASE = Path(__file__).resolve().parent
ROOT = BASE/"data/history24"


def site_host():
    host = (ROOT/"mobile-site.txt").read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.chatgpt\.site", host):
        raise ValueError("Invalid archive Site host")
    return host


class Cred(ct.Structure):
    _fields_ = [("flags",w.DWORD),("type",w.DWORD),("target",w.LPWSTR),
                ("comment",w.LPWSTR),("last",w.FILETIME),("size",w.DWORD),
                ("blob",ct.c_void_p),("persist",w.DWORD),("count",w.DWORD),
                ("attributes",ct.c_void_p),("alias",w.LPWSTR),("user",w.LPWSTR)]


def session_token(value=None,*,target=None):
    if target is None:
        target = "ChatGPT-Sites/" + site_host().split(".")[0] + "/summary"
    # CRED_PERSIST_SESSION keeps this secret in the current Windows logon only.
    api=ct.WinDLL("Advapi32",use_last_error=True)
    if value:
        buf=ct.create_string_buffer(value.encode("ascii"))
        record=Cred(type=1,target=target,size=len(buf)-1,blob=ct.addressof(buf),persist=1,user="archive")
        if not api.CredWriteW(ct.byref(record),0):
            raise ct.WinError(ct.get_last_error())
        return
    pointer=ct.POINTER(Cred)()
    if not api.CredReadW(target,1,0,ct.byref(pointer)):
        raise ct.WinError(ct.get_last_error())
    try:
        return ct.string_at(pointer.contents.blob,pointer.contents.size).decode("ascii")
    finally:
        api.CredFree(pointer)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def exchange(token,body=None):
    headers={"OAI-Sites-Authorization":"Bearer "+token,"Cache-Control":"no-store"}
    if body is not None:
        headers["Content-Type"]="application/json"
    req=Request("https://"+site_host()+"/api/archive",data=body,headers=headers,method="PUT" if body is not None else "GET")
    with build_opener(NoRedirect()).open(req,timeout=18) as res:
        if res.status!=200 or res.headers.get_content_type()!="application/json":
            raise ValueError("Unexpected response")
        return json.loads(res.read(16384))


def snapshot():
    data = json.loads((BASE/"data/history24/status.json").read_text(encoding="utf-8"))
    safe = {k:data[k] for k in ("now","state","start","end","used","cap","goal","books","good",
                               "summary","joins","segments","completed","partial")}
    assert sum(r[2] for r in safe["summary"])==safe["books"]
    assert sum(r[3] for r in safe["summary"])==safe["good"]
    assert all(0<=r[3]<=r[2]<=24 for r in safe["summary"])
    return safe


def upload(token,data):
    ack=exchange(token,json.dumps(data,separators=(",",":")).encode())
    if ack.get("now")!=data["now"] or ack.get("books")!=data["books"]:
        raise ValueError("Invalid acknowledgement")
    if exchange(token)!=data:
        raise ValueError("Readback mismatch")


def loop():
    with single_instance(ROOT/"mobile.lock") as acquired:
        if not acquired:
            return
        last=0
        while not (ROOT/"mobile.pause").exists():
            try:
                data=snapshot()
                if data["now"]!=last:
                    upload(session_token(),data)
                    last=data["now"]
                    atomic(ROOT/"mobile.json",json.dumps(dict(status="verified",now=last,
                           books=data["books"],sent=int(time.time()*1000))))
                if data["state"] in ("done","limit"):
                    return
                time.sleep(10)
            except Exception as exc:
                atomic(ROOT/"mobile.json",json.dumps(dict(status="error",at=int(time.time()*1000),
                       error=type(exc).__name__,http=getattr(exc,"code",None))))
                time.sleep(45)


if __name__=="__main__":
    if sys.argv[1:]==["connect"]:
        import getpass
        if not sys.stdin.isatty():
            raise SystemExit(2)
        token=getpass.getpass("Ready for hidden Site service input. ")
        try:
            data=snapshot()
            upload(token,data)
            session_token(token)
            assert session_token()==token
            print("Verified",data["now"],data["books"])
        except Exception as exc:
            print("Failed",type(exc).__name__,getattr(exc,"code",None),getattr(exc,"winerror",None))
            raise SystemExit(1)
    elif sys.argv[1:]==["read"]:
        data=exchange(session_token())
        print(data["now"],data["books"],data["good"])
    elif sys.argv[1:]==["run"]:
        loop()
