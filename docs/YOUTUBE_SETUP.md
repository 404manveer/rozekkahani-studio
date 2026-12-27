# Connect the YouTube channel (once, about 15 minutes, free)

Our own uploader (`scripts/post_youtube.py`) uses the official YouTube Data API. It needs three GitHub secrets. Only the owner makes and saves them. Never paste them in a chat, a file or an issue.

1. **Project.** https://console.cloud.google.com → new project "Dadi Ki Kahani" → APIs & Services → Library → "YouTube Data API v3" → Enable. No billing account is needed.
2. **App.** Google Auth Platform → Get started: app name "Dadi Ki Kahani Uploader" (never the word YouTube in the name), your e-mail, Audience = External. Then Branding (without it "Publish app" stays grey): home page `https://dadi-ki-kahani.pages.dev/`, privacy policy `/privacy`, terms `/terms`, authorised domain `dadi-ki-kahani.pages.dev`; no logo, because a logo needs Google's verification. The website is the folder `site/`, hosted on Cloudflare Pages (project `dadi-ki-kahani`, direct upload). Then Audience → **Publish app**, so the status is **In production**. On "Testing" the login dies after 7 days.
3. **Client.** Google Auth Platform → Clients → Create client → type "Web application" → Authorized redirect URI: `https://developers.google.com/oauthplayground` → Create. Keep the page open: it shows the client ID and the client secret.
4. **Login.** https://developers.google.com/oauthplayground → gear icon → tick "Use your own OAuth credentials" → paste ID and secret. In the box "Input your own scopes" write
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly`
   → Authorize APIs → choose the account and the channel **Dadi ki Kahani Potli** → "Google hasn't verified this app" is normal for your own app: Advanced → continue → tick both permissions → "Exchange authorization code for tokens" → copy the **refresh token**.
5. **Secrets.** GitHub → repo → Settings → Secrets and variables → Actions → New repository secret, three times: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
6. **Test.** Actions → "YouTube check" → "login only" (uploads nothing), then "private video" (only the owner can see it).
7. **Switch on.** Settings → Secrets and variables → Actions → Variables → `YT_LIVE` = `true`. Any other value, or deleting it, stops YouTube posting; Facebook and Instagram go on.

Limits: 100 uploads a day per project. The login ends if it is unused for 6 months or if you remove the app at https://myaccount.google.com/connections.
Safety: the uploader refuses every channel except @dadikikahanipotli, and one upload session can never make two videos.
