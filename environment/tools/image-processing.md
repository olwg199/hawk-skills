# Image processing

- You MUST check required dependencies before processing images (Python, venv, Pillow, CairoSVG, native Cairo).
  If anything is missing, ask for approval, install it yourself, verify it works and resume the task.
  Install only what the task requires.
- Process each batch in one Python process.
- Use Pillow (`PIL`) for resizing, cropping, compositing, text, format conversion and pixel comparisons.
- Use CairoSVG (`cairosvg`) for SVG rendering and export to PNG or PDF.
- If an SVG renders incorrectly, report the issue before switching tools.
