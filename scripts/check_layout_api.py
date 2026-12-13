"""Read-only release check: a new layout UI must not precede its POST API."""
import argparse
import json
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api_base")
    parser.add_argument("--allow-legacy", action="store_true", help="Accept preview-only legacy recovery")
    args = parser.parse_args()
    with urlopen(args.api_base.rstrip("/") + "/openapi.json", timeout=10) as response:
        paths = json.load(response)["paths"]
    primary = "post" in paths.get("/api/projects/{pid}/assembly/plans", {})
    legacy = all("post" in paths.get(p, {}) for p in (
        "/api/projects/{pid}/assembly/candidates", "/api/projects/{pid}/assembly/candidates/preview"))
    passed = primary or (args.allow_legacy and legacy)
    print(json.dumps({"passed": passed, "plans_post": primary, "legacy_preview": legacy,
                      "mode": "full" if primary else "preview_only" if legacy else "adjustment_only"}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
