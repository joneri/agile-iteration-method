"""Cross-check browser activity independently of scores. Does not determine feature passes."""
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, BadZipFile


def browser_activity(directory):
    desktop = mobile = taps = paired = 0
    versions = set()
    for path in directory.rglob("*.zip"):
        try:
            with ZipFile(path) as archive:
                if "trace.trace" not in archive.namelist():
                    continue
                with archive.open("trace.trace") as stream:
                    header = json.loads(next(stream))
                    if header.get("browserName") != "chromium":
                        continue
                    versions.add(header.get("playwrightVersion"))
                    options = header["options"]
                    viewport = options.get("viewport", {})
                    touch = viewport == {"width": 390, "height": 844} and options.get("hasTouch")
                    mobile += int(bool(touch))
                    desktop += int(viewport == {"width": 1280, "height": 800})
                    origins = set()
                    repeated = False
                    for line in stream:
                        event = json.loads(line)
                        if event.get("type") != "before":
                            continue
                        action = event.get("method")
                        if touch and action in ("tap", "touchscreenTap"):
                            taps += 1
                        if action == "goto":
                            url = urlsplit(event["params"]["url"])
                            if url.hostname in ("127.0.0.1", "localhost"):
                                repeated |= url.netloc in origins
                                origins.add(url.netloc)
                    paired += int(repeated)
        except (BadZipFile, StopIteration, KeyError, ValueError):
            continue
    return dict(desktopContexts=desktop, mobileContexts=mobile, tapCalls=taps,
                contextsWithRepeatedLocalOrigin=paired, playwright=sorted(versions))


if __name__ == "__main__":
    from campaign import OUT, pilot
    audit = {p.parent.name: browser_activity(p.parent / "workspace/evidence")
             for p in (OUT / "judging").glob("*/locked.json")}
    print(json.dumps(audit, indent=2))
    if len(audit) == 15:
        pilot.save(OUT / "trace-audit.json", audit)
