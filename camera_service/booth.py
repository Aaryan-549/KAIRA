# Refactored Photo-Booth Application
# Author:  You
# Date:    2025-11-07
# Features:
#  – Automatic red banner detection for signatures
#  – Signature background removal and overlaying
#  – Optional typed banner caption with casual fonts
#  – Correct image orientation without forced flipping
#  – Pygame quit calls only at app exit
#  – Modern enhanced buttons with gradient, shadow, and press effects
#  – Restored older homescreen with gradient and camera icon


import os
import cv2
import numpy as np
import pygame
from pygame import gfxdraw
from PIL import Image, ImageOps, ImageDraw, ImageFont
import pandas as pd
import qrcode
import threading
import time


# === Constants ===
DISPLAY_WIDTH = 1920
DISPLAY_HEIGHT = 1080
FULLSCREEN_MODE = True


SIGNATURE_RECT_WIDTH = 900
SIGNATURE_RECT_HEIGHT = 250
BRUSH_SIZE = 8
DRAW_COLOUR = (0, 0, 0)


CASUAL_FONT_CANDIDATES = (
    "Comic Sans MS",
    "ComicSansMS",
    "Comic Sans",
    "ComicSans",
)


TYPED_SIGNATURE_TEXT = ""
TYPED_SIGNATURE_RELATIVE_HEIGHT = 0.55
TYPED_SIGNATURE_COLOUR = (255, 255, 255)


FRAME_IMAGE_PATH = "sat_robo.png"
BACKGROUND_IMAGE_PATH = "back.jpg"
COUNTDOWN_FOLDER = "countdown_images"
EXCEL_URL_SHEET = "Satpic.xlsx"


GLOBAL_CAMERA = None
CAMERA_READY = False


# ---------- Pygame Enhanced Button ----------
def draw_button(screen, rect, text, font, is_hover, is_disabled=False, is_pressed=False):
    start_color = (43, 90, 230) if not is_disabled else (100, 100, 100)
    end_color = (66, 135, 245) if not is_disabled else (140, 140, 140)


    shadow_rect = rect.copy()
    shadow_rect.y += 4
    shadow_surf = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(shadow_surf, (0, 0, 0, 80), shadow_surf.get_rect(), border_radius=15)
    screen.blit(shadow_surf, shadow_rect)


    button_rect = rect.copy()
    if is_pressed and not is_disabled:
        button_rect.move_ip(0, 2)


    # Gradient fill
    gradient_surf = pygame.Surface(rect.size, pygame.SRCALPHA)
    for y in range(rect.height):
        ratio = y / rect.height
        r = int(end_color[0] * (1 - ratio) + start_color[0] * ratio)
        g = int(end_color[1] * (1 - ratio) + start_color[1] * ratio)
        b = int(end_color[2] * (1 - ratio) + start_color[2] * ratio)
        pygame.draw.line(gradient_surf, (r, g, b), (0, y), (rect.width, y))
    screen.blit(gradient_surf, button_rect)


    outline_color = (0, 180, 120) if not is_disabled else (50, 50, 50)
    pygame.draw.rect(screen, outline_color, button_rect, 3, border_radius=15)


    text_color = (230, 230, 230) if not is_disabled else (130, 130, 130)
    text_surf = font.render(text, True, text_color)
    text_rect = text_surf.get_rect(center=button_rect.center)
    screen.blit(text_surf, text_rect)


# ---------- Camera Initialization ----------
def initialise_camera_background():
    global GLOBAL_CAMERA, CAMERA_READY
    try:
        cam = cv2.VideoCapture(1)
        cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cam.set(cv2.CAP_PROP_FPS, 30)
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


# ---------- Utilities ----------
def resize_frame_without_stretch(frame, target_w, target_h):
    h, w = frame.shape[:2]
    aspect = w / h
    target_aspect = target_w / target_h
    if aspect > target_aspect:
        new_w = int(h * target_aspect)
        x0 = (w - new_w) // 2
        frame = frame[:, x0:x0 + new_w]
    else:
        new_h = int(w / target_aspect)
        y0 = (h - new_h) // 2
        frame = frame[y0:y0 + new_h, :]
    return cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)


def detect_red_banner(frame_img: Image.Image):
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


# ---------- Compose photo ----------
def compose_photo_with_frame(counter, photo_path, frame_path=FRAME_IMAGE_PATH, output_folder="framed_photos", typed_signature=TYPED_SIGNATURE_TEXT):
    os.makedirs(output_folder, exist_ok=True)
    out_path = os.path.join(output_folder, f"{counter}_framed.png")
    frame_img = Image.open(frame_path).convert("RGBA")
    photo_img = Image.open(photo_path).convert("RGBA")
    alpha = np.array(frame_img)[...,3]
    y_idx, x_idx = np.where(alpha == 0)
    x1, y1, x2, y2 = np.min(x_idx), np.min(y_idx), np.max(x_idx), np.max(y_idx)
    aperture_w, aperture_h = x2 - x1, y2 - y1
    photo_resized = ImageOps.fit(photo_img, (aperture_w, aperture_h), method=Image.LANCZOS, centering = (0.5, 0.5))
    canvas = Image.new("RGBA", frame_img.size, (0,0,0,0))
    canvas.paste(photo_resized, (x1,y1))
    canvas = Image.alpha_composite(canvas, frame_img)
    if typed_signature:
        bx1, by1, bx2, by2 = detect_red_banner(frame_img)
        banner_h = by2 - by1
        font_size = int(banner_h * TYPED_SIGNATURE_RELATIVE_HEIGHT)
        font_obj = None
        for candidate in CASUAL_FONT_CANDIDATES:
            try:
                font_obj = ImageFont.truetype(candidate, font_size)
                break
            except:
                continue
        if font_obj is None:
            font_obj = ImageFont.load_default()
        draw = ImageDraw.Draw(canvas)
        if hasattr(draw, "textbbox"):
            bbox = draw.textbbox((0,0), typed_signature, font=font_obj)
            text_w = bbox[2]-bbox[0]
            text_h = bbox[3]-bbox[1]
        else:
            text_w, text_h = font_obj.getsize(typed_signature)
        text_x = bx1 + (bx2 - bx1 - text_w)//2
        text_y = by1 + (banner_h - text_h)//2
        shadow_offset = int(font_size*0.05)
        draw.text((text_x+shadow_offset,text_y+shadow_offset), typed_signature, fill=(0,0,0), font=font_obj)
        draw.text((text_x,text_y), typed_signature, fill=TYPED_SIGNATURE_COLOUR, font=font_obj)
    canvas.save(out_path)
    print(f"Framed photo saved as {out_path}")
    return out_path


# ---------- Strip white from signature ----------
def strip_white_pixels(pil_sig: Image.Image):
    rgba = pil_sig.convert("RGBA")
    data = np.array(rgba)
    r,g,b,a = cv2.split(data)
    mask = (r>200) & (g>200) & (b>200)
    a[mask] = 0
    cleaned = cv2.merge([r,g,b,a])
    return Image.fromarray(cleaned, mode="RGBA")


# ---------- Paste signature ----------
def paste_signature_on_frame(counter, framed_photo_path, signature_img, output_folder="signed_photos"):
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
    pos_x = banner_x1 + (banner_w - target_w)//2
    pos_y = banner_y1 + (banner_h - target_h)//2
    frame.paste(sig_resized, (pos_x, pos_y), sig_resized)
    out_path = os.path.join(output_folder, f"{counter}_signed.png")
    frame.save(out_path)
    print(f"Signed photo saved as {out_path}")
    return out_path


# ---------- Pygame Signature pad ----------
def pygame_signature_rect():
    pygame.init()
    flags = pygame.FULLSCREEN if FULLSCREEN_MODE else 0
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), flags)
    pygame.display.set_caption("Sign your signature")
    clock = pygame.time.Clock()


    overlay = pygame.Surface((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.SRCALPHA)
    overlay.fill((0,0,0,180))
    pad_x = (DISPLAY_WIDTH - SIGNATURE_RECT_WIDTH)//2
    pad_y = (DISPLAY_HEIGHT - SIGNATURE_RECT_HEIGHT)//2 - 80
    pad_rect = pygame.Rect(pad_x, pad_y, SIGNATURE_RECT_WIDTH, SIGNATURE_RECT_HEIGHT)
    drawing_surface = pygame.Surface((SIGNATURE_RECT_WIDTH, SIGNATURE_RECT_HEIGHT), pygame.SRCALPHA)
    drawing_surface.fill((255,255,255))


    btn_w, btn_h = 200, 60
    btn_y = pad_rect.bottom + 40
    save_btn = pygame.Rect(DISPLAY_WIDTH//2 - btn_w -20, btn_y, btn_w, btn_h)
    cancel_btn = pygame.Rect(DISPLAY_WIDTH//2 + 20, btn_y, btn_w, btn_h)
    clear_btn = pygame.Rect(DISPLAY_WIDTH//2 - btn_w//2, btn_y + 80, btn_w, btn_h)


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
                    drawing_surface.fill((255,255,255))
                    continue
                if pad_rect.collidepoint(mouse_pos):
                    drawing = True
            if event.type == pygame.MOUSEBUTTONUP:
                drawing = False
        if drawing and pygame.mouse.get_pressed()[0]:
            rel_x = mouse_pos[0]-pad_x
            rel_y = mouse_pos[1]-pad_y
            if 0 <= rel_x < SIGNATURE_RECT_WIDTH and 0 <= rel_y < SIGNATURE_RECT_HEIGHT:
                if last_pos is not None:
                    pygame.draw.line(drawing_surface, DRAW_COLOUR, (last_pos[0]-pad_x, last_pos[1]-pad_y), (rel_x, rel_y), BRUSH_SIZE)
                else:
                    pygame.draw.circle(drawing_surface, DRAW_COLOUR, (rel_x, rel_y), BRUSH_SIZE//2)
                last_pos = mouse_pos
        else:
            last_pos = None


        screen.fill((30,30,30))
        screen.blit(overlay, (0,0))
        title = font_title.render("Please sign below", True, (255,255,255))
        title_rect = title.get_rect(center=(DISPLAY_WIDTH//2, pad_y-60))
        screen.blit(title, title_rect)
        pygame.draw.rect(screen, (255,255,255), pad_rect, border_radius=10)
        pygame.draw.rect(screen, (200,200,200), pad_rect, 3, border_radius=10)
        screen.blit(drawing_surface, (pad_x, pad_y))
        draw_button(screen, save_btn, "SAVE", font_btn, save_hover)
        draw_button(screen, cancel_btn, "CANCEL", font_btn, cancel_hover)
        draw_button(screen, clear_btn, "CLEAR", font_btn, clear_hover)
        pygame.display.flip()
        clock.tick(60)


# ---------- URL Fetch and QR Code ----------
def get_url_from_excel(counter, excel_path=EXCEL_URL_SHEET, sheet_name="Sheet1"):
    try:
        df = pd.read_excel(excel_path, sheet_name=sheet_name)
    except FileNotFoundError:
        print(f"Excel file not found: {excel_path}")
        return None
    if counter <= len(df):
        url = df.iloc[counter-2,1]
        if isinstance(url,str) and url.startswith("http"):
            print(f"Fetched URL for photo {counter}: {url}")
            return url
    print(f"No valid URL found for photo {counter}.")
    return None


def generate_qr_code(url, counter, output_folder="qr_codes"):
    os.makedirs(output_folder, exist_ok=True)
    qr = qrcode.make(url)
    qr_path = os.path.join(output_folder, f"qr_code_{counter}.png")
    qr.save(qr_path)
    print(f"QR code saved as {qr_path}")
    return qr_path


# --------- Gradients, Countdown, Letterbox Helpers (no image flipping here) ---------
def create_gradient_surface(w, h, top, bottom):
    surf = pygame.Surface((w, h))
    for y in range(h):
        ratio = y / h
        r = int(top[0] * (1 - ratio) + bottom[0] * ratio)
        g = int(top[1] * (1 - ratio) + bottom[1] * ratio)
        b = int(top[2] * (1 - ratio) + bottom[2] * ratio)
        pygame.draw.line(surf, (r, g, b), (0, y), (w, y))
    return surf


def preload_countdown_images(folder=COUNTDOWN_FOLDER, scale=0.4):
    images = {}
    for fname in ("3.png", "2.png", "1.png"):
        path = os.path.join(folder, fname)
        if os.path.exists(path):
            img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
            if img is not None:
                img = cv2.resize(img, (int(img.shape[1]*scale), int(img.shape[0]*scale)), cv2.INTER_AREA)
                images[fname] = img
    return images


def blend_countdown_overlay(frame, overlay, x1,x2,y1,y2):
    if y1<0 or x1<0 or y2>frame.shape[0] or x2>frame.shape[1]:
        return frame
    region = frame[y1:y2, x1:x2].astype(float)
    if overlay.shape[2]==4:
        ov = overlay[..., :3].astype(float)
        mask = overlay[..., 3:] / 255.0
    else:
        ov = overlay.astype(float)
        mask = np.ones((*overlay.shape[:2],1))
    if region.shape != ov.shape:
        return frame
    blended = (1.0 - mask)*region + mask*ov
    frame[y1:y2, x1:x2] = blended.astype(np.uint8)
    return frame


def resize_frame_letterbox(frame, target_w, target_h):
    h, w = frame.shape[:2]
    aspect = w/h
    target_aspect = target_w/target_h
    if aspect > target_aspect:
        new_w = target_w
        new_h = int(target_w/aspect)
    else:
        new_h = target_h
        new_w = int(target_h*aspect)
    resized = cv2.resize(frame, (new_w,new_h))
    canvas = np.zeros((target_h,target_w,3), dtype=np.uint8)
    y_off = (target_h-new_h)//2
    x_off = (target_w-new_w)//2
    canvas[y_off:y_off+new_h, x_off:x_off+new_w] = resized
    return canvas


# ---------- Placeholder Icon Helpers ----------
def draw_placeholder_gear(surface, cx, cy, size, color):
    """Draw a simple gear icon."""
    pygame.draw.circle(surface, color, (cx, cy), size // 2, 2)
    pygame.draw.circle(surface, color, (cx, cy), size // 4, 2)
    for angle in range(0, 360, 45):
        rad = angle * 3.14159 / 180
        x = cx + int(size * 0.6 * pygame.math.Vector2(1, 0).rotate(angle).x)
        y = cy + int(size * 0.6 * pygame.math.Vector2(1, 0).rotate(angle).y)
        pygame.draw.circle(surface, color, (x, y), 5, 1)


def draw_placeholder_plus(surface, cx, cy, size, color):
    """Draw a simple plus icon."""
    pygame.draw.line(surface, color, (cx, cy - size // 2), (cx, cy + size // 2), 4)
    pygame.draw.line(surface, color, (cx - size // 2, cy), (cx + size // 2, cy), 4)

def draw_placeholder_star(surface, cx, cy, size, color):
    """Draw a simple 5-pointed star icon."""
    points = []
    for i in range(10):
        angle = i * 36 * 3.14159 / 180
        if i % 2 == 0:
            r = size // 2
        else:
            r = size // 3
        x = cx + int(r * pygame.math.Vector2(1, 0).rotate(i * 36).x)
        y = cy + int(r * pygame.math.Vector2(1, 0).rotate(i * 36).y)
        points.append((x, y))
    pygame.draw.polygon(surface, color, points, 2)


def draw_placeholder_sparkle(surface, cx, cy, size, color):
    """Draw a simple sparkle/star icon."""
    points = []
    for i in range(8):
        angle = i * 45 * 3.14159 / 180
        if i % 2 == 0:
            r = size // 2
        else:
            r = size // 3
        x = cx + int(r * pygame.math.Vector2(1, 0).rotate(i * 45).x)
        y = cy + int(r * pygame.math.Vector2(1, 0).rotate(i * 45).y)
        points.append((x, y))
    pygame.draw.polygon(surface, color, points, 2)

# ---------- Improved Home Screen with Circular Buttons ----------
# ---------- Improved Home Screen with Circular Buttons (Center + Rectangles) ----------
# ---------- Improved Home Screen with Camera Icon + 4 Corner Rectangles ----------
# ---------- Improved Home Screen with Circular Camera + 4 Corner Rectangles ----------
def show_intro_screen(camera_icon_path, flow_links=None):
    """
    Show photo booth home screen with centered circular camera button and 4 rectangular utility buttons at corners.
    - camera_icon_path: file path of the camera icon PNG.
    - flow_links: dict of {index: function} where index 0 to 3 correspond to utilities.
      If None, defaults to camera utility linked, others None.
    """

    pygame.init()
    flags = pygame.FULLSCREEN if FULLSCREEN_MODE else 0
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), flags)
    pygame.display.set_caption("Photo Booth")
    clock = pygame.time.Clock()

    # Gradient background
    top_color = (0, 50, 130)
    bottom_color = (0, 0, 40)
    bg_grad = create_gradient_surface(DISPLAY_WIDTH, DISPLAY_HEIGHT, top_color, bottom_color)

    font_title = pygame.font.Font(None, 120)
    font_sub = pygame.font.Font(None, 48)
    font_label = pygame.font.Font(None, 32)

    # Load and enhance camera icon
    camera_icon = pygame.image.load(camera_icon_path).convert_alpha()
    camera_icon_size = 160
    camera_icon = pygame.transform.smoothscale(camera_icon, (camera_icon_size, camera_icon_size))

    # Center position for camera circle
    center_x = DISPLAY_WIDTH // 2
    center_y = DISPLAY_HEIGHT // 2
    camera_radius = 120

    # Rectangle utility buttons configuration
    rect_width = 160
    rect_height = 160
    offset_x = 380  # Horizontal distance from center
    offset_y = 300  # Vertical distance from center

    # Intuitive color palette for each utility
    # Index 0: Top-Left (Warm Coral - energy, action)
    # Index 1: Top-Right (Mint Green - growth, health)
    # Index 2: Bottom-Left (Soft Purple - creativity, balance)
    # Index 3: Bottom-Right (Bright Yellow - optimism, warmth)
    colors = [
        {"default": (255, 140, 120), "hover": (255, 170, 150), "label": "About\nthe Team", "pos": (center_x - offset_x, center_y - offset_y)},  # Top-Left
        {"default": (100, 220, 180), "hover": (150, 240, 200), "label": "About\nThapar", "pos": (center_x + offset_x, center_y - offset_y)},  # Top-Right
        {"default": (180, 140, 220), "hover": (200, 160, 240), "label": "About\nSaturnalia", "pos": (center_x - offset_x, center_y + offset_y)},  # Bottom-Left
        {"default": (255, 200, 100), "hover": (255, 220, 150), "label": "About\nKAIRA", "pos": (center_x + offset_x, center_y + offset_y)},  # Bottom-Right
    ]

    # Create rectangle rects
    rects = []
    for color_info in colors:
        pos_x, pos_y = color_info["pos"]
        rect = pygame.Rect(pos_x - rect_width // 2, pos_y - rect_height // 2, rect_width, rect_height)
        rects.append(rect)

    # Default flow links
    if flow_links is None:
        flow_links = {0: 'camera', 1: None, 2: None, 3: None}

    while True:
        clock.tick(60)
        mouse_pos = pygame.mouse.get_pos()

        # Check if mouse is hovering over center circle
        dist_to_center = ((mouse_pos[0] - center_x) ** 2 + (mouse_pos[1] - center_y) ** 2) ** 0.5
        camera_hover = dist_to_center <= camera_radius

        # Event handling
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                # Check camera circle click
                if camera_hover:
                    linked_flow = flow_links.get(0)
                    if linked_flow == 'camera':
                        return 'camera'
                    elif callable(linked_flow):
                        return linked_flow()
                
                # Check rectangle clicks
                for idx, rect in enumerate(rects):
                    if rect.collidepoint(mouse_pos):
                        linked_flow = flow_links.get(idx + 1)
                        if callable(linked_flow):
                            return linked_flow()
                        else:
                            print(f"Clicked utility {idx + 1}, no linked function assigned.")

        # Draw background
        screen.blit(bg_grad, (0, 0))

        # Draw title
        title = font_title.render("Photo Booth", True, (255, 255, 255))
        screen.blit(title, title.get_rect(center=(DISPLAY_WIDTH // 2, 80)))

        # Draw subtitle
        sub = font_sub.render("Tap to start", True, (200, 200, 220))
        screen.blit(sub, sub.get_rect(center=(DISPLAY_WIDTH // 2, DISPLAY_HEIGHT - 80)))

        # Draw 4 utility rectangles at corners
        for idx, rect in enumerate(rects):
            is_hover = rect.collidepoint(mouse_pos)

            # Select color based on hover state
            color = colors[idx]["hover"] if is_hover else colors[idx]["default"]
            border_color = (200, 255, 220) if is_hover else (150, 200, 200)
            border_width = 5 if is_hover else 3

            # Draw shadow effect
            shadow_rect = rect.copy()
            shadow_rect.y += 5
            pygame.draw.rect(screen, (0, 0, 0, 100), shadow_rect, border_radius=20)

            # Draw rectangle with rounded corners
            pygame.draw.rect(screen, color, rect, border_radius=20)
            pygame.draw.rect(screen, border_color, rect, border_width, border_radius=20)

            # Draw placeholder icon
            cx, cy = rect.center
            if idx == 0:
                # Utility 1 (Top-Left): Gear icon
                draw_placeholder_gear(screen, cx, cy - 35, 40, (255, 255, 255))
            elif idx == 1:
                # Utility 2 (Top-Right): Plus icon
                draw_placeholder_plus(screen, cx, cy - 35, 40, (255, 255, 255))
            elif idx == 2:
                # Utility 3 (Bottom-Left): Sparkle icon
                draw_placeholder_sparkle(screen, cx, cy - 35, 40, (255, 255, 255))
            elif idx == 3:
                # Utility 4 (Bottom-Right): Star icon
                draw_placeholder_star(screen, cx, cy - 35, 40, (255, 255, 255))

            # Label below icon - multi-line text
            label_lines = colors[idx]["label"].split('\n')
            label_y_offset = cy + 10
            for line_idx, line in enumerate(label_lines):
                label = font_label.render(line, True, (220, 220, 220))
                label_rect = label.get_rect(center=(cx, label_y_offset + line_idx * 28))
                screen.blit(label, label_rect)

        # Draw enhanced centered circular camera button
        # Outer glow circle (largest)
        pygame.draw.circle(screen, (100, 200, 255), (center_x, center_y), camera_radius + 15, 3)
        
        # Medium circle border
        pygame.draw.circle(screen, (150, 220, 255), (center_x, center_y), camera_radius + 5, 2)
        
        # Main circle background (bright cyan)
        circle_color = (150, 220, 255) if camera_hover else (100, 200, 255)
        pygame.draw.circle(screen, circle_color, (center_x, center_y), camera_radius, 0)
        
        # Inner circle border
        pygame.draw.circle(screen, (200, 240, 255), (center_x, center_y), camera_radius, 4)

        # Draw the camera icon centered in the circle
        camera_icon_rect = camera_icon.get_rect(center=(center_x, center_y))
        screen.blit(camera_icon, camera_icon_rect)
        
        # Add a subtle inner glow
        glow_surf = pygame.Surface((camera_icon_size + 40, camera_icon_size + 40), pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (200, 240, 255, 60), (camera_icon_size // 2 + 20, camera_icon_size // 2 + 20), camera_radius - 10)
        screen.blit(glow_surf, (center_x - camera_icon_size // 2 - 20, center_y - camera_icon_size // 2 - 20))

        pygame.display.flip()





# ---------- Show Photo Booth Screen ----------
def show_photo_booth_screen():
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
        bg_grad = create_gradient_surface(DISPLAY_WIDTH, DISPLAY_HEIGHT, (15,23,42), (25,40,70))
        use_img = False
    font_title = pygame.font.Font(None, 120)
    font_sub = pygame.font.Font(None, 48)
    font_btn = pygame.font.Font(None, 56)
    font_status = pygame.font.Font(None, 32)
    btn_w, btn_h = 350, 130
    btn_rect = pygame.Rect((DISPLAY_WIDTH-btn_w)//2, DISPLAY_HEIGHT-280, btn_w, btn_h)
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
            screen.blit(bg_img, (0,0))
        else:
            screen.blit(bg_grad, (0,0))
        title = font_title.render("Photo Booth", True, (0,0,0))
        screen.blit(title, title.get_rect(center=(DISPLAY_WIDTH//2, 140)))
        sub = font_sub.render("Capture your perfect moment", True, (200, 200, 220))
        screen.blit(sub, sub.get_rect(center=(DISPLAY_WIDTH//2, 240)))
        status_col = (100, 255, 100) if CAMERA_READY else (255, 150, 100)
        status = font_status.render(f"Camera: {'Ready' if CAMERA_READY else 'Initialising…'}", True, status_col)
        screen.blit(status, status.get_rect(center=(DISPLAY_WIDTH//2, 340)))
        draw_button(screen, btn_rect, "START", font_btn, hover, not CAMERA_READY)
        pygame.display.flip()


# ---------- Display signed photo with button ----------
def display_signed_photo_with_button(signed_photo_path: str, duration: int = 5):
    img = cv2.imread(signed_photo_path)
    if img is None:
        print("Error: could not load signed photo")
        return
    img = resize_frame_letterbox(img, DISPLAY_WIDTH, DISPLAY_HEIGHT)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    pygame.init()
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
    pygame.display.set_caption("Your Signed Photo")
    img_surf = pygame.surfarray.make_surface(img_rgb.swapaxes(0,1))
    btn_w, btn_h = 250, 70
    btn_rect = pygame.Rect((DISPLAY_WIDTH - btn_w)//2, DISPLAY_HEIGHT - 120, btn_w, btn_h)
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
        screen.blit(img_surf, (0,0))
        draw_button(screen, btn_rect, "CONTINUE", font, hover)
        pygame.display.flip()


# ---------- QR Code Display ----------
def display_qr_code_with_button(qr_path):
    pygame.init()
    qr_img = pygame.image.load(qr_path)
    screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.FULLSCREEN)
    pygame.display.set_caption("QR Code")
    btn_w, btn_h = 200, 60
    btn_rect = pygame.Rect((DISPLAY_WIDTH - btn_w) // 2, DISPLAY_HEIGHT - 100, btn_w, btn_h)
    font = pygame.font.Font(None, 44)


    if os.path.exists(BACKGROUND_IMAGE_PATH):
        bg_img = pygame.image.load(BACKGROUND_IMAGE_PATH)
        bg_img = pygame.transform.scale(bg_img, (DISPLAY_WIDTH, DISPLAY_HEIGHT))
    else:
        bg_img = create_gradient_surface(DISPLAY_WIDTH, DISPLAY_HEIGHT, (15, 23, 42), (25, 40, 70))


    # QR code size and position centered
    qr_w, qr_h = qr_img.get_size()
    qr_x = (DISPLAY_WIDTH - qr_w) // 2
    qr_y = (DISPLAY_HEIGHT - qr_h) // 2 - 50  # slight upward shift


    while True:
        hover = btn_rect.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if btn_rect.collidepoint(pygame.mouse.get_pos()):
                    return
        screen.blit(bg_img, (0, 0))
        screen.blit(qr_img, (qr_x, qr_y))
        draw_button(screen, btn_rect, "DONE", font, hover)
        pygame.display.flip()


# ---------- Main Live Capture Workflow ----------
def live_video_capture_and_workflow(frame_path=FRAME_IMAGE_PATH):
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
    cap_btn = pygame.Rect((DISPLAY_WIDTH - btn_w)//2, DISPLAY_HEIGHT - 120, btn_w, btn_h)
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
        frame = cv2.flip(frame, 1)  # Flip preview horizontally to mirror user movements
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame_surf = pygame.surfarray.make_surface(frame_rgb.swapaxes(0, 1))
        hover_cap = cap_btn.collidepoint(pygame.mouse.get_pos())
        hover_exit = exit_btn.collidepoint(pygame.mouse.get_pos())
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if exit_btn.collidepoint(pygame.mouse.get_pos()):
                    return
                if cap_btn.collidepoint(pygame.mouse.get_pos()):
                    for fname in ("3.png", "2.png", "1.png"):
                        start = time.time()
                        while time.time() - start < 0.8:
                            ret2, fr2 = cap.read()
                            if not ret2:
                                continue
                            fr2 = resize_frame_without_stretch(fr2, DISPLAY_WIDTH, DISPLAY_HEIGHT)
                            # Flip countdown frames preview to keep consistent orientation
                            fr2 = cv2.flip(fr2, 1)
                            if fname in countdown_imgs:
                                h, w = fr2.shape[:2]
                                ci = countdown_imgs[fname]
                                ch, cw = ci.shape[:2]
                                x1 = (w - cw) // 2
                                y1 = (h - ch) // 2
                                fr2 = blend_countdown_overlay(fr2, ci, x1, x1 + cw, y1, y1 + ch)
                            fr2_rgb = cv2.cvtColor(fr2, cv2.COLOR_BGR2RGB)
                            surf2 = pygame.surfarray.make_surface(fr2_rgb.swapaxes(0, 1))
                            screen.blit(surf2, (0, 0))
                            pygame.display.flip()
                    ret3, photo = cap.read()
                    if not ret3:
                        print("Capture failed.")
                        continue
                    # Do NOT flip captured photo here, keep it true to reality
                    counter += 1
                    photo_path = os.path.join(photos_dir, f"{counter}.jpg")
                    cv2.imwrite(photo_path, photo)
                    framed = compose_photo_with_frame(counter, photo_path, frame_path)
                    sig_img = pygame_signature_rect()
                    if sig_img is None:
                        screen = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT),
                                                         pygame.FULLSCREEN if FULLSCREEN_MODE else 0)
                        continue
                    signed = paste_signature_on_frame(counter, framed, sig_img)
                    display_signed_photo_with_button(signed)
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


# ---------- Main ----------
def main():
    print("Starting Photo Booth…")
    print(f"Display resolution: {DISPLAY_WIDTH}x{DISPLAY_HEIGHT} (fullscreen={FULLSCREEN_MODE})")
    pygame.init()
    threading.Thread(target=initialise_camera_background, daemon=True).start()
    camera_icon_path = "camera_icon.png"  # Path to your camera icon image
    while True:
        result = show_intro_screen(camera_icon_path=camera_icon_path)
        if result == 'camera':
            if show_photo_booth_screen():
                live_video_capture_and_workflow()
                print("Returning to intro screen…")
            else:
                break
        elif result is False:
            break
    if GLOBAL_CAMERA is not None:
        GLOBAL_CAMERA.release()
        print("Camera released")
    pygame.quit()


if __name__ == "__main__":
    main()



#saturnalia
#thapar
#about the team
#about KAIRA