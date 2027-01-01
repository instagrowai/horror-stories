# Horror Reels Bot

Roz ek nayi Hindi horror kahani (Gemini) → awaaz (edge-tts) → video (ffmpeg) → Instagram Reel.
Sab GitHub Actions par chalta hai, PC band ho tab bhi.

Setup sirf ek baar karna hai. **Koi bhi key ya token code mein ya chat mein paste na karein**, sirf GitHub Secrets mein.

## 1. GitHub repo

1. https://github.com par account banayein, phir **New repository** → **Public** → Create.
2. **uploading an existing file** par click karke is folder ki cheezein drag-drop karein: `bot`, `.github`, `requirements.txt`, `history.json`, `README.md`. (`out` folder upload na karein.)
3. Check karein ki repo mein `.github/workflows/post.yml` dikh raha hai.

Public isliye zaroori hai ki Instagram video ko public link se uthata hai. Aapka code aur latest reel sab dekh sakte hain; Secrets chhupe rehte hain.

## 2. Gemini API key (kahani ke liye)

https://aistudio.google.com/apikey → **Create API key** → copy.

## 2b. Cloudflare (AI tasveerein, free)

1. https://dash.cloudflare.com par free account banayein.
2. **Workers AI → Use REST API → Create a Workers AI API Token** → copy.
3. Usi page par **Account ID** bhi copy karein.
4. Repo secrets mein `CF_API_TOKEN` aur `CF_ACCOUNT_ID` daalein.

Free limit 10,000 neurons/din hai; 1-2 reel ke liye kaafi honi chahiye.

## 2c. Modal (asli animation, har mahine $30 free credit)

1. https://modal.com par account banayein. GPU ke liye **card lagana zaroori hai**.
2. **Settings → Usage & Billing** mein **Spend limit $0** karein, taaki free credit ke baad card se paise na katein.
3. **Settings → API Tokens → New Token**. Do cheezein milengi: ID (`ak-...`) aur Secret (`as-...`).
4. Repo secrets mein `MODAL_TOKEN_ID` aur `MODAL_TOKEN_SECRET` daalein.

Yeh secrets na hon ya credit khatam ho jaye to reel depth effect ke saath banti hai.
Roz ki GPU limit badalni ho to Variable `ANIMATE_MINUTES` (default 25).

## 3. Instagram token

1. https://developers.facebook.com → **My Apps** → **Create App** → Instagram wala use case (app type: Business).
2. App Dashboard → **Instagram** → **API setup with Instagram business login**.
3. Apna Instagram account jodein aur **Generate token** dabayein. Permissions: `instagram_business_basic`, `instagram_business_content_publish`.
4. Agar "insufficient role" aaye to app ke **Roles** mein apne account ko Instagram Tester banayein aur Instagram settings mein invite accept karein.

Meta ke menu ke naam badalte rehte hain; kahin atkein to screenshot bhej dein.

## 4. Token auto-refresh ke liye GitHub token

Instagram token 60 din mein expire hota hai. Use apne aap naya karne ke liye:
GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate →
Repository access: sirf yeh repo → Permissions: **Secrets: Read and write**.
Is token ki apni expiry date bhi hoti hai; date yaad rakhein.

## 5. Secrets daalein

Repo → **Settings → Secrets and variables → Actions → New repository secret**

| Name | Value |
|---|---|
| `GEMINI_API_KEY` | step 2 wali key |
| `IG_ACCESS_TOKEN` | step 3 wala token |
| `GH_PAT` | step 4 wala token |

## 6. Test karein

Repo → **Actions → Horror Reel → Run workflow**

1. `sample` tick, `publish` bina tick → video banegi. Run ke neeche **Artifacts → reel** se download karke dekhein.
2. Dono bina tick → Gemini ki asli kahani, post nahi hogi.
3. `publish` tick → Instagram par post hogi.

Uske baad kuch nahi karna: roz 8:37 PM (India) / 8:07 PM (Pakistan) par apne aap post hogi. GitHub kabhi kabhi kuch der se chalata hai.

**Actions → Instagram token refresh → Run workflow** bhi ek baar chala kar check karein (token kam se kam 24 ghante purana ho).

## Badlav

| Kya | Kahan |
|---|---|
| Post ka time | `.github/workflows/post.yml` mein `cron` (UTC time) |
| Din mein 2 post | `- cron:` ki ek aur line |
| Kirdaaron ki awaazein | `bot/voice.py` mein `PACK` |
| Sound effects | `bot/sfx.py` |
| Gemini model | Variable `GEMINI_MODEL` |
| Kahani ka style | `bot/story.py` mein `PROMPT` |
| Band karna | Actions → Horror Reel → `...` → Disable workflow |

## Dhyan rakhein

- Shuru ke kuch din videos khud check karein; AI kabhi ajeeb ya ghalat Hindi likh sakta hai.
- Reel par Instagram ka AI-generated label lagaya jata hai.
- `edge-tts` Microsoft ki unofficial free service hai; kabhi band ho to awaaz wala hissa badalna padega.
- Run fail ho to GitHub email bhejta hai; Actions mein log dekhein.
