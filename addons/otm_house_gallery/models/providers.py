"""Drive providers. Each returns a list of {'id','name','url'} and downloads bytes.

Google Drive : folder must be shared "Anyone with the link"; needs a Google API key
               (system parameter otm_house_gallery.google_api_key).
OneDrive     : folder shared "Anyone with the link". Personal OneDrive works anonymously;
               OneDrive for Business / SharePoint may need a Graph token
               (system parameter otm_house_gallery.onedrive_token).
"""
import base64
import re
from urllib.parse import quote

import requests

TIMEOUT = 60
MAX_BYTES = 30 * 1024 * 1024
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")


class DriveError(Exception):
    pass


def _get(url, **kw):
    try:
        res = requests.get(url, timeout=TIMEOUT, **kw)
    except requests.RequestException as e:
        raise DriveError(f"Network error: {e}") from e
    if res.status_code in (401, 403):
        raise DriveError("Access denied: check folder sharing (Anyone with link) and the API key/token.")
    if res.status_code == 404:
        raise DriveError("Folder not found: check the link.")
    if not res.ok:
        raise DriveError(f"Drive returned HTTP {res.status_code}")
    return res


def google_folder_id(url):
    m = re.search(r"/folders/([\w-]+)", url or "") or re.search(r"[?&]id=([\w-]+)", url or "")
    if m:
        return m.group(1)
    if re.fullmatch(r"[\w-]{15,}", (url or "").strip()):
        return url.strip()
    raise DriveError("Cannot read a Google Drive folder id from this link.")


def google_list(url, api_key):
    if not api_key:
        raise DriveError("Set system parameter otm_house_gallery.google_api_key first.")
    folder = google_folder_id(url)
    out, token = [], None
    while True:
        params = {"q": f"'{folder}' in parents and trashed=false and mimeType contains 'image/'",
                  "fields": "nextPageToken,files(id,name)", "pageSize": 1000, "key": api_key,
                  "orderBy": "name"}
        if token:
            params["pageToken"] = token
        data = _get("https://www.googleapis.com/drive/v3/files", params=params).json()
        out += [{"id": f["id"], "name": f["name"], "url": None} for f in data.get("files", [])]
        token = data.get("nextPageToken")
        if not token:
            return out


def google_download(item, api_key):
    res = _get(f"https://www.googleapis.com/drive/v3/files/{quote(item['id'])}",
               params={"alt": "media", "key": api_key}, stream=True)
    return _read(res)


def onedrive_share_token(url):
    b64 = base64.urlsafe_b64encode((url or "").strip().encode()).decode().rstrip("=")
    return "u!" + b64


def onedrive_list(url, token=None):
    if not (url or "").strip():
        raise DriveError("Folder link is empty.")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    base = "https://graph.microsoft.com" if token else "https://api.onedrive.com"
    nxt = f"{base}/v1.0/shares/{onedrive_share_token(url)}/driveItem/children?$top=200"
    out = []
    while nxt:
        data = _get(nxt, headers=headers).json()
        for f in data.get("value", []):
            name = f.get("name", "")
            is_img = name.lower().endswith(IMG_EXT) or str((f.get("file") or {}).get("mimeType", "")).startswith("image/")
            if "file" in f and is_img:
                out.append({"id": f["id"], "name": name,
                            "url": f.get("@content.downloadUrl") or f.get("@microsoft.graph.downloadUrl")})
        nxt = data.get("@odata.nextLink")
    return out


def onedrive_download(item, token=None):
    if not item.get("url"):
        raise DriveError("No download link (list again).")
    return _read(_get(item["url"], stream=True))


def _read(res):
    buf, size = [], 0
    for chunk in res.iter_content(1024 * 256):
        size += len(chunk)
        if size > MAX_BYTES:
            raise DriveError("File too large (>30 MB).")
        buf.append(chunk)
    return b"".join(buf)
