import os, json, time, uuid, hmac, hashlib, base64, requests, random
import urllib.parse as up
from datetime import datetime

# --------- 1) Lightweight AI text generator (Phi-3 Mini via transformers) ---------
from transformers import AutoModelForCausalLM, AutoTokenizer
MODEL_ID = "microsoft/Phi-3-mini-4k-instruct"
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID)

def ai_post():
    themes = [
        "video editing tips in Premiere Pro",
        "After Effects micro-tutorial",
        "creator productivity quick tip",
        "story structure for short-form video",
        "export settings myth-buster",
        "caption readability techniques",
        "sound design tips for socials",
        "clean transitions that convert",
        "lighting tips for phone footage",
        "hooks that increase retention"
    ]
    sys = "You are a concise social copywriter. Keep posts under 260 characters. No emojis. Practical and specific."
    user = f"Write one actionable post about: {random.choice(themes)}. Include one concrete technique."
    prompt = f"<|system|>\n{sys}\n<|user|>\n{user}\n<|assistant|>\n"
    inputs = tokenizer(prompt, return_tensors="pt")
    out = model.generate(
        **inputs,
        max_new_tokens=120,
        do_sample=True,
        temperature=0.8,
        top_p=0.9
    )
    text = tokenizer.decode(out[0], skip_special_tokens=True)
    post = text.split("<|assistant|>")[-1].replace("\n", " ").strip()
    return post[:257] + "..." if len(post) > 260 else post

# --------- 2) X (Twitter) posting with OAuth 1.0a ---------
def oauth1_header(method, url, params, ck, cs, tk, ts):
    oauth = {
        "oauth_consumer_key": ck,
        "oauth_nonce": uuid.uuid4().hex,
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": tk,
        "oauth_version": "1.0",
    }
    all_params = {**params, **oauth}
    param_str = "&".join(f"{up.quote(k, safe='~')}={up.quote(str(all_params[k]), safe='~')}" for k in sorted(all_params))
    base_str = "&".join(up.quote(s, safe='~') for s in [method.upper(), url, param_str])
    key = "&".join([up.quote(cs, safe='~'), up.quote(ts, safe='~')])
    sig = base64.b64encode(hmac.new(key.encode(), base_str.encode(), hashlib.sha1).digest()).decode()
    oauth["oauth_signature"] = sig
    return "OAuth " + ", ".join([f'{k}="{up.quote(v, safe="~")}"' for k, v in oauth.items()])

def post_to_x(text):
    url = "https://api.x.com/2/tweets"
    headers = {
        "Authorization": oauth1_header(
            "POST", url, {},
            os.environ["X_API_KEY"], os.environ["X_API_SECRET"],
            os.environ["X_ACCESS_TOKEN"], os.environ["X_ACCESS_TOKEN_SECRET"]
        ),
        "Content-Type": "application/json"
    }
    r = requests.post(url, headers=headers, data=json.dumps({"text": text}), timeout=30)
    r.raise_for_status()
    return r.json()

# --------- 3) Threads: create-post then publish ---------
def post_to_threads(text):
    access_token = os.environ["THREADS_ACCESS_TOKEN"]
    user_id = os.environ["THREADS_USER_ID"]
    create_url = f"https://graph.threads.net/v1.0/{user_id}/threads"
    pub_url = f"https://graph.threads.net/v1.0/{user_id}/threads_publish"

    c = requests.post(create_url, data={"text": text, "access_token": access_token}, timeout=30)
    c.raise_for_status()
    cid = c.json()["id"]

    p = requests.post(pub_url, data={"creation_id": cid, "access_token": access_token}, timeout=30)
    p.raise_for_status()
    return p.json()

# --------- 4) Run both ---------
if __name__ == "__main__":
    post = ai_post()
    try:
        x_res = post_to_x(post)
    except Exception as e:
        x_res = {"error": str(e)}
    try:
        th_res = post_to_threads(post)
    except Exception as e:
        th_res = {"error": str(e)}

    print("Generated Post:", post)
    print("X Result:", x_res)
    print("Threads Result:", th_res)
