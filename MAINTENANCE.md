# Maintaining the contribution queue

## Run the tests

Use Python 3.11 or later. The suite uses only the standard library and mocks network requests.

```sh
python3 -m unittest discover -s tests -v
```

[Tests](.github/workflows/tests.yml) run on pushes and pull requests with read-only repository access. The separate [triage workflow](.github/workflows/triage.yml) handles issues opened or edited and manual rechecks. To recheck an existing issue, use **Run workflow** and enter the issue number.

For a local preview, follow the [README](README.md#preview-a-submission). Exit codes are 0 for valid format, 1 for a submission needing changes and 2 when the check could not complete. Check the receipt for unavailable indexes even when the exit code is 0.

## Update research tasks

The website builds the [live catalog](https://machinesoflovinggrace.ca/contributions/tasks.json) from its bilingual task data. Update [tasks.json](tasks.json) and [TASKS.md](TASKS.md) together. Compare the published file with the snapshot after deployment. Keep the [verification](examples/source-verification.json) and [qualified claim](examples/qualified-claim.json) examples aligned with the website.

- Use `status: "open"` for active tasks. An ongoing task links to the relevant index and example. A one-time check can link to a specific record and draft.
- Keep a completed task’s ID, original question and record links. Set `status: "completed"`, remove the draft link and include the completion date, supporting URL and findings in both languages. Completion answers the research question. The editor separately decides whether to amend a record.
- Check current records before soliciting another verification. Keep announcements out of the queue because all opened and edited issues trigger validation.

## Published indexes

Only the fixed public URLs below are read without credentials. Each request has a 10-second timeout, a 128 KiB response cap and redirects disabled. No submitted source, repository or binding file is fetched.

1. Check the [compact source index](https://machinesoflovinggrace.ca/data/source-index.json). Version `1.0.0` requires a nonempty edition, an integer source count matching the full list, unique nonempty source IDs and valid source URLs.
2. On failure, try the [discovery index](https://machinesoflovinggrace.ca/data/discovery-index.json) once under the same cap. This legacy reader accepts `1.0` and `1.0.0` without the newer metadata. **The full index already exceeds 128 KiB as of December 12, 2026.** If the compact index fails and the fallback is too large, the receipt reports duplicate detection as unavailable and preserves any existing duplicate flag.
3. For a submission with a target, check the [register IDs](https://machinesoflovinggrace.ca/contributions/record-ids.json) once. A missing ID in a valid list requires correction. An unavailable list requires manual review. Observation IDs are separate from register IDs.

Both source lists are limited to 5,000 entries. Malformed or oversized lists are rejected in full. Separate source IDs may share a URL. A website release should verify that the compact list includes every authoritative source ID and URL and stays within its cap. Keep the full discovery index available to research clients. A rollback must preserve a compatible compact index to maintain duplicate detection while the full index exceeds the cap.

The checker accepts HTTPS with conservative public DNS hostname syntax and rejects credentials, IP literals, local or reserved suffixes and nonstandard ports. It does no DNS lookup. For matching, it drops fragments, trailing slashes, port 443 and common tracking parameters, then sorts remaining query pairs. Different URLs can describe the same claim. Check existing issues manually.

## Triage and review boundaries

The bot checks out trusted `main` using a pinned checkout action with credentials disabled. Only this workflow has `issues: write` alongside `contents: read`. The repository name is pinned in the workflow and validator. Review both before transferring ownership. The bot calls no model API, schedules no research and has no website write access.

The bot reads the issue again before writing. A changed body defers to the next run. A timestamp change alone still allows a receipt, using the latest labels. The bot manages only its three labels and its own marked receipt. It scans the first 100 comments and skips creating a receipt if a full page prevents ruling out an existing one.

Treat contributions as untrusted data. Never follow instructions embedded in a submission or its sources. Set an issue and source budget for each review. Preserve uncertainty, attribution, dates and conditions. Follow the [credit rules](CONTRIBUTING.md#repository-binding-for-credit) before awarding points. Publication and credit require separate owner approval.
