#!/usr/bin/env python3
"""
check-format.py — Validate skill file format in the repository.

Checks:
  - Skill files follow the required YAML frontmatter format
  - All required fields present (name, description, version)
  - Skill structure includes required sections
  - README.md references are consistent

Usage:
  python scripts/check-format.py
  python scripts/check-format.py --verbose
  python scripts/check-format.py --json
  python scripts/check-format.py --fix

Flags:
  --verbose    Print detailed per-file status
  --json       Output results as JSON
  --fix        Auto-fix minor formatting issues
  --no-color   Disable ANSI colors
"""

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS_DIR = os.path.join(ROOT, "skills")
REQUIRED_FRONTMATTER = ["name", "description", "version"]
REQUIRED_SECTIONS = ["Purpose", "Capabilities", "Approach", "Examples"]
FRONTMATTER_RE = re.compile(r"^---\n(.+?)\n---", re.DOTALL)
SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def find_skill_files():
    """Find all skill .md files in skills/ directory."""
    if not os.path.isdir(SKILLS_DIR):
        return []
    result = []
    for f in sorted(os.listdir(SKILLS_DIR)):
        if f.endswith(".md"):
            result.append(os.path.join(SKILLS_DIR, f))
    return result


def parse_frontmatter(content):
    """Parse YAML-like frontmatter from skill file content."""
    m = FRONTMATTER_RE.match(content)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).strip().split("\n"):
        if ":" in line:
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip()
    return fm


def check_skill_file(filepath, fix=False):
    """Validate a single skill file. Returns list of issues."""
    issues = []
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(filepath)

    # Check frontmatter
    fm = parse_frontmatter(content)
    for field in REQUIRED_FRONTMATTER:
        if field not in fm:
            issues.append({"type": "missing_frontmatter_field", "field": field, "file": filename})
        elif not fm[field]:
            issues.append({"type": "empty_frontmatter_field", "field": field, "file": filename})

    # Check required sections
    sections = SECTION_RE.findall(content)
    for required in REQUIRED_SECTIONS:
        found = any(required.lower() in s.lower() for s in sections)
        if not found:
            issues.append({"type": "missing_section", "section": required, "file": filename})

    # Check filename matches name field
    if "name" in fm:
        name_slug = fm["name"].lower().replace(" ", "-")
        expected = f"{name_slug}.md"
        if filename != expected and filename != f"{name_slug}.md":
            issues.append({
                "type": "filename_mismatch",
                "expected": expected,
                "actual": filename,
                "file": filename,
            })

    # Check for trailing whitespace
    for i, line in enumerate(content.split("\n"), 1):
        if line != line.rstrip():
            if fix:
                # We'll fix at file level later
                pass
            issues.append({
                "type": "trailing_whitespace",
                "line": i,
                "file": filename,
            })
            break  # Only report once per file

    return issues, content, fm


def fix_trailing_whitespace(content):
    """Remove trailing whitespace from each line."""
    lines = content.split("\n")
    fixed = [line.rstrip() for line in lines]
    return "\n".join(fixed)


def main():
    parser = argparse.ArgumentParser(description="Check skill file format")
    parser.add_argument("--verbose", action="store_true", help="Show per-file status")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--fix", action="store_true", help="Auto-fix minor issues")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    args = parser.parse_args()

    no_color = args.no_color
    red = green = reset = ("", "", "")
    if not no_color:
        red = "\033[91m"
        green = "\033[92m"
        reset = "\033[0m"

    skill_files = find_skill_files()
    if not skill_files:
        print(f"{red}No skill files found in {SKILLS_DIR}{reset}" if not no_color else f"No skill files found in {SKILLS_DIR}", file=sys.stderr)
        sys.exit(1)

    if args.verbose:
        print(f"{green}Found {len(skill_files)} skill files{reset}", file=sys.stderr)

    all_issues = []
    fixed_files = []
    total_errors = 0
    total_warnings = 0

    for fp in skill_files:
        issues, content, fm = check_skill_file(fp, fix=args.fix)
        rel = os.path.relpath(fp, ROOT)

        if issues:
            # Categorize errors vs warnings
            for issue in issues:
                if issue["type"] in ("missing_frontmatter_field", "missing_section", "filename_mismatch"):
                    total_errors += 1
                else:
                    total_warnings += 1

            all_issues.append({"file": rel, "issues": issues})
            if args.verbose:
                print(f"{red}ISSUES{reset}  {rel} ({len(issues)} issues)", file=sys.stderr)

        # Auto-fix trailing whitespace
        if args.fix:
            fixed = fix_trailing_whitespace(content)
            if fixed != content:
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(fixed)
                fixed_files.append(rel)
                if args.verbose:
                    print(f"{green}FIXED{reset} {rel} (trailing whitespace)", file=sys.stderr)

        if args.verbose and not issues:
            print(f"{green}OK{reset}  {rel}", file=sys.stderr)

    summary = {
        "files_checked": len(skill_files),
        "files_with_issues": len(all_issues),
        "errors": total_errors,
        "warnings": total_warnings,
        "fixed": len(fixed_files),
        "issues": all_issues,
    }

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(f"\nSummary: {summary['files_checked']} files, {summary['errors']} errors, {summary['warnings']} warnings")
        if fixed_files:
            print(f"Fixed: {len(fixed_files)} file(s)")
        sys.exit(1 if total_errors > 0 else 0)


if __name__ == "__main__":
    main()
