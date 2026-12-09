"""GitHub Releases'tan egitilmis model dosyalarini indirir (oneri raporu 6.4, 8.3)."""
import json
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

DEFAULT_REPO = "Marziyecann/BM201-Group2-LibrarySystem"


class Command(BaseCommand):
    help = "GitHub Releases'tan asistan/oneri model dosyalarini ml/artifacts altina indirir."

    def add_arguments(self, parser):
        parser.add_argument("--repo", default=DEFAULT_REPO)
        parser.add_argument("--tag", default="latest", help="Release etiketi (or. v1.0) veya latest")
        parser.add_argument("--dest", default=None, help="Hedef klasor (varsayilan: ml/artifacts)")

    def handle(self, *args, **options):
        repo = options["repo"]
        tag = options["tag"]
        dest = Path(options["dest"]) if options["dest"] else (settings.BASE_DIR.parent / "ml" / "artifacts")
        dest.mkdir(parents=True, exist_ok=True)

        api_url = (
            f"https://api.github.com/repos/{repo}/releases/latest"
            if tag == "latest"
            else f"https://api.github.com/repos/{repo}/releases/tags/{tag}"
        )
        req = urllib.request.Request(api_url, headers={"Accept": "application/vnd.github+json", "User-Agent": "kutuphane-app"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                release = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise CommandError(f"Release bilgisi alinamadi ({api_url}): {exc}") from exc

        assets = release.get("assets", [])
        if not assets:
            raise CommandError(f"{release.get('tag_name', tag)} surumunde indirilecek model dosyasi bulunamadi.")

        downloaded = []
        for asset in assets:
            name = asset["name"]
            url = asset["browser_download_url"]
            target = dest / name
            self.stdout.write(f"Indiriliyor: {name}...")
            urllib.request.urlretrieve(url, target)
            if name.endswith(".zip"):
                with zipfile.ZipFile(target, "r") as zf:
                    zf.extractall(dest)
                target.unlink(missing_ok=True)
            downloaded.append(name)

        self.stdout.write(self.style.SUCCESS(f"Tamamlandi ({len(downloaded)} dosya): {', '.join(downloaded)}"))
