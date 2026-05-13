#!/usr/bin/env python3
"""
Pre-push secret scanner.

Usage:
    python scripts/pre_push_check.py

Exit codes:
    0 = safe to push
    1 = secrets detected — push BLOCKED

Install as git hook:
    cp scripts/pre_push_check.py .git/hooks/pre-push
    chmod +x .git/hooks/pre-push   (Linux/Mac)
"""

import json
import os
import re
import sys

# ─── Configuration ────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Patterns that indicate real secrets
SECRET_PATTERNS = [
    (r"sk-ant-[a-zA-Z0-9_-]{20,}", "Anthropic API key"),
    (r"sk-[a-zA-Z0-9]{32,}", "OpenAI-style API key"),
    (r"AIza[a-zA-Z0-9_-]{30,}", "Google API key"),
    (r"ghp_[a-zA-Z0-9]{36,}", "GitHub personal access token"),
    (r"gho_[a-zA-Z0-9]{36,}", "GitHub OAuth token"),
    (r"github_pat_[a-zA-Z0-9_]{22,}", "GitHub fine-grained PAT"),
    (r"AKIA[A-Z0-9]{16}", "AWS access key ID"),
    (r"Bearer\s+[a-zA-Z0-9._-]{30,}", "Bearer token"),
    (r"-----BEGIN (RSA |EC )?PRIVATE KEY-----", "Private key file"),
]

# Directories to skip entirely
SKIP_DIRS = {
    ".git", "node_modules", "venv", ".venv", "env", "ENV",
    "venv_new", "__pycache__", ".pytest_cache", "dist", "build",
    ".vite", ".mypy_cache", ".ruff_cache", ".eggs",
}

# Files to skip
SKIP_FILES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "pre_push_check.py",  # don't flag ourselves
}

# Only scan these extensions + dotfiles
SCAN_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".json", ".env",
    ".yml", ".yaml", ".toml", ".cfg", ".ini", ".sh", ".bat",
    ".md", ".txt", ".html", ".css",
}

# Values that are known safe (placeholders/test values)
SAFE_PLACEHOLDERS = {
    "test-api-key",
    "your_api_key_here",
    "your_key_here",
    "sk-test",
    "sk-placeholder",
    "your-api-key",
}

# ─── Scanner ──────────────────────────────────────────────────────────────────


def scan_file(filepath: str) -> list:
    """Scan a single file for secret patterns."""
    findings = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line_num, line in enumerate(f, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                # Skip pure comments
                if stripped.startswith("#") or stripped.startswith("//"):
                    continue

                for pattern, description in SECRET_PATTERNS:
                    matches = re.findall(pattern, stripped)
                    for match in matches:
                        # Skip known safe placeholders
                        if any(safe in match.lower() for safe in SAFE_PLACEHOLDERS):
                            continue
                        # Skip short matches (false positives)
                        if len(match) < 20:
                            continue

                        masked = match[:8] + "..." + match[-4:] if len(match) > 16 else match
                        findings.append({
                            "file": os.path.relpath(filepath, PROJECT_ROOT),
                            "line": line_num,
                            "type": description,
                            "value_masked": masked,
                            "length": len(match),
                        })
    except (PermissionError, OSError):
        pass
    return findings


def scan_for_env_files() -> list:
    """Check for .env files that shouldn't exist in the repo."""
    findings = []
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f == ".env" or (f.startswith(".env.") and f != ".env.example"):
                filepath = os.path.join(root, f)
                findings.append({
                    "file": os.path.relpath(filepath, PROJECT_ROOT),
                    "line": 0,
                    "type": "Env file with potential secrets",
                    "value_masked": f"File exists: {f}",
                    "length": 0,
                })
    return findings


def scan_project() -> list:
    """Full project scan."""
    all_findings = []

    # Check for .env files first
    all_findings.extend(scan_for_env_files())

    # Scan file contents
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for filename in files:
            if filename in SKIP_FILES:
                continue
            ext = os.path.splitext(filename)[1].lower()
            if ext not in SCAN_EXTENSIONS and not filename.startswith(".env"):
                continue
            filepath = os.path.join(root, filename)
            all_findings.extend(scan_file(filepath))

    return all_findings


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> int:
    print("=" * 60)
    print("  PRE-PUSH SECRET SCANNER")
    print("=" * 60)
    print(f"  Scanning: {PROJECT_ROOT}")
    print()

    findings = scan_project()

    if findings:
        print("  ❌  SECRET DETECTED — PUSH BLOCKED")
        print()
        print(f"  Issues found: {len(findings)}")
        print("-" * 60)

        for i, f in enumerate(findings, 1):
            print(f"\n  [{i}] {f['type']}")
            print(f"      File:  {f['file']}")
            if f["line"]:
                print(f"      Line:  {f['line']}")
            print(f"      Value: {f['value_masked']}")
            print(f"      Fix:   Use os.getenv() or delete the file")

        print()
        print("-" * 60)
        result = {
            "status": "blocked",
            "issues_found": len(findings),
            "details": findings,
        }
        print(json.dumps(result, indent=2))
        print()
        print("  ❌  DO NOT PUSH. Fix all issues first.")
        return 1

    else:
        print("  ✅  SAFE TO PUSH — NO SECRETS FOUND")
        print()
        result = {
            "status": "safe",
            "issues_found": 0,
            "details": [],
        }
        print(json.dumps(result, indent=2))
        return 0


if __name__ == "__main__":
    sys.exit(main())
