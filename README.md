# PAN-card-generator-using-python

Generate demo PAN-card-style images for OCR and extraction testing.

The generator creates one clean PDF plus multiple image variants:

```text
clean
rotated
blurred
cropped
skewed
compressed
mobile_photo
```

Each image has a matching JSON label in:

```text
outputs/ground_truth/
```

Run one sample:

```bash
source .venv/bin/activate
python pan_demo_generator.py --sample
```

Run a batch:

```bash
python pan_demo_generator.py --sample-batch
```

Run with your own values:

```bash
python pan_demo_generator.py \
  --record-id 101 \
  --fullname "Priya Sharma" \
  --fathername "Rajesh Sharma" \
  --dob 1994-03-18 \
  --gender female \
  --pan-number ABCPS1234D
```

Outputs are saved to:

```text
outputs/pan/
outputs/ground_truth/
```

Reusable image assets are kept locally in:

```text
assets/
```

All generated cards are synthetic demo documents and include demo markings.
