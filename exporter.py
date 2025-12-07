import os
from PIL import Image
import animations as anim_utils


def export_animations(
    output_dir,
    animations,
    listbox_order,
    fps=24,
    include_static=False,
    transparent_bg=True,
    color_hex="#ffffff",
    flip_x=False,
    flip_y=False,
    spritesheet_name="Spritesheet",
    auto_trim=True,
    progress_callback=None,
):

    os.makedirs(output_dir, exist_ok=True)
    delay = int(1000 / max(fps, 1))

    # Build ordered list of animation names for All_Poses
    keywords = ["left", "down", "up", "right"]
    all_anims_names = []
    for key in keywords:
        for name in listbox_order:
            lname = name.lower()
            if key in lname and "miss" not in lname and name not in all_anims_names:
                all_anims_names.append(name)

    processed_frames_dict = {}
    max_w, max_h = 0, 0

    # Helper function for trimming + processing
    def process_frames(frames):
        if auto_trim and transparent_bg:
            bbox = anim_utils.get_union_bbox(frames, transparent_bg=True)
            cropped_frames = [f.crop(bbox) for f in frames]
        else:
            cropped_frames = frames

        result = [
            anim_utils.apply_background(
                anim_utils.xy_flip(f, flip_x, flip_y),
                transparent_bg,
                color_hex,
            )
            for f in cropped_frames
        ]
        return result

    # Preprocess frames for unified "All_Poses"
    for name in all_anims_names:
        frames = animations.get(name, [])
        if not frames:
            continue

        processed = process_frames(frames)
        processed_frames_dict[name] = processed

        # Track max size
        for img in processed:
            max_w = max(max_w, img.width)
            max_h = max(max_h, img.height)

    exported_count = 0

    # Export individual animations
    for index, name in enumerate(listbox_order, start=1):
        frames = animations.get(name, [])
        if not frames:
            continue

        processed = process_frames(frames)
        processed_frames_dict[name] = processed

        # Track max size for All_Poses
        if name in all_anims_names:
            for img in processed:
                max_w = max(max_w, img.width)
                max_h = max(max_h, img.height)

        if not processed:
            continue

        # Export files
        if include_static:
            anim_folder = os.path.join(output_dir, name)
            os.makedirs(anim_folder, exist_ok=True)

            # Animated GIF
            gif_path = os.path.join(anim_folder, f"{name}.gif")
            processed[0].save(
                gif_path,
                save_all=True,
                append_images=processed[1:],
                duration=delay,
                loop=0,
                disposal=2,
                optimize=False,
            )

            # Static PNG
            static_png_path = os.path.join(anim_folder, f"{name}-static.png")
            processed[-1].save(static_png_path)

        else:
            # Only GIF
            gif_path = os.path.join(output_dir, f"{name}.gif")
            processed[0].save(
                gif_path,
                save_all=True,
                append_images=processed[1:],
                duration=delay,
                loop=0,
                disposal=2,
                optimize=False,
            )

        exported_count += 1

        # Call progress callback if provided
        if progress_callback:
            progress_callback(index, name)  # Pass index + animation name

    # Export All_Poses.gif (unified)
    unified_frames = []
    for key in keywords:
        for name in all_anims_names:
            if key in name.lower():
                for img in processed_frames_dict.get(name, []):
                    canvas = Image.new("RGBA", (max_w, max_h), (0, 0, 0, 0))
                    x = (max_w - img.width) // 2
                    y = max_h - img.height
                    canvas.paste(img, (x, y), img)
                    unified_frames.append(canvas)

    all_gif_path = None
    if unified_frames:
        all_gif_path = os.path.join(output_dir, "All_Poses.gif")
        unified_frames[0].save(
            all_gif_path,
            save_all=True,
            append_images=unified_frames[1:],
            duration=delay,
            loop=0,
            disposal=2,
            optimize=False,
        )

    return {
        "exported_count": exported_count,
        "output_dir": output_dir,
        "all_gif": all_gif_path,
    }
