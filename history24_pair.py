"""Short-lived owner-private enrollment. Only the local process holds the RSA private key."""
from base64 import b64decode, b64encode
import json
import secrets
import time
from urllib.request import build_opener, Request
from urllib.error import HTTPError
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from history24_mobile import ROOT, NoRedirect, session_token, site_host
from history24_transfer import TARGET, Transfer
from paper_runner import single_instance
from report import atomic


def site(body=None):
    headers={"OAI-Sites-Authorization":"Bearer "+session_token(),"Cache-Control":"no-store"}
    if body is not None:
        headers["Content-Type"]="application/json"
    req=Request("https://"+site_host()+"/api/pair",headers=headers,method="GET" if body is None else "PUT",
                data=None if body is None else json.dumps(body).encode())
    with build_opener(NoRedirect()).open(req,timeout=12) as res:
        if res.status!=200 or res.headers.get_content_type()!="application/json":
            raise ValueError("Unexpected response")
        return json.loads(res.read(4096))


def status(state,code=None,phase=None):
    atomic(ROOT/"pair.json",json.dumps(dict(state=state,at=int(time.time()),http=code,phase=phase)))


def challenge():
    private=rsa.generate_private_key(public_exponent=65537,key_size=4096)
    public=private.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    return private,dict(pub=b64encode(public).decode(),id=secrets.token_hex(16))


def decode(private,packet):
    alg=padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=packet["id"].encode())
    return private.decrypt(b64decode(packet["box"],validate=True),alg).decode("ascii")


def notify(body):
    for delay in (0,2,5):
        time.sleep(delay)
        try:
            if site(body).get("state")==body["state"]:
                return True
        except Exception:
            pass
    return False


def main():
    deadline=time.monotonic()+1800
    state="ready"
    for attempt in range(5):
        private,offer=challenge()
        if not notify(dict(offer,state=state)):
            status("offline")
            return
        if state=="ready":
            status(state)
        while time.monotonic()<deadline:
            time.sleep(4)
            try:
                packet=site()
            except Exception:
                continue
            if packet.get("id")!=offer["id"]:
                status("expired")
                return
            if packet.get("state")=="submitted":
                break
        else:
            notify(dict(id=offer["id"],state="closed"))
            status("expired")
            return
        if not notify(dict(id=offer["id"],state="checking")):
            status("offline")
            return
        status("checking")
        phase="decrypt"
        try:
            key=decode(private,packet)
            del private
            phase="format"
            if not key or not all(32<ord(c)<127 for c in key):
                raise ValueError("Invalid input")
            client=Transfer(time.sleep,key)
            phase="provider-token"
            client.token()
            # Verify authorized download as well as token issuance.
            phase="provider-file"
            body=client.hour("https://api.cryptohftdata.com/download?file=binance_spot/2026-11-01/00/ADAUSDT_orderbook.parquet",8_000_000)
            if not (body.startswith(b"PAR1") and body.endswith(b"PAR1")):
                raise RuntimeError("Not a book")
            phase="windows"
            session_token(key,target=TARGET)
            if session_token(target=TARGET)!=key:
                raise RuntimeError("Session unavailable")
            del key,client
        except HTTPError as exc:
            state="rejected" if exc.code in (400,401,403) else "unavailable"
            status(state,exc.code,phase)
            continue
        except ValueError:
            state="rejected"
            status(state,phase=phase)
            continue
        except Exception:
            state="unavailable"
            status(state,phase=phase)
            continue
        time.sleep(7)
        notify(dict(id=offer["id"],state="connected"))
        status("connected")
        return
    notify(dict(id=offer["id"],state="closed"))
    status("closed")


if __name__=="__main__":
    with single_instance(ROOT/"pair.lock") as acquired:
        if acquired:
            try:
                main()
            except Exception:
                status("offline")
