"""
Patch 01: [Short Name]

Problem: [What's wrong]
Fix: [What this patch does]
"""

TITLE = "Short Title Here"
DESCRIPTION = "One-line description of what this patch does."
FILES_MODIFIED = [
    "src/example.py",
    "config/settings.yaml",
]
DEPENDS_ON = []  # e.g. [1] if this requires patch 01 first


def preview(project_root):
    """Show what this patch will change (no modifications)."""
    print("    1. example.py — Add new_function()")
    print("    2. settings.yaml — Add new_setting: true")


def apply(project_root):
    """Apply the patch. project_root is a Path object."""

    # ── Example: Modify an existing file ───────────────────────
    target = project_root / "src" / "example.py"
    code = target.read_text()

    new_code = '''
def new_function():
    """Added by patch 01."""
    return True
'''

    # Insert before a known marker
    marker = "def existing_function("
    if marker in code:
        code = code.replace(marker, new_code + "\n" + marker)
        target.write_text(code)
        print("    ✓ Added new_function() to example.py")
    else:
        print("    ⚠ Could not find marker — manual update needed")

    # ── Example: Create a new file ─────────────────────────────
    new_file = project_root / "config" / "new_config.yaml"
    new_file.parent.mkdir(parents=True, exist_ok=True)
    new_file.write_text("setting: value\n")
    print("    ✓ Created config/new_config.yaml")

    # ── Example: Append to a file ──────────────────────────────
    readme = project_root / "README.md"
    if readme.exists():
        with open(readme, "a") as f:
            f.write("\n## New Section\nAdded by patch 01.\n")
        print("    ✓ Updated README.md")
