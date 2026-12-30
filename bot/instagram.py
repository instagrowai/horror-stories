"""Instagram API (Instagram Login) se Reel publish karta hai."""
import os
import time

import requests

API = "https://graph.instagram.com/v27.0"


def _call(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"]
    kwargs = {"data": params} if method == "POST" else {"params": params}
    r = requests.request(method, f"{API}/{path}", timeout=60, **kwargs)
    if r.status_code != 200:
        # sirf response body; URL mein token hota hai, use log nahi karte
        raise RuntimeError(f"Instagram {path} HTTP {r.status_code}: {r.text[:500]}")
    return r.json()


def account():
    me = _call("GET", "me", fields="user_id,username")
    return me["user_id"], me["username"]


def publish_reel(video_url, caption):
    user_id, username = account()
    container = _call("POST", f"{user_id}/media", media_type="REELS", video_url=video_url,
                      caption=caption[:2200], share_to_feed="true", is_ai_generated="true")["id"]
    for _ in range(40):  # zyada se zyada ~10 minute
        time.sleep(15)
        status = _call("GET", container, fields="status_code,status")
        if status["status_code"] == "FINISHED":
            break
        if status["status_code"] in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram ne video reject kiya: {status}")
    else:
        raise RuntimeError("Instagram video processing time-out")
    # publish sirf ek baar: dobara try karne se double post ho sakti hai
    media_id = _call("POST", f"{user_id}/media_publish", creation_id=container)["id"]
    print(f"Post ho gayi @{username} par, media id {media_id}")
    return media_id
