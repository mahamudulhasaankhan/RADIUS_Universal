# Project Patterns

Ei file-e project-er coding/structure/workflow patterns document kora hobe, jate future AI/agent same pattern follow korte pare.

## 1) Repository Structure

```text
.
├── AGENTS.md
├── README.md
├── deploy.sh
├── app/                  # Django source
├── deploy/               # service/reference files
├── docs/                 # structured memory: changelog, decisions, patterns, MCP setup
├── freeradius/           # FreeRADIUS config overlay
├── web/                  # Apache landing page
└── .agents/
    └── skills/
        ├── project-workflow/SKILL.md
        └── git-auto-commit/SKILL.md
```

## 2) Workflow Pattern (Mandatory)

- Follow `.agents/skills/project-workflow/SKILL.md`.
- Phases: **Analysis -> Planning (approval) -> Execution -> Verification**.
- No assumptions. No unauthorized delete/change. No unnecessary features.

## 3) Memory/Logging Pattern

- **Change history**: `docs/CHANGELOG.md`
- **Decisions/ADR**: `docs/DECISIONS.md`
- **Patterns/standards**: `docs/PATTERNS.md`
- **MCP setup guidance**: `docs/MCP_SETUP.md`

Rule: Plan/change log/docs memory update kora jabe kono permission chara, kintu project code/structure change/delete er jonno explicit approval lagbe.

## 4) Deploy Pattern

- Main installer: `bash ./deploy.sh` (system-level, needs root/sudo).
- Source-of-truth bundle folders: `app/`, `freeradius/`, `web/`, `deploy/`.
- `deploy.sh` legacy tar fallback support kore, kintu default flow tar-free.

## 5) Safety Pattern

- Secrets/API keys docs/config-e hardcode kora jabe na.
- Destructive actions (DB reset, delete, overwrite) explicit approval chara na.
- Existing user changes unexpected hole stop kore user-er instruction nite hobe.

## 6) Git Auto-Commit Pattern

- Skill: `.agents/skills/git-auto-commit/SKILL.md`.
- Trigger: `project-workflow` Phase 4 verification pass হওয়ার পর, যদি ওই task-এ ফাইল change হয়ে থাকে।
- Scope: শুধু ওই task-এর ফাইল explicit path দিয়ে stage হবে; `git add -A` / `git add .` নিষিদ্ধ।
- Flow: commit (Conventional Commits: `type(scope): summary`) → `git push origin <current-branch>`।
- Unrelated/uncommitted user changes untouched থাকবে; force push/rebase/amend কখনো না।

