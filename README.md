# Patcher

Drop-in patch manager for any project. Applies versioned code patches with git integration.

## Setup

Copy `patcher.py` and `patches/` into your project root.

```
your-project/
├── patcher.py
├── patches/
│   ├── patch_01_example.py
│   ├── patch_02_something.py
│   └── ...
└── (your code)
```

## Usage

```bash
python patcher.py status          # See applied/pending
python patcher.py preview 1       # See what patch 1 does
python patcher.py apply 1         # Apply patch 1
python patcher.py apply all       # Apply all pending
python patcher.py rollback 1      # Revert patch 1
```

## Writing a Patch

Create `patches/patch_XX_name.py`:

```python
TITLE = "Short Title"
DESCRIPTION = "What it does."
FILES_MODIFIED = ["src/file.py"]
DEPENDS_ON = []  # patch numbers this requires

def preview(project_root):
    print("    1. file.py — Description of change")

def apply(project_root):
    # project_root is a Path object
    target = project_root / "src" / "file.py"
    code = target.read_text()
    # ... modify code ...
    target.write_text(code)
    print("    ✓ Done")
```

## Rules

- File naming: `patch_XX_name.py` where XX is zero-padded number
- Patches apply in number order
- `DEPENDS_ON = [1, 2]` means patches 1 and 2 must be applied first
- Each patch gets its own git branch and merge commit
- Rollback does `git revert` on the merge
- State tracked in `data/patch_log.json`
