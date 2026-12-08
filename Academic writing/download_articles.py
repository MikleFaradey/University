"""Download the three publications for local academic study."""
from pathlib import Path
from urllib.request import Request, urlopen

SOURCES = {
    "01_Nguyen_Armitage_2008.pdf": [
        "https://researchbank.swinburne.edu.au/file/4dd80a73-aaee-4a78-929d-b42124b30192/1/PDF%20%28Published%20version%29.pdf",
        "http://caia.swin.edu.au/cv/garmitage/things/Nguyen_Armitage_SurveysAndTutorials2008.pdf",
    ],
    "02_Sharafaldin_et_al_2018.pdf": [
        "https://www.scitepress.org/papers/2018/66398/66398.pdf",
    ],
    "03_Draper_Gil_et_al_2016.pdf": [
        "https://www.scitepress.org/papers/2016/57407/57407.pdf",
        "https://pdfs.semanticscholar.org/2886/2175a0426761c4f41fdbbec5b244026c4010.pdf",
    ],
}
def main():
    directory = Path(__file__).resolve().parent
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
