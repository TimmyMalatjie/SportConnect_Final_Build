from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .models import MusicAccountLink


class MusicLinkError(ValueError):
    pass


class MusicMetadataError(Exception):
    pass


@dataclass(frozen=True)
class MusicLink:
    platform: str
    playlist_id: str
    url: str


@dataclass(frozen=True)
class MusicMetadata:
    title: str = ""
    artist: str = ""
    description: str = ""
    cover_art_url: str = ""


class _MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.values = {}
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            key = attrs.get("property") or attrs.get("name")
            value = attrs.get("content")
            if key and value:
                self.values[key.lower()] = value.strip()

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title_parts.append(data.strip())


_PLATFORM_HOSTS = {
    MusicAccountLink.Platform.SPOTIFY: {"open.spotify.com"},
    MusicAccountLink.Platform.APPLE_MUSIC: {"music.apple.com"},
    MusicAccountLink.Platform.YOUTUBE_MUSIC: {
        "music.youtube.com",
        "youtube.com",
        "www.youtube.com",
    },
    MusicAccountLink.Platform.SOUNDCLOUD: {"soundcloud.com", "www.soundcloud.com"},
    MusicAccountLink.Platform.DEEZER: {"deezer.com", "www.deezer.com"},
    MusicAccountLink.Platform.TIDAL: {"tidal.com", "listen.tidal.com"},
    MusicAccountLink.Platform.AUDIOMACK: {"audiomack.com", "www.audiomack.com"},
    MusicAccountLink.Platform.BOOMPLAY: {"boomplay.com", "www.boomplay.com"},
    MusicAccountLink.Platform.ANGHAMI: {
        "anghami.com",
        "www.anghami.com",
        "play.anghami.com",
    },
}


def parse_music_playlist_url(value):
    parsed = urlparse(value.strip())
    try:
        port = parsed.port
    except ValueError as error:
        raise MusicLinkError("Use a valid HTTPS playlist link.") from error
    if parsed.scheme != "https" or parsed.username or parsed.password or port or not parsed.hostname:
        raise MusicLinkError("Use a secure HTTPS playlist link from a supported service.")

    host = parsed.hostname.lower()
    platform = next(
        (name for name, hosts in _PLATFORM_HOSTS.items() if host in hosts),
        None,
    )
    if platform is None:
        raise MusicLinkError("That link is not from a supported music service.")

    path_parts = [part for part in parsed.path.split("/") if part]
    query = parse_qs(parsed.query)
    def following_segment(names):
        for index, part in enumerate(path_parts[:-1]):
            if part in names:
                return path_parts[index + 1]
        return ""

    if platform == MusicAccountLink.Platform.SPOTIFY:
        playlist_id = path_parts[1] if len(path_parts) > 1 and path_parts[0] == "playlist" else ""
    elif platform == MusicAccountLink.Platform.APPLE_MUSIC:
        playlist_id = path_parts[-1] if "playlist" in path_parts[1:-1] and len(path_parts) >= 4 else ""
    elif platform == MusicAccountLink.Platform.YOUTUBE_MUSIC:
        playlist_id = query.get("list", [""])[0]
    elif platform == MusicAccountLink.Platform.SOUNDCLOUD:
        playlist_id = path_parts[-1] if len(path_parts) >= 3 and path_parts[-2] == "sets" else ""
    elif platform == MusicAccountLink.Platform.DEEZER:
        playlist_id = following_segment({"playlist"})
    elif platform == MusicAccountLink.Platform.TIDAL:
        playlist_id = following_segment({"playlist"})
    elif platform == MusicAccountLink.Platform.AUDIOMACK:
        playlist_id = "/".join(path_parts) if len(path_parts) >= 3 and path_parts[1] == "playlist" else ""
    elif platform == MusicAccountLink.Platform.BOOMPLAY:
        playlist_id = following_segment({"playlist", "playlists"})
    else:
        playlist_id = following_segment({"playlist", "playlists"})

    if not playlist_id or len(playlist_id) > 200:
        raise MusicLinkError("That link does not look like a supported playlist.")
    return MusicLink(platform=platform, playlist_id=playlist_id, url=value.strip())


def get_music_embed_url(value):
    link = parse_music_playlist_url(value)
    playlist_id = quote(link.playlist_id, safe="")
    if link.platform == MusicAccountLink.Platform.SPOTIFY:
        return f"https://open.spotify.com/embed/playlist/{playlist_id}"
    if link.platform == MusicAccountLink.Platform.APPLE_MUSIC:
        parsed = urlparse(link.url)
        path = parsed.path
        return f"https://embed.music.apple.com{path}"
    if link.platform == MusicAccountLink.Platform.YOUTUBE_MUSIC:
        return f"https://www.youtube-nocookie.com/embed/videoseries?list={playlist_id}"
    if link.platform == MusicAccountLink.Platform.SOUNDCLOUD:
        return f"https://w.soundcloud.com/player/?url={quote(link.url, safe='')}"
    if link.platform == MusicAccountLink.Platform.DEEZER:
        return f"https://widget.deezer.com/widget/dark/playlist/{playlist_id}"
    if link.platform == MusicAccountLink.Platform.TIDAL:
        return f"https://embed.tidal.com/playlists/{playlist_id}"
    if link.platform == MusicAccountLink.Platform.AUDIOMACK and "/" not in link.playlist_id:
        return f"https://audiomack.com/embed/playlist/{playlist_id}"
    return ""


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def fetch_music_metadata(value):
    link = parse_music_playlist_url(value)
    request = Request(
        link.url,
        headers={
            "User-Agent": "SportConnect/1.0 (playlist metadata)",
            "Accept": "text/html",
        },
    )
    opener = build_opener(_NoRedirectHandler)
    try:
        with opener.open(request, timeout=5) as response:
            page = response.read(1_048_576).decode(
                response.headers.get_content_charset() or "utf-8", errors="replace"
            )
    except (HTTPError, URLError, TimeoutError) as error:
        raise MusicMetadataError("The music service could not provide playlist details.") from error

    parser = _MetadataParser()
    parser.feed(page)
    values = parser.values
    title = values.get("og:title") or values.get("twitter:title")
    if not title:
        title = " ".join(parser.title_parts)
    cover_art_url = values.get("og:image") or values.get("twitter:image") or ""
    if cover_art_url and urlparse(cover_art_url).scheme != "https":
        cover_art_url = ""
    return MusicMetadata(
        title=title[:150],
        artist=values.get("music:musician", "")[:200],
        description=(values.get("og:description") or values.get("description", ""))[:2000],
        cover_art_url=cover_art_url,
    )
