"""GitHub Releases'tan egitilmis model dosyalarini indirir (oneri raporu 6.4, 8.3)."""
import json
import os
import shutil
import ssl
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

DEFAULT_REPO = "Marziyecann/BM201-Group2-LibrarySystem"


def _ssl_context() -> ssl.SSLContext:
    """Sistem CA deposu bossa (macOS python.org vb.) standart CA paketini yukler; TLS dogrulamasi acik kalir."""
    ctx = ssl.create_default_context()
    if not ctx.cert_store_stats().get("x509_ca", 0):
        for candidate in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
            if Path(candidate).is_file():
                ctx.load_verify_locations(cafile=candidate)
                break
    return ctx


class _NoAuthRedirectHandler(urllib.request.HTTPRedirectHandler):
    """GitHub ozel depo yonlendirmelerinde Authorization/Accept basliklarini kaldirir."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None:
            new_req.remove_header("Authorization")
            new_req.remove_header("Accept")
        return new_req


def _safe_extract_zip(zip_path: Path, dest: Path) -> None:
    """Zip arsivindeki tum girdilerin hedef klasor icinde kaldigini dogrular (Zip Slip korumasi)."""
    dest_resolved = dest.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            member_path = (dest_resolved / info.filename).resolve()
            if not member_path.is_relative_to(dest_resolved):
                raise CommandError(f"Guvenli olmayan arsiv yolu reddedildi: {info.filename}")
        zf.extractall(dest_resolved)


class Command(BaseCommand):
    help = "GitHub Releases'tan asistan/oneri model dosyalarini ml/artifacts altina indirir."

    def add_arguments(self, parser):
        parser.add_argument("--repo", default=DEFAULT_REPO)
        parser.add_argument("--tag", default="latest", help="Release etiketi (or. v1.0) veya latest")
        parser.add_argument("--dest", default=None, help="Hedef klasor (varsayilan: ml/artifacts)")
        parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN") or "", help="Ozel depolar icin GitHub token (varsayilan: $GITHUB_TOKEN)")

    def handle(self, *args, **options):
        repo = options["repo"]
        tag = options["tag"]
        token = (options["token"] or "").strip()
        dest = Path(options["dest"]) if options["dest"] else (settings.BASE_DIR.parent / "ml" / "artifacts")
        dest.mkdir(parents=True, exist_ok=True)
        opener = urllib.request.build_opener(
            _NoAuthRedirectHandler,
            urllib.request.HTTPSHandler(context=_ssl_context()),
        )

        api_url = (
            f"https://api.github.com/repos/{repo}/releases/latest"
            if tag == "latest"
            else f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
        )
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "kutuphane-app"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(api_url, headers=headers)
        try:
            with opener.open(req, timeout=20) as resp:
                release = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise CommandError(f"Release bilgisi alinamadi ({api_url}): {exc}") from exc

        assets = release.get("assets", [])
        if not assets:
            raise CommandError(f"{release.get('tag_name', tag)} surumunde indirilecek model dosyasi bulunamadi.")

        downloaded = []
        for asset in assets:
            name = asset["name"]
            if token:
                url = asset["url"]
                dl_headers = {"Accept": "application/octet-stream", "Authorization": f"Bearer {token}", "User-Agent": "kutuphane-app"}
            else:
                url = asset["browser_download_url"]
                dl_headers = {"User-Agent": "kutuphane-app"}
            target = dest / name
            self.stdout.write(f"Indiriliyor: {name}...")
            dl_req = urllib.request.Request(url, headers=dl_headers)
            try:
                with opener.open(dl_req, timeout=120) as resp, target.open("wb") as out:
                    shutil.copyfileobj(resp, out)
            except urllib.error.URLError as exc:
                target.unlink(missing_ok=True)
                raise CommandError(f"Dosya indirilemedi ({name}): {exc}") from exc
            if name.endswith(".zip"):
                _safe_extract_zip(target, dest)
                target.unlink(missing_ok=True)
            downloaded.append(name)

        self.stdout.write(self.style.SUCCESS(f"Tamamlandi ({len(downloaded)} dosya): {', '.join(downloaded)}"))
