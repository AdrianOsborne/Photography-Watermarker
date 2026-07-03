# Photo Sample Watermarker

Photo Sample Watermarker is a Windows application for photographers to quickly generate watermarked sample copies of an entire photoshoot.

## Features

- Batch watermark an entire folder while leaving the original images untouched
- Automatic live preview using the first image in the selected folder
- Custom photographer name included in the watermark
- Adjustable output scale from 10% to 100% of the original image size
- Choose the output format:
  - JPG
  - PNG
  - WEBP
  - TIFF
- Automatically creates an output folder named `<InputFolder>_samples`

## Watermark

The watermark is designed to clearly indicate that the images are preview copies.

Example:

```
UNEDITED SAMPLE • COPYRIGHT JOHN SMITH • NOT FOR USE OR DISTRIBUTION
```

If no photographer name is entered:

```
UNEDITED SAMPLE • NOT FOR USE OR DISTRIBUTION
```

A semi transparent diagonal "SAMPLE" watermark is also applied across each image.