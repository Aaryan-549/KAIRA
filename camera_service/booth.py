"""
Refactored Photo-Booth Application
Author:  You
Date:    2025-11-07

Core features added:
 – Automatic detection of the red banner inside the frame image.
 – Transparent compositing of a hand-drawn signature onto that banner.
 – Optional typed banner caption rendered in a casual font.
 – Zero white-rectangle artefacts thanks to dynamic alpha extraction.
 – Backwards-compatible workflow; the external interface of main()
   remains unchanged so you can swap this file into your existing
   project without editing the shell-script or service unit that starts
   the booth on the event machine.
"""

import os
import cv2
import numpy as np
import pygame
from PIL import Image, ImageOps, ImageDraw, ImageFont
import pandas as pd
import qrcode
import threading
import time

# === Display and Operating-Mode Constants ===
DISPLAY_WIDTH: int = 1920
DISPLAY_HEIGHT: int = 1080
FULLSCREEN_MODE: bool = True

# === Signature Pad Constants ===
SIGNATURE_RECT_WIDTH: int = 900
SIGNATURE_RECT_HEIGHT: int = 250
BRUSH_SIZE: int = 8
DRAW_COLOUR: tuple[int, int, int] = (0, 0, 0)          # black ink

# === Font and Aesthetic Settings ===
# Try Comic Sans first; fall back to default system font if unavailable
CASUAL_FONT_CANDIDATES: tuple[str, ...] = (
    "Comic Sans MS",
    "ComicSansMS",
    "Comic Sans",
    "ComicSans",
)

TYPED_SIGNATURE_TEXT: str = ""  # customise at will
TYPED_SIGNATURE_RELATIVE_HEIGHT: float = 0.55  # portion of banner height filled by caption
TYPED_SIGNATURE_COLOUR: tuple[int, int, int] = (255, 255, 255)  # white text with subtle shadow

# === Paths to Static Assets ===
FRAME_IMAGE_PATH: str = "sat_robo.png"             # your supplied overlay
BACKGROUND_IMAGE_PATH: str = "back.jpg"        # optional home-screen backdrop
COUNTDOWN_FOLDER: str = "countdown_images"         # three PNGs named 3.png 2.png 1.png
EXCEL_URL_SHEET: str = "Satpic.xlsx"               # spreadsheet that maps photo → URL

# === Camera Globals ===
GLOBAL_CAMERA = None
CAMERA_READY = False

# -----------------------------------------------------------------------------------
#  Camera Initialisation
# -----------------------------------------------------------------------------------
def initialise_camera_background() -> None:
    """
    Launches in a daemon thread; primes the camera buffer so that the live
    preview is available the moment the user reaches the capture screen.
    """
    global GLOBAL_CAMERA, CAMERA_READY
    try:
        cam = cv2.VideoCapture(1)
        cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cam.set(cv2.CAP_PROP_FPS, 30)
        # discard several frames so that the sensor adapts exposure
        for _ in range(10):
            ret, _ = cam.read()
            if not ret:
                break
            time.sleep(0.05)
        GLOBAL_CAMERA = cam
        CAMERA_READY = True
        print("✓ Camera initialised and ready")
    except Exception as exc:
        print(f"Error initialising camera: {exc}")
        CAMERA_READY = False

# -----------------------------------------------------------------------------------
#  Utility: Letterbox or Non-Stretch Resize
# -----------------------------------------------------------------------------------
def resize_frame_without_stretch(frame: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    """Crops horizontally or vertically to preserve aspect ratio, then resizes."""
    h, w = frame.shape[:2]
    target_aspect = target_w / target_h
    aspect = w / h
    if aspect > target_aspect:
        # trim left–right
        new_w = int(h * target_aspect)
        x0 = (w - new_w) // 2
        frame = frame[:, x0:x0 + new_w]
    else:
        # trim top–bottom
        new_h = int(w / target_aspect)
        y0 = (h - new_h) // 2
        frame = frame[y0:y0 + new_h, :]
    return cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

# -----------------------------------------------------------------------------------
#  Banner Detection: locate the red strip once, cache coordinates for reuse
# -----------------------------------------------------------------------------------
def detect_red_banner(frame_img: Image.Image) -> tuple[int, int, int, int]:
    rgba = frame_img.convert("RGBA")
    rgb = np.array(rgba)[..., :3]
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    mask1 = cv2.inRange(hsv, (0, 150, 100), (10, 255, 255))
    mask2 = cv2.inRange(hsv, (170, 150, 100), (180, 255, 255))
    mask = cv2.bitwise_or(mask1, mask2)
    h, w = mask.shape
    mask[: int(h * 0.4), :] = 0
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    best_area = 0
    best_bbox = (0, h - 200, w, h)
    for i in range(1, num_labels):
        x, y, bw, bh, area = stats[i]
        if y + bh >= h - 5 and area > best_area:
            best_area = area
            best_bbox = (x, y, x + bw, y + bh)
    return best_bbox

# -----------------------------------------------------------------------------------
#  Compose Photo with Frame and Optional Typed Banner Text
# -----------------------------------------------------------------------------------
def compose_photo_with_frame(
    counter: int,
    photo_path: str,
    frame_path: str = FRAME_IMAGE_PATH,
    output_folder: str = "framed_photos",
    typed_signature: str | None = TYPED_SIGNATURE_TEXT,
) -> str:
    os.makedirs(output_folder, exist_ok=True)
    out_path = os.path.join(output_folder, f"{counter}_framed.png")

    frame_img = Image.open(frame_path).convert("RGBA")
    photo_img = Image.open(photo_path).convert("RGBA")

    alpha = np.array(frame_img)[..., 3]
    y_idx, x_idx = np.where(alpha == 0)
    x1, y1, x2, y2 = np.min(x_idx), np.min(y_idx), np.max(x_idx), np.max(y_idx)
    aperture_w, aperture_h = x2 - x1, y2 - y1

    photo_resized = ImageOps.fit(photo_img, (aperture_w, aperture_h), method=Image.LANCZOS, centering=(0.5, 0.5))

    canvas = Image.new("RGBA", frame_img.size, (0, 0, 0, 0))
    canvas.paste(photo_resized, (x1, y1))
    canvas = Image.alpha_composite(canvas, frame_img)

    if typed_signature:
        banner_bbox = detect_red_banner(frame_img)
        bx1, by1, bx2, by2 = banner_bbox
        banner_h = by2 - by1

        font_point_size = int(banner_h * TYPED_SIGNATURE_RELATIVE_HEIGHT)
        font_obj = None
        for candidate in CASUAL_FONT_CANDIDATES:
            try:
                font_obj = ImageFont.truetype(candidate, font_point_size)
                break
            except (OSError, IOError):
                continue
        if font_obj is None:
            font_obj = ImageFont.load_default()
        draw = ImageDraw.Draw(canvas)
        if hasattr(draw, "textbbox"):
            bbox = draw.textbbox((0, 0), typed_signature, font=font_obj)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]
        else:
            text_w, text_h = font_obj.getsize(typed_signature)

        text_x = bx1 + (bx2 - bx1 - text_w) // 2
        text_y = by1 + (banner_h - text_h) // 2
        shadow_offset = int(font_point_size * 0.05)
        draw.text((text_x + shadow_offset, text_y + shadow_offset), typed_signature, fill=(0, 0, 0), font=font_obj)
        draw.text((text_x, text_y), typed_signature, fill=TYPED_SIGNATURE_COLOUR, font=font_obj)

    canvas.save(out_path)
    print(f"Framed photo saved as {out_path}")
    return out_path

# -----------------------------------------------------------------------------------
#  Remove White Background from Signature Image
# -----------------------------------------------------------------------------------
def strip_white_pixels(pil_sig: Image.Image) -> Image.Image:
    rgba = pil_sig.convert("RGBA")
    data = np.array(rgba)
    r, g, b, a = cv2.split(data)
    mask = (r > 200) & (g > 200) & (b > 200)
    a[mask] = 0
    cleaned = cv2.merge([r, g, b, a])
    return Image.fromarray(cleaned, mode="RGBA")

# -----------------------------------------------------------------------------------
#  Paste Hand-Drawn Signature onto Banner
# -----------------------------------------------------------------------------------
def paste_signature_on_frame(
    counter: int,
    framed_photo_path: str,
    signature_img: Image.Image,
    output_folder: str = "signed_photos",
) -> str:
    os.makedirs(output_folder, exist_ok=True)
    frame = Image.open(framed_photo_path).convert("RGBA")
    sig_clean = strip_white_pixels(signature_img)

    banner_x1, banner_y1, banner_x2, banner_y2 = detect_red_banner(frame)
    banner_w = banner_x2 - banner_x1
    banner_h = banner_y2 - banner_y1

    target_h = int(banner_h * 0.6)
    aspect = sig_clean.width / sig_clean.height
    target_w = int(target_h * aspect)
    sig_resized = sig_clean.resize((target_w, target_h), Image.LANCZOS)

    pos_x = banner_x1 + (banner_w - target_w) // 2
    pos_y = banner_y1 + (banner_h - target_h) // 2
    frame.paste(sig_resized, (pos_x, pos_y), sig_resized)

    out_path = os.path.join(output_folder, f"{counter}_signed.png")
    frame.save(out_path)
    print(f"Signed photo saved as {out_path}")
    return out_path

# -----------------------------------------------------------------------------------
#  Pygame: Modern Button Drawing Helper
# -----------------------------------------------------------------------------------
def draw_button(screen, rect, text, font, is_hover, is_disabled=False):
    bg_colour = (66, 135, 245)
    hover_colour = (100, 160, 255)
    disabled_colour = (100, 100, 100)
    text_colour = (255, 255, 255)
    text_disabled = (150, 150, 150)
    border_colour = (0, 200, 136)

    colour = disabled_colour if is_disabled else hover_colour if is_hover else bg_colour
    label_colour = text_disabled if is_disabled else text_colour

    shadow = rect.copy()
    shadow.y += 4
    pygame.draw.rect(screen, (0, 0, 0, 50), shadow, border_radius=15)
    pygame.draw.rect(screen, colour, rect, border_radius=15)
    pygame.draw.rect(screen, border_colour, rect, 3, border_radius=15)
    text_surf = font.render(text, True, label_colour)
    text_rect = text_surf.get_rect(center=rect.center)
    screen.blit(text_surf, text_rect)

# -----------------------------------------------------------------------------------
#  Pygame Signature Pad
# -----------------------------------------------------------------------------------
def pygame_signature_rect() -> Image.Image | None:
    pygame.init()
    flags = pygame.FULLSCREEN if FULLSCREEN_MODE else 0
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), flags)
    pygame.display.set_caption("Sign your signature")
    clock = pygame.time.Clock()

    overlay = pygame.Surface((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))

    pad_x = (DISPLAY_WIDTH - SIGNATURE_RECT_WIDTH) // 2
    pad_y = (DISPLAY_HEIGHT - SIGNATURE_RECT_HEIGHT) // 2 - 80
    pad_rect = pygame.Rect(pad_x, pad_y, SIGNATURE_RECT_WIDTH, SIGNATURE_RECT_HEIGHT)
    drawing_surface = pygame.Surface((SIGNATURE_RECT_WIDTH, SIGNATURE_RECT_HEIGHT), pygame.SRCALPHA)
    drawing_surface.fill((255, 255, 255))

    btn_w, btn_h = 200, 60
    btn_y = pad_rect.bottom + 40
    save_btn = pygame.Rect(DISPLAY_WIDTH // 2 - btn_w - 20, btn_y, btn_w, btn_h)
    cancel_btn = pygame.Rect(DISPLAY_WIDTH // 2 + 20, btn_y, btn_w, btn_h)
    clear_btn = pygame.Rect(DISPLAY_WIDTH // 2 - btn_w // 2, btn_y + 80, btn_w, btn_h)

    font_btn = pygame.font.Font(None, 44)
    font_title = pygame.font.Font(None, 48)

    drawing = False
    last_pos = None

    while True:
        mouse_pos = pygame.mouse.get_pos()
        save_hover = save_btn.collidepoint(mouse_pos)
        cancel_hover = cancel_btn.collidepoint(mouse_pos)
        clear_hover = clear_btn.collidepoint(mouse_pos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if save_btn.collidepoint(mouse_pos):
                    out_path = "signature_temp.png"
                    pygame.image.save(drawing_surface, out_path)
                    return Image.open(out_path)
                if cancel_btn.collidepoint(mouse_pos):
                    return None
                if clear_btn.collidepoint(mouse_pos):
                    drawing_surface.fill((255, 255, 255))
                    continue
                if pad_rect.collidepoint(mouse_pos):
                    drawing = True
            if event.type == pygame.MOUSEBUTTONUP:
                drawing = False

        if drawing and pygame.mouse.get_pressed()[0]:
            rel_x = mouse_pos[0] - pad_x
            rel_y = mouse_pos[1] - pad_y
            if 0 <= rel_x < SIGNATURE_RECT_WIDTH and 0 <= rel_y < SIGNATURE_RECT_HEIGHT:
                if last_pos is not None:
                    pygame.draw.line(drawing_surface, DRAW_COLOUR,
                                     (last_pos[0] - pad_x, last_pos[1] - pad_y),
                                     (rel_x, rel_y), BRUSH_SIZE)
                else:
                    pygame.draw.circle(drawing_surface, DRAW_COLOUR, (rel_x, rel_y), BRUSH_SIZE // 2)
                last_pos = mouse_pos
        else:
            last_pos = None

        screen.fill((30, 30, 30))
        screen.blit(overlay, (0, 0))
        title = font_title.render("Please sign below", True, (255, 255, 255))
        title_rect = title.get_rect(center=(DISPLAY_WIDTH // 2, pad_y - 60))
        screen.blit(title, title_rect)
        pygame.draw.rect(screen, (255, 255, 255), pad_rect, border_radius=10)
        pygame.draw.rect(screen, (200, 200, 200), pad_rect, 3, border_radius=10)
        screen.blit(drawing_surface, (pad_x, pad_y))
        draw_button(screen, save_btn, "SAVE", font_btn, save_hover)
        draw_button(screen, cancel_btn, "CANCEL", font_btn, cancel_hover)
        draw_button(screen, clear_btn, "CLEAR", font_btn, clear_hover)
        pygame.display.flip()
        clock.tick(60)

# -----------------------------------------------------------------------------------
#  URL Fetching and QR-Code Generation
# -----------------------------------------------------------------------------------
def get_url_from_excel(counter: int, excel_path: str = EXCEL_URL_SHEET, sheet_name: str = "Sheet1") -> str | None:
    try:
        df = pd.read_excel(excel_path, sheet_name=sheet_name)
    except FileNotFoundError:
        print(f"Excel file not found: {excel_path}")
        return None
    if counter <= len(df):
        url = df.iloc[counter - 2, 1]
        if isinstance(url, str) and url.startswith("http"):
            print(f"Fetched URL for photo {counter}: {url}")
            return url
    print(f"No valid URL found for photo {counter}.")
    return None

def generate_qr_code(url: str, counter: int, output_folder: str = "qr_codes") -> str:
    os.makedirs(output_folder, exist_ok=True)
    qr_img = qrcode.make(url)
    out_path = os.path.join(output_folder, f"qr_code_{counter}.png")
    qr_img.save(out_path)
    print(f"QR code saved as {out_path}")
    return out_path

# -----------------------------------------------------------------------------------
#  Miscellaneous Helpers: Gradient Background, Countdown Overlay, Letterbox Resize
# -----------------------------------------------------------------------------------
def create_gradient_surface(w: int, h: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> pygame.Surface:
    surf = pygame.Surface((w, h))
    for y in range(h):
        r = int(top[0] * (1 - y / h) + bottom[0] * (y / h))
        g = int(top[1] * (1 - y / h) + bottom[1] * (y / h))
        b = int(top[2] * (1 - y / h) + bottom[2] * (y / h))
        pygame.draw.line(surf, (r, g, b), (0, y), (w, y))
    return surf

def preload_countdown_images(folder: str = COUNTDOWN_FOLDER, scale: float = 0.4) -> dict[str, np.ndarray]:
    images = {}
    for fname in ("3.png", "2.png", "1.png"):
        path = os.path.join(folder, fname)
        if os.path.exists(path):
            img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if img is not None:
                img = cv2.resize(img, (int(img.shape[1] * scale), int(img.shape[0] * scale)), cv2.INTER_AREA)
                images[fname] = img
    return images

def blend_countdown_overlay(frame: np.ndarray, overlay: np.ndarray, x1: int, x2: int, y1: int, y2: int) -> np.ndarray:
    if y1 < 0 or x1 < 0 or y2 > frame.shape[0] or x2 > frame.shape[1]:
        return frame
    region = frame[y1:y2, x1:x2].astype(float)
    if overlay.shape[2] == 4:
        ov = overlay[..., :3].astype(float)
        mask = overlay[..., 3:] / 255.0
    else:
        ov = overlay.astype(float)
        mask = np.ones((*overlay.shape[:2], 1))
    if region.shape != ov.shape:
        return frame
    blended = (1.0 - mask) * region + mask * ov
    frame[y1:y2, x1:x2] = blended.astype(np.uint8)
    return frame

def resize_frame_letterbox(frame: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    h, w = frame.shape[:2]
    aspect = w / h
    target_aspect = target_w / target_h
    if aspect > target_aspect:
        new_w = target_w
        new_h = int(target_w / aspect)
    else:
        new_h = target_h
        new_w = int(target_h * aspect)
    resized = cv2.resize(frame, (new_w, new_h))
    canvas = np.zeros((target_h, target_w, 3), dtype=np.uint8)
    y_off = (target_h - new_h) // 2
    x_off = (target_w - new_w) // 2
    canvas[y_off:y_off + new_h, x_off:x_off + new_w] = resized
    return canvas

# -----------------------------------------------------------------------------------
#  Home Screen
# -----------------------------------------------------------------------------------
def show_home_screen() -> bool:
    pygame.init()
    flags = pygame.FULLSCREEN if FULLSCREEN_MODE else 0
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), flags)
    pygame.display.set_caption("Photo Booth")
    clock = pygame.time.Clock()

    if os.path.exists(BACKGROUND_IMAGE_PATH):
        bg_img = pygame.image.load(BACKGROUND_IMAGE_PATH)
        bg_img = pygame.transform.scale(bg_img, (DISPLAY_WIDTH, DISPLAY_HEIGHT))
        use_img = True
    else:
        bg_grad = create_gradient_surface(DISPLAY_WIDTH, DISPLAY_HEIGHT, (15, 23, 42), (25, 40, 70))
        use_img = False

    font_title = pygame.font.Font(None, 120)
    font_sub = pygame.font.Font(None, 48)
    font_btn = pygame.font.Font(None, 56)
    font_status = pygame.font.Font(None, 32)

    btn_w, btn_h = 350, 130
    btn_rect = pygame.Rect((DISPLAY_WIDTH - btn_w) // 2, DISPLAY_HEIGHT - 280, btn_w, btn_h)

    while True:
        clock.tick(60)
        hover = btn_rect.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if btn_rect.collidepoint(pygame.mouse.get_pos()) and CAMERA_READY:
                    return True
        if use_img:
            screen.blit(bg_img, (0, 0))
        else:
            screen.blit(bg_grad, (0, 0))
        title = font_title.render("Photo Booth", True, (0, 0, 0))
        screen.blit(title, title.get_rect(center=(DISPLAY_WIDTH // 2, 140)))
        sub = font_sub.render("Capture your perfect moment", True, (200, 200, 220))
        screen.blit(sub, sub.get_rect(center=(DISPLAY_WIDTH // 2, 240)))
        status_colour = (100, 255, 100) if CAMERA_READY else (255, 150, 100)
        status = font_status.render(f"Camera: {'Ready' if CAMERA_READY else 'Initialising…'}", True, status_colour)
        screen.blit(status, status.get_rect(center=(DISPLAY_WIDTH // 2, 340)))
        draw_button(screen, btn_rect, "START", font_btn, hover, not CAMERA_READY)
        pygame.display.flip()

# -----------------------------------------------------------------------------------
#  Framed Photo Preview with CONTINUE Button
# -----------------------------------------------------------------------------------
def display_framed_photo_with_button(framed_photo_path: str, duration: int = 5):
    img = cv2.imread(framed_photo_path)
    if img is None:
        print("Error: Could not load framed photo")
        return
    img = resize_frame_letterbox(img, DISPLAY_WIDTH, DISPLAY_HEIGHT)
    pygame.init()
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
    pygame.display.set_caption("Your Photo")
    img_surf = pygame.surfarray.make_surface(np.rot90(img))
    btn_w, btn_h = 250, 70
    btn_rect = pygame.Rect((DISPLAY_WIDTH - btn_w) // 2, DISPLAY_HEIGHT - 120, btn_w, btn_h)
    font = pygame.font.Font(None, 48)
    start_t = time.time()
    while True:
        hover = btn_rect.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if btn_rect.collidepoint(pygame.mouse.get_pos()):
                    return
        if time.time() - start_t > duration:
            return
        screen.blit(img_surf, (0, 0))
        draw_button(screen, btn_rect, "CONTINUE", font, hover)
        pygame.display.flip()

# -----------------------------------------------------------------------------------
#  QR-Code Display with DONE Button
# -----------------------------------------------------------------------------------
def display_qr_code_with_button(qr_path: str):
    pygame.init()
    qr_img = pygame.image.load(qr_path)
    qr_w, qr_h = qr_img.get_size()
    win_w = max(qr_w, 500)
    win_h = qr_h + 150
    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption("QR Code")
    btn_w, btn_h = 200, 60
    btn_rect = pygame.Rect((win_w - btn_w) // 2, qr_h + 40, btn_w, btn_h)
    font = pygame.font.Font(None, 44)
    while True:
        hover = btn_rect.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if btn_rect.collidepoint(pygame.mouse.get_pos()):
                    return
        screen.fill((255, 255, 255))
        screen.blit(qr_img, ((win_w - qr_w) // 2, 20))
        draw_button(screen, btn_rect, "DONE", font, hover)
        pygame.display.flip()

# -----------------------------------------------------------------------------------
#  Main Live-Capture Workflow
# -----------------------------------------------------------------------------------
def live_video_capture_and_workflow(frame_path: str = FRAME_IMAGE_PATH):
    global GLOBAL_CAMERA
    photos_dir = "photos"
    os.makedirs(photos_dir, exist_ok=True)
    counter = max((int(f.split(".")[0]) for f in os.listdir(photos_dir) if f.split(".")[0].isdigit()), default=0)
    cap = GLOBAL_CAMERA
    if not cap or not cap.isOpened():
        print("Error: Camera not available.")
        return
    countdown_imgs = preload_countdown_images()
    pygame.init()
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
    pygame.display.set_caption("Live Camera Feed")
    btn_w, btn_h = 300, 80
    cap_btn = pygame.Rect((DISPLAY_WIDTH - btn_w) // 2, DISPLAY_HEIGHT - 120, btn_w, btn_h)
    exit_btn = pygame.Rect(DISPLAY_WIDTH - 180, 30, 150, 60)
    font_cap = pygame.font.Font(None, 52)
    font_exit = pygame.font.Font(None, 40)
    clock = pygame.time.Clock()

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to grab frame.")
            break
        frame = resize_frame_without_stretch(frame, DISPLAY_WIDTH, DISPLAY_HEIGHT)
        frame_surf = pygame.surfarray.make_surface(np.rot90(frame))
        hover_cap = cap_btn.collidepoint(pygame.mouse.get_pos())
        hover_exit = exit_btn.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if exit_btn.collidepoint(pygame.mouse.get_pos()):
                    return
                if cap_btn.collidepoint(pygame.mouse.get_pos()):
                    # three-two-one countdown
                    for fname in ("3.png", "2.png", "1.png"):
                        start = time.time()
                        while time.time() - start < 0.8:
                            ret2, fr2 = cap.read()
                            if not ret2:
                                continue
                            fr2 = resize_frame_without_stretch(fr2, DISPLAY_WIDTH, DISPLAY_HEIGHT)
                            if fname in countdown_imgs:
                                h, w = fr2.shape[:2]
                                ci = countdown_imgs[fname]
                                ch, cw = ci.shape[:2]
                                x1 = (w - cw) // 2
                                y1 = (h - ch) // 2
                                fr2 = blend_countdown_overlay(fr2, ci, x1, x1 + cw, y1, y1 + ch)
                            surf2 = pygame.surfarray.make_surface(np.rot90(fr2))
                            screen.blit(surf2, (0, 0))
                            pygame.display.flip()
                    ret3, photo = cap.read()
                    if not ret3:
                        print("Capture failed.")
                        continue
                    counter += 1
                    photo_path = os.path.join(photos_dir, f"{counter}.jpg")
                    cv2.imwrite(photo_path, photo)
                    framed = compose_photo_with_frame(counter, photo_path, frame_path)
                    display_framed_photo_with_button(framed)
                    sig_img = pygame_signature_rect()
                    if sig_img is None:
                        screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT),
                                                        pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
                        continue
                    signed = paste_signature_on_frame(counter, framed, sig_img)
                    url = get_url_from_excel(counter)
                    if url:
                        qr_path = generate_qr_code(url, counter)
                        display_qr_code_with_button(qr_path)
                    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT),
                                                    pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
                    print(f"✓ Complete workflow finished for photo {counter}")
                    continue
        screen.blit(frame_surf, (0, 0))
        draw_button(screen, cap_btn, "CAPTURE", font_cap, hover_cap)
        draw_button(screen, exit_btn, "EXIT", font_exit, hover_exit)
        pygame.display.flip()
        clock.tick(60)

# -----------------------------------------------------------------------------------
#  Entry Point
# -----------------------------------------------------------------------------------
def main():
    print("Starting Photo Booth…")
    print(f"Display resolution: {DISPLAY_WIDTH}×{DISPLAY_HEIGHT} (fullscreen = {FULLSCREEN_MODE})")
    pygame.init()
    threading.Thread(target=initialise_camera_background, daemon=True).start()
    while True:
        if show_home_screen():
            live_video_capture_and_workflow()
            print("Returning to home screen…")
        else:
            break
    if GLOBAL_CAMERA is not None:
        GLOBAL_CAMERA.release()
        print("Camera released")
    pygame.quit()

if __name__ == "__main__":
    main()
