"""Local files and bounded fetches of public HTTP(S) pages."""
import csv
import http.client
import ipaddress
import io
import socket
import ssl
import zipfile
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from bs4 import BeautifulSoup
from .config import MAX_FILE
from .text_processing import clean, clean_pdf_pages

EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}


def decode(raw):
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def load_file(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError("Dokumen tidak ditemukan.")
    ext = path.suffix.lower()
    if ext not in EXTENSIONS or path.stat().st_size > MAX_FILE:
        raise ValueError("Jenis atau ukuran dokumen tidak didukung.")

    def section(text, page=None):
        return {"text": clean(text), "source": path.name, "page": page}

    if ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(path)
        if pdf.is_encrypted:
            raise ValueError("PDF terkunci.")
        if len(pdf.pages) > 500:
            raise ValueError("Maksimal 500 halaman per PDF.")
        out = [{**r, "source": path.name} for r in clean_pdf_pages([p.extract_text() or "" for p in pdf.pages])]
    elif ext == ".docx":
        from docx import Document

        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            if len(infos) > 2000 or sum(x.file_size for x in infos) > 60 * 1024**2:
                raise ValueError("Isi DOCX terlalu besar.")
        doc = Document(path)
        lines = [p.text for p in doc.paragraphs]
        for t in doc.tables:
            lines.extend(" | ".join(c.text for c in r.cells) for r in t.rows)
        out = [section("\n".join(lines))]
    elif ext == ".csv":
        raw = decode(path.read_bytes())
        try:
            dialect = csv.Sniffer().sniff(raw[:4096], delimiters=";,\t|")
        except csv.Error:
            dialect = csv.excel
        rows = csv.reader(io.StringIO(raw), dialect=dialect)
        out = [section("\n".join(" | ".join(r) for r in rows))]
    else:
        out = [section(decode(path.read_bytes()))]

    out = [r for r in out if r["text"]]
    if not out:
        raise ValueError("Tidak ada teks terbaca. PDF pindaian memerlukan OCR.")
    if sum(len(r["text"]) for r in out) > 2_000_000:
        raise ValueError("Teks dokumen terlalu panjang.")
    return out


def safe_url(url):
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 33 for c in url):
        return False
    try:
        p = urlsplit(url)
        return bool(
            p.hostname
            and p.scheme in ("http", "https")
            and not p.username
            and not p.password
            and p.port in (None, 80, 443)
        )
    except ValueError:
        return False


def _public_address(host, port):
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise ValueError("Alamat host tidak dapat diselesaikan.")
    for item in addresses:
        ip = ipaddress.ip_address(item[4][0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError("Alamat jaringan privat/dibatasi.")
    return (addresses[0][4][0], port)


def fetch(url):
    """Pin connection to validated DNS result, preserve TLS hostname, check every redirect."""
    current_url = url
    for _ in range(4):
        if not safe_url(current_url):
            raise ValueError("Masukkan URL publik http/https yang valid.")
        p = urlsplit(current_url)
        port = p.port or (443 if p.scheme == "https" else 80)
        address = _public_address(p.hostname, port)
        connection = (
            http.client.HTTPSConnection(p.hostname, port, timeout=12, context=ssl.create_default_context())
            if p.scheme == "https"
            else http.client.HTTPConnection(p.hostname, port, timeout=12)
        )
        connection._create_connection = lambda _addr, timeout, source_address=None: socket.create_connection(
            address, timeout, source_address
        )
        try:
            path_and_query = (p.path or "/") + ("?" + p.query if p.query else "")
            connection.request(
                "GET",
                path_and_query,
                headers={
                    "User-Agent": "BloopAI/2.0",
                    "Accept": "text/html,text/plain",
                    "Accept-Encoding": "identity",
                },
            )
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                target = response.getheader("Location")
                if not target:
                    raise ValueError("Redirect tidak valid.")
                current_url = urljoin(current_url, target)
                continue
            if response.status != 200:
                raise ValueError(f"Situs mengembalikan HTTP {response.status}.")
            mime = response.getheader("Content-Type", "").split(";", 1)[0].strip().casefold()
            if mime not in ("text/html", "text/plain"):
                raise ValueError("Halaman bukan HTML atau teks.")
            raw = response.read(3 * 1024**2 + 1)
            if len(raw) > 3 * 1024**2:
                raise ValueError("Halaman terlalu besar.")
            return current_url, raw, mime
        finally:
            connection.close()
    raise ValueError("Terlalu banyak pengalihan URL.")


def load_url(url):
    final, raw, mime = fetch(url)
    if mime == "text/html":
        soup = BeautifulSoup(raw, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else final
        for node in soup.select("script, style, nav, footer, header, iframe, form, noscript, svg, aside"):
            node.decompose()
        body = soup.find("main") or soup.find("article") or soup.body or soup
        text = clean(body.get_text("\n", strip=True))
    else:
        title = final
        text = clean(decode(raw))
    if not text:
        raise ValueError("Tidak ada teks yang bisa dibaca.")
    return [{"text": text, "source": title[:180], "page": None, "url": final}]
