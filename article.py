import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup


def fetch_article(url):
    """Connect only to a validated public address, including after redirects."""
    for _ in range(4):
        parts = urlsplit(url)
        if parts.scheme not in ("https", "http") or not parts.hostname or parts.username or parts.password:
            raise ValueError("Enter a public HTTP or HTTPS article URL.")
        host = parts.hostname.encode("idna").decode()
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if port not in (80, 443):
            raise ValueError("Use a standard web port.")
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not answers or any(not ipaddress.ip_address(a[4][0]).is_global for a in answers):
            raise ValueError("Use a publicly accessible article.")
        sock = socket.create_connection((answers[0][4][0], port), timeout=8)
        conn = http.client.HTTPConnection(host, port, timeout=8)
        try:
            conn.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host) if parts.scheme == "https" else sock
            target = parts.path or "/"
            if parts.query:
                target += "?" + parts.query
            conn.request("GET", target, headers={"User-Agent": "TruthLens/1.0", "Accept": "text/html"})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308) and response.getheader("Location"):
                url = urljoin(url, response.getheader("Location"))
                continue
            if response.status != 200 or "text/html" not in response.getheader("Content-Type", ""):
                raise ValueError("This page could not be read. Paste the article text instead.")
            raw = response.read(2_000_001)
        finally:
            conn.close()
            sock.close()
        if len(raw) > 2_000_000:
            raise ValueError("This page is too large. Paste its article text.")
        soup = BeautifulSoup(raw, "html.parser")
        for item in soup.select("script,style,nav,footer,aside,form"):
            item.decompose()
        main = soup.find("article") or soup.find("main") or soup
        title = main.find("h1") or soup.title
        body = " ".join(p.get_text(" ", strip=True) for p in main.find_all("p"))
        return (title.get_text(" ", strip=True) if title else host), body[:50000]
    raise ValueError("Too many redirects. Paste the article text.")
