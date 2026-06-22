# PAN Demo Generator

Generates PAN images, scanned PDFs, selectable-text digital PDFs, and matching ground-truth JSON.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
uv --cache-dir .uv-cache pip install --python .venv/bin/python -r requirements.txt
```

## Generate

```bash
uv --cache-dir .uv-cache run python pan_demo_generator.py --sample --pdf-type both
uv --cache-dir .uv-cache run python pan_demo_generator.py --sample-batch --pdf-type both
```

`--pdf-type` supports `scanned`, `digital`, or `both` and defaults to `both`.

## Outputs

```text
outputs/
├── pan/
│   ├── image/
│   └── pdf/
│       ├── scanned/
│       └── digital/
└── ground_truth/
    ├── image/
    └── pdf/
        ├── scanned/
        └── digital/
```

Scanned PDFs contain 12 visual-quality variants. Digital PDFs contain six one-page selectable-text variants:

```text
clean_digital
rotated_page
skewed_text
cropped_page
partial_content
low_contrast_text
```

Every PDF has matching JSON with `pdf_type`, `variant`, and page mapping. Cropped and partial-content JSON identifies fields intentionally unavailable for evaluation.

## Clear Outputs

```bash
uv --cache-dir .uv-cache run python pan_demo_generator.py --clear-output
```

Clear and regenerate:

```bash
uv --cache-dir .uv-cache run python pan_demo_generator.py --clear-output --sample-batch --pdf-type both
```
