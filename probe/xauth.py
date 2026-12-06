"""rAIdar by TechniHub - OAuth 2.0 user sign-in for posting as @rAIdar_live (stdlib + the openssl command).

X apps created after 1 Dec 2026 can post only with OAuth 2.0 user tokens. X rotates the refresh token on every
use, so the newest one is kept ENCRYPTED in state/x_token.enc (AES-256, key derived from the secret
X_CLIENT_SECRET, which only this repository's workflows can read). The file is not part of the published site.

One-time connection (workflow "x-connect"):
  1. step=url       prints the X authorisation link (state is random; the PKCE verifier is derived from the secret)
  2. Layla opens it, signed in as @rAIdar_live, clicks Authorize; X sends her to radar.technihub.net/x-callback/,
     which shows the one-time code and state to paste back
  3. step=exchange  swaps the code for tokens and writes state/x_token.enc
Then probe/xpost.py calls access_token() whenever it posts."""
import base64, hashlib, hmac, json, os, secrets, subprocess, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "state" / "x_token.enc"
AUTH_URL, TOKEN_URL = "https://x.com/i/oauth2/authorize", "https://api.x.com/2/oauth2/token"
REDIRECT = "https://radar.technihub.net/x-callback/"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"   # media.write: highlight images (6 Dec 20:07)


def _cid():
    return os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]


def verifier(state, client_secret):
    return base64.urlsafe_b64encode(hmac.new(client_secret.encode(), b"pkce|" + state.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def challenge(v):
    return base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).decode().rstrip("=")


def auth_link(state, client_id, client_secret):
    q = {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "scope": SCOPES, "state": state,
         "code_challenge": challenge(verifier(state, client_secret)), "code_challenge_method": "S256"}
    return AUTH_URL + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)


def _key(client_secret):
    return hashlib.sha256(b"raidar-x-token|" + client_secret.encode()).hexdigest()


def _crypt(data, client_secret, decrypt=False):
    args = ["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt", "-pass", "env:RAIDAR_TOKEN_KEY"]
    if decrypt: args.append("-d")
    env = dict(os.environ, RAIDAR_TOKEN_KEY=_key(client_secret))
    return subprocess.run(args, input=data, capture_output=True, check=True, env=env).stdout


def _token_request(form, client_id, client_secret):
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    req = urllib.request.Request(TOKEN_URL, data=urllib.parse.urlencode(form).encode(), method="POST", headers={
        "Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        print("X refused:", e.code, body.replace(client_secret, "***").replace(client_id, "***"))
        raise


def wait_and_exchange(state, code_verifier, minutes=10):
    """X codes expire after ~30 s, so the callback page hands the code over at once through a one-off
    ntfy.sh topic named after the random state; this job is already waiting there. The code alone is useless
    without X_CLIENT_SECRET (confidential client)."""
    import time
    topic = "https://ntfy.sh/raidar-xcb-" + state + "/json?poll=1&since=15m"
    end = time.time() + minutes * 60
    while time.time() < end:
        try:
            with urllib.request.urlopen(topic, timeout=15) as r:
                for line in r.read().decode().splitlines():
                    m = json.loads(line)
                    if m.get("event") != "message": continue
                    d = json.loads(m.get("message") or "{}")
                    if d.get("state") == state and d.get("code"):
                        exchange(d["code"], state, code_verifier); return
        except urllib.error.URLError as e:
            print("waiting (poll error:", e, ")")
        time.sleep(2)
    sys.exit("no code arrived within %d minutes" % minutes)


def save(tok, client_secret):
    TOKEN_FILE.parent.mkdir(exist_ok=True)
    TOKEN_FILE.write_bytes(_crypt(json.dumps({"refresh_token": tok["refresh_token"]}).encode(), client_secret))


def exchange(code, state, code_verifier=None):
    cid, sec = _cid()
    tok = _token_request({"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
                          "code_verifier": code_verifier or verifier(state, sec), "client_id": cid}, cid, sec)
    save(tok, sec)
    print("connected: refresh token stored encrypted in state/x_token.enc; scopes:", tok.get("scope"))


def access_token():
    """Fresh access token; stores the rotated refresh token. Raises if not connected."""
    cid, sec = _cid()
    old = json.loads(_crypt(TOKEN_FILE.read_bytes(), sec, decrypt=True))
    tok = _token_request({"grant_type": "refresh_token", "refresh_token": old["refresh_token"], "client_id": cid}, cid, sec)
    save(tok, sec)
    return tok["access_token"]


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "url"
    if step == "url":
        cid, sec = _cid(); st = secrets.token_urlsafe(16)
        print("Open this link while signed in to X as @rAIdar_live, then click Authorize app:\n" + auth_link(st, cid, sec))
    elif step == "wait":
        wait_and_exchange(sys.argv[2].strip(), sys.argv[3].strip())
    elif step == "exchange":
        exchange(sys.argv[2].strip(), sys.argv[3].strip())
