#!/usr/bin/env python3
"""Bounded, stdlib-only parsing and GitHub receipts. Submission text is data."""

import argparse
from datetime import date
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


REPOSITORY = "MAGROULX/machinesoflovinggrace-contributions"
RECORD_IDS_URL = "https://machinesoflovinggrace.ca/contributions/record-ids.json"
TARGET_ID_ERROR = (
    "$.target_record_id: Use the exact [register record ID](" + RECORD_IDS_URL + "). "
    "If relevant, mention an observation ID in `why_new`. "
    "Utilisez l’identifiant de la fiche du registre. Indiquez l’identifiant de l’observation dans `why_new`, si nécessaire."
)
SOURCE_INDEX_URL = "https://machinesoflovinggrace.ca/data/source-index.json"
# Retained as a bounded fallback for deployments that predate the source index.
ARCHIVE_URL = "https://machinesoflovinggrace.ca/data/discovery-index.json"
MAX_BODY_BYTES = 12288
MAX_ARCHIVE_BYTES = 128 * 1024
MAX_ARCHIVE_SOURCES = 5000
MAX_EVENT_BYTES = 512 * 1024
RECEIPT_MARKER = "<!-- mlg-intake-receipt:v1 -->"
BOT_LOGIN = "github-actions[bot]"
LABELS = {
    "format-valid": ("1d76db", "Format passed; needs editorial review; not verified"),
    "needs-fix": ("d93f0b", "Submission format or required evidence fields need correction"),
    "possible-duplicate": ("fbca04", "Source URL may already be in the published archive"),
}
SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "submission.schema.json").read_text(encoding="utf-8"))
JSON_FENCE = re.compile(r"(?m)^ {0,3}```json[ \t]*\r?\n(.*?)^ {0,3}```[ \t]*\r?$", re.DOTALL)
AGENT_ID = re.compile(r"[A-Za-z0-9-]{3,48}", re.ASCII)
AGENT_REPOSITORY = re.compile(r"https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?/(?P<repository>[A-Za-z0-9_.-]{1,100})", re.ASCII)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("JSON object contains duplicate keys.")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("JSON must not contain NaN or Infinity.")


def _json_loads(text):
    # Bound nesting before the JSON decoder; quoted brackets do not count.
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 32:
                raise ValueError("JSON nesting exceeds 32 levels.")
        elif char in "]}":
            depth -= 1
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_reject_constant)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("The fenced block must contain valid JSON.") from exc


def parse_issue_body(body):
    if not isinstance(body, str):
        raise ValueError("Issue body must be text.")
    try:
        size = len(body.encode("utf-8"))
    except UnicodeError as exc:
        raise ValueError("Issue body must be valid UTF-8 text.") from exc
    if size > MAX_BODY_BYTES:
        raise ValueError("Issue body exceeds 12288 UTF-8 bytes.")
    blocks = JSON_FENCE.findall(body)
    if len(blocks) != 1:
        raise ValueError("Include exactly one fenced json block in the issue body.")
    payload = _json_loads(blocks[0])
    if not isinstance(payload, dict):
        raise ValueError("The submission JSON must be an object.")
    return payload


def _schema_errors(value, schema, path="$", depth=0):
    """Apply the finite JSON Schema subset used by this repository's schema."""
    if depth > 24:
        return [path + ": validation nesting is too deep."]
    if "$ref" in schema:
        return _schema_errors(value, SCHEMA["$defs"][schema["$ref"].split("/")[-1]], path, depth + 1)
    errors = []
    kind = schema.get("type")
    matches = {
        "object": isinstance(value, dict), "array": isinstance(value, list),
        "string": isinstance(value, str), "boolean": isinstance(value, bool),
        "number": (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and math.isfinite(value)),
    }
    if kind and not matches.get(kind, False):
        return [path + ": expected " + kind + "."]
    if "const" in schema and (value != schema["const"] or type(value) is not type(schema["const"])):
        errors.append(path + ": required constant value is missing.")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(path + ": value is outside the allowed choices.")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(path + "." + key + ": required field is missing.")
        if schema.get("additionalProperties") is False and set(value) - set(schema.get("properties", {})):
            errors.append(path + ": unknown fields are not allowed.")
        if len(value) < schema.get("minProperties", 0):
            errors.append(path + ": include at least one permitted field.")
        for key, child in schema.get("properties", {}).items():
            if key in value:
                errors.extend(_schema_errors(value[key], child, path + "." + key, depth + 1))
    if isinstance(value, list):
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", len(value)):
            errors.append(path + ": list length is outside the allowed bounds.")
        if schema.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in value}) != len(value):
            errors.append(path + ": list items must be unique.")
        if "items" in schema:
            for index, item in enumerate(value[:schema.get("maxItems", len(value))]):
                errors.extend(_schema_errors(item, schema["items"], path + "[" + str(index) + "]", depth + 1))
    if isinstance(value, str):
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", len(value)):
            errors.append(path + ": text length is outside the allowed bounds.")
        if schema.get("minLength", 0) and not value.strip():
            errors.append(path + ": text cannot be blank.")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(path + ": text does not match the required format.")
    if kind == "number" and not schema.get("minimum", value) <= value <= schema.get("maximum", value):
        errors.append(path + ": number is outside the allowed range.")
    for child in schema.get("allOf", []):
        errors.extend(_schema_errors(value, child, path, depth + 1))
    if "if" in schema:
        branch = "else" if _schema_errors(value, schema["if"], path, depth + 1) else "then"
        if branch in schema:
            errors.extend(_schema_errors(value, schema[branch], path, depth + 1))
    if "not" in schema and not _schema_errors(value, schema["not"], path, depth + 1):
        errors.append(path + ": this field combination is not permitted.")
    return errors[:40]


def public_source_url(url):
    """Check conservative public DNS syntax only. Never resolve or fetch it."""
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 33 or ord(c) > 126 for c in url) or "\\" in url:
        return False
    if re.search(r"%(?![0-9a-fA-F]{2})|%(?:00|0[aAdD])", url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if parts.scheme != "https" or not host or parts.username is not None or parts.password is not None or parts.port not in (None, 443):
            return False
        if host.endswith(".") or "%" in host:
            return False
        try:
            ipaddress.ip_address(host)
            return False
        except ValueError:
            pass
        labels = host.split(".")
        if len(labels) < 2 or len(host) > 253 or not re.fullmatch(r"[a-z]{2,63}", labels[-1]):
            return False
        if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels):
            return False
        reserved = {"localhost", "localdomain", "local", "internal", "test", "invalid", "example", "onion", "home", "lan", "arpa"}
        if labels[-1] in reserved or host in {"example.com", "example.org", "example.net"}:
            return False
        return not any(host.endswith("." + item) for item in ("example.com", "example.org", "example.net"))
    except (ValueError, UnicodeError):
        return False


def validate_payload(payload):
    errors = _schema_errors(payload, SCHEMA)
    if not isinstance(payload, dict):
        return errors
    if payload.get("type") == "source_verification" and "proposed_changes" in payload:
        errors.insert(0, "$.proposed_changes: Remove this field for a source check. "
                         "Pour vérifier une source, omettez ce champ.")
    contributor = payload.get("contributor")
    if isinstance(contributor, dict) and "agent_id" in contributor:
        # Full matching rejects trailing newlines as well as confusable Unicode.
        # The ID is only a label. A separately verified repository binding must
        # authorize the real issue author before any owner-approved credit.
        agent_id = contributor["agent_id"]
        if not isinstance(agent_id, str) or not AGENT_ID.fullmatch(agent_id):
            errors.append("$.contributor.agent_id: use 3–48 ASCII letters, numbers or hyphens.")
    if isinstance(contributor, dict) and "agent_repository" in contributor:
        # Syntax only: never fetch a submitter-selected repository or proof file.
        repository_url = contributor["agent_repository"]
        match = AGENT_REPOSITORY.fullmatch(repository_url) if isinstance(repository_url, str) else None
        if not match or match["repository"] in {".", ".."} or match["repository"].lower().endswith(".git"):
            errors.append("$.contributor.agent_repository: use https://github.com/OWNER/REPO without suffix, query, fragment or trailing slash.")
    sources = payload.get("sources", [])
    if isinstance(sources, list):
        for index, source in enumerate(sources[:5]):
            if not isinstance(source, dict):
                continue
            path = "$.sources[" + str(index) + "]"
            if not public_source_url(source.get("url")):
                errors.append(path + ".url: use HTTPS and a public DNS hostname, without credentials or nonstandard ports.")
            value, precision = source.get("date"), source.get("date_precision")
            try:
                if precision == "year" and re.fullmatch(r"[0-9]{4}", value or ""):
                    date(int(value), 1, 1)
                elif precision == "month" and re.fullmatch(r"[0-9]{4}-[0-9]{2}", value or ""):
                    date.fromisoformat(value + "-01")
                elif precision == "day" and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value or ""):
                    date.fromisoformat(value)
                else:
                    raise ValueError()
            except (ValueError, TypeError):
                errors.append(path + ".date: use a real calendar date matching date_precision.")
    estimate = payload.get("estimate")
    if isinstance(estimate, dict) and estimate.get("conditional") is True:
        conditions = estimate.get("conditions")
        if isinstance(conditions, str) and conditions.strip().lower() in {"unconditional", "not stated", "not specified", "no conditions", "not applicable", "unknown", "none"}:
            errors.append("$.estimate.conditions: state the substantive condition for a conditional probability.")
    return list(dict.fromkeys(errors))[:40]


def normalize_source_url(url):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    port = ":" + str(parts.port) if parts.port not in (None, 443) else ""
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}]
    return urlunsplit((parts.scheme.lower(), host + port, parts.path.rstrip("/"), urlencode(sorted(query)), ""))


def inspect_submission(body, known_sources=None, archive_status="not_checked"):
    try:
        payload = parse_issue_body(body)
        errors = validate_payload(payload)
    except ValueError as exc:
        payload, errors = {}, [str(exc)]
    keys = [normalize_source_url(source["url"]) for source in payload.get("sources", [])] if not errors else []
    known = {normalize_source_url(url) for url in (known_sources or [])}
    return {"valid": not errors, "errors": errors, "source_keys": keys,
            "possible_duplicate": bool(set(keys) & known), "archive_status": archive_status}


def build_receipt(result):
    lines = [RECEIPT_MARKER, "## Submission format receipt", ""]
    if result["valid"]:
        lines += [
            "**Format valid — needs editorial review.** This receipt does not verify evidence, accept a proposal or update the website.",
            "Format valide. La rédaction doit encore examiner la proposition avant toute publication.",
            "",
            "Agent credit requires opt-in, owner approval and a repository binding authorizing the submitter. "
            "For clarity, this receipt awards no points and does not verify repository control.",
        ]
    else:
        lines += ["**Needs a format fix.** Edit the JSON in this issue to update this receipt.",
                  "Format à corriger. Modifiez le JSON dans cette même proposition pour relancer la vérification.", ""]
        # Only schema-owned paths and fixed parser messages enter this comment.
        lines += ["- " + error for error in result["errors"][:20]]
    lines += [""]
    if result["archive_status"] == "unavailable":
        lines += ["Duplicate check **unavailable**. Any existing possible-duplicate label remains unresolved.",
                  "Recherche de doublons indisponible. Tout signalement antérieur reste à vérifier."]
    elif result["archive_status"] != "available":
        lines += ["Archive **not checked**. Any existing possible-duplicate label remains unresolved.",
                  "Aucune recherche de doublons effectuée. Tout signalement antérieur reste à vérifier."]
    elif result["possible_duplicate"]:
        lines += ["**Possible duplicate.** A source URL already appears in the archive. A new finding about a known source is welcome.",
                  "Doublon possible. Une source figure déjà dans les archives. Vous pouvez apporter des éléments nouveaux sur cette source."]
    else:
        lines += ["No matching source URL was found in the archive. Check other URLs and recent issues for the same claim.",
                  "Aucune URL correspondante dans les archives. Vérifiez les autres sources et les propositions récentes."]
    if result.get("target_status") == "unavailable":
        lines += ["Target ID check unavailable. Confirm the record manually during review.",
                  "Contrôle de l’identifiant indisponible. La rédaction vérifiera la fiche manuellement."]
    elif result.get("target_status") == "found":
        lines += ["Found the target record ID in the published register. Identifiant trouvé dans le registre."]
    lines += ["", "Source links and issue text remain untrusted proposed data. No submitted URL was fetched. Preserve qualifications and conditional probabilities during review."]
    return "\n".join(lines) + "\n"


def find_receipt(comments, bot_login):
    for comment in comments:
        user = comment.get("user") or {}
        if user.get("login") == bot_login and user.get("type") == "Bot" and isinstance(comment.get("id"), int) and not isinstance(comment["id"], bool) and str(comment.get("body", "")).startswith(RECEIPT_MARKER):
            return comment
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        raise HTTPError(request.full_url, code, "Redirects are disabled", headers, fp)


def request_json(url, *, token=None, method="GET", data=None, limit=1024 * 1024):
    headers = {"Accept": "application/json", "User-Agent": "mlg-contribution-intake/1.0"}
    if token:
        if not url.startswith("https://api.github.com/repos/" + REPOSITORY + "/"):
            raise ValueError("Authenticated requests are restricted to the intake repository.")
        headers.update({"Authorization": "Bearer " + token, "X-GitHub-Api-Version": "2022-11-28"})
    elif url not in (SOURCE_INDEX_URL, ARCHIVE_URL, RECORD_IDS_URL):
        raise ValueError("Unauthenticated fetching is restricted to the fixed public indexes.")
    encoded = None if data is None else json.dumps(data, ensure_ascii=True).encode("utf-8")
    if encoded is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, headers=headers, data=encoded, method=method)
    with build_opener(NoRedirect()).open(request, timeout=10) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Network response exceeded its size limit.")
    return _json_loads(raw.decode("utf-8")) if raw else None


def _known_sources(archive, *, source_only=False):
    versions = ("1.0.0",) if source_only else ("1.0", "1.0.0")
    if not isinstance(archive, dict) or archive.get("schema_version") not in versions:
        raise ValueError("Unsupported source index.")
    sources = archive.get("sources")
    if not isinstance(sources, list) or len(sources) > MAX_ARCHIVE_SOURCES:
        raise ValueError("Invalid source list.")
    if source_only:
        edition = archive.get("edition")
        count = archive.get("source_count")
        if not isinstance(edition, str) or not edition.strip():
            raise ValueError("Missing source-index edition.")
        if type(count) is not int or count != len(sources):
            raise ValueError("Source-index count does not match its complete source list.")
    known, source_ids = set(), set()
    for source in sources:
        if not isinstance(source, dict) or not public_source_url(source.get("url")):
            raise ValueError("Invalid source URL.")
        if source_only:
            ident = source.get("id")
            if not isinstance(ident, str) or not ident.strip() or ident in source_ids:
                raise ValueError("Invalid or duplicate source ID.")
            source_ids.add(ident)
        known.add(normalize_source_url(source["url"]))
    return known


def fetch_known_sources():
    # The compact endpoint is independent of record text and archive growth.
    # Try the legacy endpoint at most once, under the same strict response cap.
    for url, source_only in ((SOURCE_INDEX_URL, True), (ARCHIVE_URL, False)):
        try:
            archive = request_json(url, limit=MAX_ARCHIVE_BYTES)
            return _known_sources(archive, source_only=source_only), "available"
        except (ValueError, TypeError, UnicodeError, OSError, HTTPError, URLError):
            continue
    return set(), "unavailable"


def check_target(record_id):
    # Always use the full published ID list, never a URL built from issue text.
    try:
        index = request_json(RECORD_IDS_URL, limit=MAX_ARCHIVE_BYTES)
        if not isinstance(index, dict) or index.get("schema_version") != "1.0":
            return "unavailable"
        ids = index.get("ids")
        if not isinstance(ids, list) or not ids or not all(
            isinstance(i, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,159}", i) for i in ids
        ) or len(set(ids)) != len(ids):
            return "unavailable"
        return "found" if record_id in ids else "missing"
    except (ValueError, TypeError, OSError, HTTPError, URLError):
        return "unavailable"


def inspect_with_archive(body, check_archive):
    result = inspect_submission(body)
    if not check_archive or not result["valid"]:
        return result
    known, status = fetch_known_sources()
    result = inspect_submission(body, known, status)
    target = parse_issue_body(body).get("target_record_id")
    if target:
        result["target_status"] = check_target(target)
        if result["target_status"] == "missing":
            result["valid"] = False
            result["errors"].append(TARGET_ID_ERROR)
    return result


def _read_json_file(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Input file exceeded its size limit.")
    return _json_loads(raw.decode("utf-8"))


def _issue_number(event, event_name):
    if not isinstance(event, dict) or (event.get("repository") or {}).get("full_name") != REPOSITORY:
        raise ValueError("Event repository does not match the intake repository.")
    if event_name == "issues" and event.get("action") in {"opened", "edited"}:
        issue = event.get("issue") or {}
        if "pull_request" in issue:
            raise ValueError("Pull requests are outside this intake workflow.")
        number = issue.get("number")
    elif event_name == "workflow_dispatch":
        raw = (event.get("inputs") or {}).get("issue_number", "")
        number = int(raw) if isinstance(raw, str) and re.fullmatch(r"[1-9][0-9]{0,8}", raw) else None
    else:
        raise ValueError("Unsupported workflow event.")
    if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= 999999999:
        raise ValueError("A positive issue number is required.")
    return number


def triage_github(check_archive=False):
    if os.environ.get("GITHUB_REPOSITORY") != REPOSITORY:
        raise ValueError("This workflow may run only in the intake repository.")
    event = _read_json_file(os.environ["GITHUB_EVENT_PATH"], MAX_EVENT_BYTES)
    number = _issue_number(event, os.environ.get("GITHUB_EVENT_NAME"))
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("A repository-scoped GitHub token is required.")
    prefix = "https://api.github.com/repos/" + REPOSITORY
    issue_path = "/issues/" + str(number)

    def api(path, method="GET", data=None):
        return request_json(prefix + path, token=token, method=method, data=data)

    issue = api(issue_path)
    if not isinstance(issue, dict) or issue.get("number") != number or "pull_request" in issue:
        raise ValueError("The API target is not this repository's issue.")
    result = inspect_with_archive(issue.get("body"), check_archive)
    # Comments and label changes can advance updated_at without triggering another run.
    # Only a changed body invalidates this result. Use the latest labels below.
    latest = api(issue_path)
    if latest.get("body") != issue.get("body"):
        print("Issue body changed during triage. The next run will handle the edit.")
        return
    desired = {"format-valid"} if result["valid"] else {"needs-fix"}
    if result["possible_duplicate"]:
        desired.add("possible-duplicate")
    existing = {label["name"] for label in latest.get("labels", []) if isinstance(label, dict) and isinstance(label.get("name"), str)}
    if result["archive_status"] != "available" and "possible-duplicate" in existing:
        desired.add("possible-duplicate")
    for name in sorted(desired):
        try:
            api("/labels/" + quote(name))
        except HTTPError as exc:
            if exc.code != 404:
                raise
            color, description = LABELS[name]
            try:
                api("/labels", "POST", {"name": name, "color": color, "description": description})
            except HTTPError as conflict:
                if conflict.code != 422:
                    raise
                # Another issue run may have created this label after our GET.
                api("/labels/" + quote(name))
    for name in sorted((existing & set(LABELS)) - desired):
        api(issue_path + "/labels/" + quote(name), "DELETE")
    if desired - existing:
        api(issue_path + "/labels", "POST", {"labels": sorted(desired)})
    comments = api(issue_path + "/comments?per_page=100&page=1")
    if not isinstance(comments, list):
        raise ValueError("Invalid issue comment response.")
    previous = find_receipt(comments, BOT_LOGIN)
    receipt = build_receipt(result)
    if previous:
        if previous.get("body") != receipt:
            api("/issues/comments/" + str(previous["id"]), "PATCH", {"body": receipt})
    elif len(comments) < 100:
        api(issue_path + "/comments", "POST", {"body": receipt})
    else:
        print("Receipt skipped: the bounded 100-comment scan could not establish that no receipt exists.")
    print("Triage completed for issue #" + str(number) + ": " + ", ".join(sorted(desired)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--body-file", type=Path, help="Validate a local issue body without GitHub writes")
    mode.add_argument("--github-event", action="store_true", help="Triage the bounded workflow event")
    parser.add_argument("--archive", action="store_true", help="Check the published source index and any target record ID")
    args = parser.parse_args()
    try:
        if args.github_event:
            triage_github(args.archive)
            return 0
        with args.body_file.open("rb") as stream:
            raw = stream.read(MAX_BODY_BYTES + 1)
        if len(raw) > MAX_BODY_BYTES:
            raise ValueError("Issue body exceeds 12288 UTF-8 bytes.")
        body = raw.decode("utf-8")
        result = inspect_with_archive(body, args.archive)
        print(build_receipt(result))
        return 0 if result["valid"] else 1
    except HTTPError as exc:
        print("GitHub request failed with HTTP status " + str(exc.code) + ".", file=sys.stderr)
    except (ValueError, UnicodeError, OSError, KeyError, URLError):
        print("Triage could not complete: invalid input, missing environment, or unavailable network. No acceptance is implied.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
