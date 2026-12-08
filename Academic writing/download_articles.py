"""Download the three publications for local academic study."""
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = {
    "01_Maitin_et_al_2025.pdf": [
        "https://link.springer.com/content/pdf/10.1186/s40537-025-01183-w.pdf",
    ],
    "02_Martinez_et_al_2026.pdf": [
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC13068586/pdf/",
        "https://www.sciencedirect.com/science/article/pii/S2352340926002702/pdfft?isDTMRedir=true&download=true",
    ],
    "03_Vergara_Alvarez_et_al_2026.pdf": [
        "https://joss.theoj.org/papers/10.21105/joss.11275.pdf",
    ],
}
def main():
    directory = Path(__file__).resolve().parent / "articles"
    directory.mkdir(exist_ok=True)
    failed = []
    for filename, urls in SOURCES.items():
        path = directory / filename
        if path.exists() and path.read_bytes().startswith(b"%PDF-"):
            print(f"Already present: {filename}")
            continue
        for url in urls:
            try:
                request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(request, timeout=40) as response:
                    data = response.read()
                if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
                    raise ValueError("Response is not a complete PDF")
                path.write_bytes(data)
                print(f"Downloaded: {filename}")
                break
            except Exception as exc:
                print(f"{filename}: {exc}")
        else:
            failed.append(filename)
    if failed:
        print("Download manually using sources.md:", ", ".join(failed))
        return 1
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
