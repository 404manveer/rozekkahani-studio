"""Shared links -> one canonical form, so the same reel is never researched twice. No page is ever opened here."""
import re
from urllib.parse import parse_qs, urlsplit

HOSTS = {"youtube.com": "youtube", "m.youtube.com": "youtube", "youtu.be": "youtube", "instagram.com": "instagram",
         "facebook.com": "facebook", "m.facebook.com": "facebook", "web.facebook.com": "facebook", "fb.watch": "facebook"}


class BadLink(ValueError):
    """The text is not a link to a single public video of a supported platform."""


def canonical(link):
    "-> (platform, canonical address)"
    link = str(link or "").strip()
    if len(link) > 500 or re.search(r"[\s\x00-\x1f<>\"'\\]", link) or not link.isascii():
        raise BadLink("this is not a clean link")
    try:
        u = urlsplit(link if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", link) else "https://" + link)
        port = u.port
    except ValueError:
        raise BadLink("this is not a clean link") from None
    host = (u.hostname or "").removeprefix("www.")
    if u.scheme.lower() not in ("https", "http") or u.username or u.password or port not in (None, 80, 443) or host not in HOSTS:
        raise BadLink("only YouTube, Instagram and Facebook video links")
    platform, path, query = HOSTS[host], u.path.rstrip("/"), parse_qs(u.query)
    if platform == "youtube":
        found = re.fullmatch(r"/([\w-]{11})", path) if host == "youtu.be" else re.fullmatch(r"/(?:shorts|live|embed)/([\w-]{11})", path)
        code = found[1] if found else (query.get("v") or [""])[0] if path == "/watch" else ""
        if re.fullmatch(r"[\w-]{11}", code):
            return platform, "https://www.youtube.com/watch?v=" + code
    elif platform == "instagram":
        found = re.fullmatch(r"(?:/[\w.]{1,30})?/(?:reel|reels|p|tv)/([\w-]{5,40})", path)
        if found and found[1] != "audio":
            return platform, f"https://www.instagram.com/reel/{found[1]}/"
    elif host == "fb.watch":
        if re.fullmatch(r"/[\w-]{5,40}", path):
            return platform, f"https://fb.watch{path}/"
    else:
        found = re.fullmatch(r"/reel/(\d{5,25})", path) or re.fullmatch(r"/[\w.-]+/videos/(?:[\w.-]+/)?(\d{5,25})", path)
        code = found[1] if found else (query.get("v") or [""])[0] if path in ("/watch", "/video.php") else ""
        if re.fullmatch(r"\d{5,25}", code):
            return platform, f"https://www.facebook.com/reel/{code}"
        found = re.fullmatch(r"/share/([rv])/([\w-]{5,40})", path)
        if found:
            return platform, f"https://www.facebook.com/share/{found[1]}/{found[2]}/"
    raise BadLink("the link does not point to one video")
