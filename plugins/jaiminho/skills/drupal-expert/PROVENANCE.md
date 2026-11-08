# Provenance: drupal-expert

Third-party skill bundled in the jaiminho plugin. Checked on 2026-11-06.

| Field | Value | How it was determined |
|---|---|---|
| Source of this copy | The `drupal-expert` skill installed in one of the user's projects with the `agr` tool. `.agr.json` is kept unchanged: `"handle": "madsnorgaard/drupal-expert"`, `"source": "github"` | `.agr.json` in this folder |
| Upstream repository | https://github.com/madsnorgaard/drupal-agent-resources, file `.claude/skills/drupal-expert/SKILL.md`. GitHub redirects `madsnorgaard/agent-resources` there; `madsnorgaard/drupal-expert` does not exist as a repository | GitHub page and API, 2026-11-06 |
| Upstream version | Commit `0d18d0e4e79f70a0c7937d81ad917a84536afb68` (2026-01-19, "Add AI-Assisted Development Patterns section"). The installed `SKILL.md` was byte-identical to the file at that commit (sha256 `15e924220d1b41ae135d0f19ec24fabb081ef60e882e30df8ff630ec28e68b91`). Later upstream commits (2026-03-06, 2026-04-14) changed the file and are not included | `cmp` against the raw file at each commit |
| Installed on | 2026-02-18 | file dates of `.agr.json` and `SKILL.md` in the source copy |
| License | **Not stated in this copy**: no LICENSE file, no license line in `SKILL.md` or `.agr.json`. Upstream: the README's "License" section says "MIT", but the repository has no LICENSE file and GitHub detects no license (API `"license": null`). MIT is the author's stated intent, without the license text that MIT requires to be distributed with copies | README, raw `LICENSE` and `LICENSE.md` URLs (404), GitHub API |
| Upstream content | The upstream skill folder contains only `SKILL.md` | GitHub contents API |

## Local changes

None. `SKILL.md` is byte-identical to the upstream file at the commit above (sha256
`15e924220d1b41ae135d0f19ec24fabb081ef60e882e30df8ff630ec28e68b91`, checked again on
2026-11-06 after the change below). The folder holds only `SKILL.md`, `.agr.json` and this file.

Removed on 2026-11-06 (contract amendment 3): the first build added an `allowed-tools`
front matter line, a "Bundled references" section at the end of `SKILL.md`, and a
`references/` folder with notes the user wrote for one Drupal multisite project (files dated
2026-02-19 to 2026-02-23 in the source copy). Those notes were not upstream material and the
upstream license did not cover them. Without them the skill reads no bundled file, needs no
`allowed-tools` rule, and the model can start it in every permission mode.
