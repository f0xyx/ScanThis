# ScanThis

**Symbol-aware code intelligence and data flow auditing for real developers.**

ScanThis is a local-first static analysis CLI built for codebase archaeology, refactor planning, and security auditing. Unlike generic grep-based tools, ScanThis understands the structural relationships between symbols, tracing everything from authentication guards to data mutation flows.

Designed to be **developer-first**, it prioritizes evidence over noise, providing category-specific reasoning for risks and hotspots while filtering out trivial boilerplate.

---

## 🚀 Key Capabilities

*   **🔍 Structural Discovery**: Instant inventory of functions, classes, and public API surface areas across Python, JavaScript, TypeScript, Go, and PHP.
*   **🛡️ Intelligence & Auditing**: Automated detection of high-risk security boundaries, brittle hotspots, and technical debt hotspots.
*   **🔄 Data Flow Mapping**: Uncover the "hidden" logic of your app including mutation flows, schema usage, and state transitions.
*   **🛠️ Refactor Operations**: Prioritize cleanup with impact-aware blast radius analysis, orphan route detection, and logic duplication reports.
*   **📉 Snapshots & Baselines**: Save structural baselines and diff them over time to ensure refactors stay on track.

## 📦 Installation

ScanThis is designed to run in your local environment. 

```bash
# Register the scanthis command in editable mode
pip install -e .

# Verify the installation
scanthis doctor
```

ScanThis features an **auto-bootstrap** layer that automatically handles optional dependencies like `rich` and `watchdog` on the first run.

## ⏱️ Quick Start

Get immediate value in 30 seconds:

1.  **Scan your project**: `scanthis scan`
2.  **Audit Security**: `scanthis risk --explain`
3.  **Inspect a critical function**: `scanthis explain requireUser --full`
4.  **Map your API health**: `scanthis route-health`
5.  **Save a baseline**: `scanthis snapshot save v1-baseline`

---

## 📑 Command Reference

### 1. Discovery & Inventory
Commands used to map out what exists in the codebase.
*   `scanthis scan [path]` : Manually trigger a scan (default: `.`).
*   `scanthis find <keyword>` : Smart search for symbols or files.
*   `scanthis list <type>` : List symbols by category (`func`, `class`, `route`, `event`, `api`).
*   `scanthis entrypoints` : Identify public surface areas and startup logic.
*   `scanthis stats` : High-level health metrics and density statistics.

### 2. Deep Intelligence
Analyze the "why" and "how" of your code.
*   `scanthis risk` : Identify high-risk security/auth areas. Use `--explain` for evidence.
*   `scanthis hotspots` : Spot brittle code based on complexity and connectivity.
*   `scanthis explain <symbol>` : 360-degree intelligence (Risk, Hotspots, Usages).
*   `scanthis impact <symbol>` : Transitive blast radius (who depends on this?).
*   `scanthis trace <symbol>` : Visual tree of the call flow/depth.

### 3. Domain & Architecture
Map the behavioral boundaries of the application.
*   `scanthis guard-map` : Link middleware/guards to the routes they protect.
*   `scanthis mutation-map` : Track data read/write/delete flows.
*   `scanthis schema-usage` : Inventory which fields and keys are used where.
*   `scanthis state-flow` : Infer status/state transitions from code logic.
*   `scanthis contracts` : Check alignment between Frontend requests and Backend handlers.

### 4. Cleanup & Maintenance
Operational tools for technical debt reduction.
*   `scanthis dead-code` : Detect unreachable function/method candidates.
*   `scanthis dup-logic` : Find fragments of duplicated business logic.
*   `scanthis orphan-routes` : Identify routes missing functional handlers.
*   `scanthis cleanup-plan` : Ranked list of refactor priorities.
*   `scanthis rename-preview` : Safe preview of renaming impact before touching code.

### 5. Baselines & Infrastructure
*   `scanthis snapshot` : Save, list, or diff structural state.
*   `scanthis watch` : Real-time background indexing as you edit.
*   `scanthis tune` : Manual overrides to ignore/demote/pin results.
*   `scanthis playbook` : Run packaged audit sequences (e.g. `auth-audit`).

---

## 🏗️ Operational Workflows

### 🔐 Auditing Authentication Boundaries
1.  Run `scanthis guard-map` to see which functions are acting as barriers.
2.  Run `scanthis guard-coverage` to find routes that lack clear protection.
3.  Focus on outliers with `scanthis explain <AuthMiddleware> --full`.

### 🗄️ Planning Data Mutations
1.  Run `scanthis mutation-map --focus payment` to see all sites touching payment data.
2.  Use `scanthis schema-usage` to ensure the correct keys are being accessed.
3.  Trace the impact of a change with `scanthis impact <SaveFunction>`.

### 🧹 Executing a Cleanup Sprint
1.  Check for obvious wins: `scanthis dead-code`.
2.  Prioritize complex debt: `scanthis cleanup-plan --safe-only`.
3.  Save a baseline: `scanthis snapshot save pre-cleanup`.
4.  After refactoring, verify with `scanthis snapshot diff pre-cleanup`.

---

## 📂 Local State & Configuration

ScanThis keeps state local to your repository to ensure privacy and speed.

*   **`.scanthis/`**: The local state directory. Contains `index.json`, `cache`, and `snapshots/`.
*   **`.scanthisignore`**: Standard ignore file (glob patterns) to exclude tests, node_modules, or generated code.
*   **`.scanthis/tuning.json`**: Permanent overrides for analysis results (managed via `scanthis tune`).

---

## ⚡ Heuristics & Limitations

ScanThis uses **static heuristic analysis** rather than dynamic execution. This brings massive speed and privacy benefits but comes with trade-offs:

1.  **Probabilistic Logic**: Features like "Duplicate Logic" and "Unused Fields" use structural fingerprinting. They identify *candidates* for review, not absolute truth.
2.  **Dynamic Dispatch**: In languages like JavaScript/Python, highly dynamic object access or reflection can occasionally obscure a call path.
3.  **Heuristic Classification**: Symbol "families" (e.g., `security`, `data-mutation`) are identified via pattern matching on naming and internal signals.
4.  **Language Support**: Full structural depth is optimized for Python and JavaScript, with evolving support for Go, PHP, and TypeScript.

*Always use ScanThis as a decision-support tool, not a replacement for domain expertise.*

---

## 🧪 Troubleshooting

*   **Stale Results**: If you've made massive structural changes, run `scanthis scan .` to force a full re-index.
*   **Missing Commands**: Run `scanthis doctor` to verify your installation and dependencies.
*   **Noisy Output**: Ensure your `.scanthisignore` includes your `tests/` and `dist/` folders to focus the audit on business logic.

---

*ScanThis Intelligence: Evidence you can trust.*
