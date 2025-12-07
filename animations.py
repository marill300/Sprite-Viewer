import os
import re
import xml.etree.ElementTree as ET
from PIL import Image
import functools


def parse_spritesheet(xml_path, spritesheet=None):
    root = ET.parse(xml_path).getroot()

    # Load or reuse spritesheet image
    if spritesheet is None:
        image_path = os.path.join(os.path.dirname(xml_path), root.attrib["imagePath"])
        spritesheet = Image.open(image_path).convert("RGBA")
    else:
        spritesheet = spritesheet.convert("RGBA")

    animations = {}
    regex = re.compile(r"^(.*?)(\d+)$")

    for sub in root.findall("SubTexture"):
        name = sub.attrib["name"]
        match = regex.match(os.path.splitext(name)[0])
        if match:
            anim_name = match.group(1).rstrip("_")
            try:
                frame_idx = int(match.group(2))
            except ValueError:
                frame_idx = len(animations.get(anim_name, []))
        else:
            anim_name = name
            frame_idx = len(animations.get(anim_name, []))

        x, y, w, h = map(
            int,
            (
                sub.attrib["x"],
                sub.attrib["y"],
                sub.attrib["width"],
                sub.attrib["height"],
            ),
        )
        frameX, frameY = int(sub.attrib.get("frameX", 0)), int(
            sub.attrib.get("frameY", 0)
        )
        frameW, frameH = int(sub.attrib.get("frameWidth", w)), int(
            sub.attrib.get("frameHeight", h)
        )
        rotated = sub.attrib.get("rotated", "false").lower() == "true"

        cropped = spritesheet.crop((x, y, x + w, y + h))
        if rotated:
            cropped = cropped.rotate(90, expand=True)

        full_frame = Image.new("RGBA", (frameW, frameH), (0, 0, 0, 0))
        full_frame.paste(cropped, (-frameX, -frameY), cropped)

        animations.setdefault(anim_name, []).append((frame_idx, full_frame))

    for k, frames in animations.items():
        frames.sort(key=lambda x: x[0])
        animations[k] = [img for _, img in frames]

    return animations


def xy_flip(frame, flip_x=False, flip_y=False):
    # Return a possibly flipped copy of frame.
    if flip_x:
        frame = frame.transpose(Image.FLIP_LEFT_RIGHT)
    if flip_y:
        frame = frame.transpose(Image.FLIP_TOP_BOTTOM)
    return frame


def apply_background(img, transparent_bg=True, hex_color="#ffffff"):
    # Apply a solid background if transparent_bg is False. Returns RGBA image.
    if transparent_bg:
        return img
    hex_color = hex_color or "#ffffff"
    bg = Image.new("RGBA", img.size, hex_color)
    bg.paste(img, (0, 0), img)
    return bg


def trim_fully_transparent(img: Image.Image) -> Image.Image:
    """Trim only fully transparent pixels (alpha = 0) from a single image."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    alpha = img.split()[-1]  # get alpha channel
    mask = alpha.point(lambda p: 255 if p > 0 else 0)
    bbox = mask.getbbox()
    if bbox:
        return img.crop(bbox)
    return img


def get_union_bbox(frames, transparent_bg=True):
    if not frames:
        return (0, 0, 0, 0)
    if not transparent_bg:
        w, h = frames[0].size
        return (0, 0, w, h)

    bboxes = []
    for f in frames:
        alpha = f.split()[-1]
        mask = alpha.point(lambda p: 255 if p > 0 else 0)
        bbox = mask.getbbox()
        if bbox:
            bboxes.append(bbox)

    if not bboxes:
        w, h = frames[0].size
        return (0, 0, w, h)

    bbox = functools.reduce(
        lambda a, b: (
            min(a[0], b[0]),
            min(a[1], b[1]),
            max(a[2], b[2]),
            max(a[3], b[3]),
        ),
        bboxes,
    )
    return bbox


def scale_to_preview(img, preview_size):
    # Scale image down to fit in preview_size square while keeping aspect.
    w, h = img.size
    scale = min(preview_size / w, preview_size / h, 1.0)
    new_w, new_h = int(w * scale), int(h * scale)

    try:
        resample = Image.Resampling.LANCZOS
    except AttributeError:
        resample = Image.LANCZOS
    return img.resize((new_w, new_h), resample)


def invert_color(hex_color="#ffffff"):
    # Return black or white text color based on background luminance.
    hex_color = hex_color.strip().lstrip("#")
    if len(hex_color) != 6:
        return "#ffffff"
    try:
        r, g, b = [int(hex_color[i : i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return "#ffffff"

    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#000000" if luminance > 186 else "#ffffff"
