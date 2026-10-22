import pygame
import numpy as np
import threading
import time
import math
import cv2
import os
import subprocess
import sys
import webbrowser

from kaira_core import KAIRACore
from camera_service import demo as cam_demo

class KAIRAUI:
    def __init__(self, core):
        self.core = core
        pygame.init()

        # Use fullscreen mode
        try:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        except Exception:
            # Fallback to windowed mode if fullscreen fails
            self.screen = pygame.display.set_mode((1280, 720))

        self.demo_process = None  # Track the photo booth process
        
        # Screen setup (if not set above)
        if not hasattr(self, 'screen'):
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.screen_width, self.screen_height = self.screen.get_size()
        pygame.display.set_caption("KAIRA (Waiting for 'hey kaira')")
        
        # --- Fonts ---
        self.caption_font = pygame.font.SysFont("Arial", 36, bold=True)
        # NEW: Font for KAIRA's response
        self.kaira_response_font = pygame.font.SysFont("Arial", 34, italic=True) 

        # --- Colors ---
        self.bg_color = (0, 0, 0)
        self.accent_color = (0, 208, 255)      # Bright blue (listening)
        self.accent_color_dim = (0, 150, 200)  # Dim blue (waiting)
        self.caption_color = (255, 255, 255)   # User's final text
        self.realtime_color = (180, 180, 180)  # User's realtime text
        self.kaira_response_color = (200, 200, 255) # KAIRA's text

        # --- UI State (independent of core state) ---
        self.current_mouth_scale = 1.0
        self.is_blinking = False
        self.blink_scale = 1.0
        self.last_blink_time = time.time()
        self.animation_time = 0.0
        self.mic_particles = []
        self.clock = pygame.time.Clock()
        
        # UI's local copy of core state
        self.caption_display_duration = 3.0 # Fade-out time
        self.current_display_text = ""      # User's text
        self.kaira_response_text = ""       # KAIRA's text
        self.is_final_sentence = False
        self.is_kaira_speaking = False
        self.last_sentence_time = 0
        self.normalized_amplitude = 0.0
        self.listening_state = 'WAITING'

        # --- Add a microphone button (top right corner) ---
        self.mic_button_rect = pygame.Rect(self.screen_width - 200, 20, 180, 60)
        self.mic_button_color = (0, 208, 255)  # Bright blue
        self.mic_button_active_color = (255, 50, 50)  # Red when active
        self.mic_button_font = pygame.font.SysFont("Arial", 18, bold=True)
        self.mic_button_text_talk = "Talk to Kaira"
        self.mic_button_text_stop = "Stop Kaira"


        self.total_content_height = self.screen_height * 2  # 2 pages
        self.scroll_y = 0  # Current scroll position (0 = top, screen_height = bottom page)
        self.max_scroll = self.screen_height  # Can scroll down one full screen
        
        # Scrollbar appearance: make it wider for touch but invisible visually
        # Keep the hit area large so touch pens can reliably hit it
        self.scrollbar_width = 40
        # We intentionally do not draw visible colors to keep it invisible
        self.scrollbar_color = (0, 0, 0, 0)
        self.scrollbar_hover_color = (0, 0, 0, 0)
        self.scrollbar_drag_color = (0, 0, 0, 0)
        self.scrollbar_dragging = False
        self.scrollbar_drag_start_y = 0
        
        # ZMQ frame receiver thread (started lazily)
        self.camera_thread_started = False
        self.camera_receiver_thread = None

        # --- Team Images Viewer State ---
        self.viewing_team_images = False
        self.team_images = []
        self.team_images_loaded = False
        self.team_scroll_y = 0
        self.team_max_scroll = 0
        self.team_scrollbar_dragging = False
        self.team_scrollbar_drag_start_y = 0

        # Overlay message when launching external services (e.g., photo booth)
        self.overlay_message = None

        self.start_camera_receiver_thread()  # feeds the dashboard preview and the camera page
        print("KAIRA UI initialized.")   

    def update_animations(self, dt):
        """Update smooth animations"""
        self.animation_time += dt
        scale_speed = 5.0
        
        # Decay visual amplitude
        self.normalized_amplitude *= (1.0 - 4.0 * dt)

        # Get latest state from core
        core_state = self.core.get_state()
        if core_state['normalized_amplitude'] > self.normalized_amplitude:
             self.normalized_amplitude = core_state['normalized_amplitude']
             
        # --- Update UI state from core ---
        self.listening_state = core_state['listening_state']
        self.current_display_text = core_state['display_text']
        self.kaira_response_text = core_state['kaira_response_text']
        self.is_final_sentence = core_state['is_final_sentence']
        self.is_kaira_speaking = core_state['is_kaira_speaking']
        self.last_sentence_time = core_state['last_sentence_time']
        
        if self.listening_state == 'WAITING':
             pygame.display.set_caption("KAIRA (Press Spacebar to Talk)")
        else:
             pygame.display.set_caption("KAIRA (Listening...)")

        # Mouth scale (always reacts to sound)
        target = 1.0 + self.normalized_amplitude * 0.5
        self.current_mouth_scale += (target - self.current_mouth_scale) * scale_speed * dt
        
        # Blinking (Unchanged)
        current_time = time.time()
        if current_time - self.last_blink_time > 3.0 + np.random.rand() * 2.0:
            self.trigger_blink()
            self.last_blink_time = current_time
        if self.is_blinking:
            self.blink_scale = max(0.05, self.blink_scale - 10.0 * dt)
            if self.blink_scale <= 0.05:
                self.blink_scale = 0.05
                threading.Timer(0.15, self.end_blink).start()
        else:
            self.blink_scale = min(1.0, self.blink_scale + 10.0 * dt)
        
        # Mic animation particles (Unchanged)
        if len(self.mic_particles) < 3 and np.random.rand() < 0.1:
            self.mic_particles.append({'radius': 20, 'alpha': 255, 'growth_rate': 60})
        for particle in self.mic_particles[:]:
            particle['radius'] += particle['growth_rate'] * dt
            particle['alpha'] = max(0, particle['alpha'] - 200 * dt)
            if particle['alpha'] <= 0:
                self.mic_particles.remove(particle)
            
        # --- NEW FADE-OUT LOGIC ---
        # This one timer now handles fading for BOTH user text and AI text
        time_since_last_sentence = time.time() - self.last_sentence_time
        
        # Check if we should fade the user's final sentence
        if self.is_final_sentence and not self.is_kaira_speaking and (time_since_last_sentence > self.caption_display_duration):
            # Fade user's text if KAIRA doesn't respond
            self.core.state['display_text'] = "" 
            self.core.state['is_final_sentence'] = False

        # Check if we should fade KAIRA's final response
        if not self.is_kaira_speaking and self.kaira_response_text and (time_since_last_sentence > self.caption_display_duration):
             # Fade KAIRA's text after she finishes
             self.core.state['kaira_response_text'] = ""


    def trigger_blink(self):
        self.is_blinking = True

    def end_blink(self):
        self.is_blinking = False

    def draw_3d_mic_animation_on_surface(self, surface):
        """Draw 3D mic animation on a given surface"""
        mic_x = self.screen_width - 120
        mic_y = self.screen_height - 120
        
        if self.listening_state == 'LISTENING':
            if self.normalized_amplitude > 0.3: 
                base_color = (255, 50, 50) # Red
                pulse = 0.8 + 0.2 * self.normalized_amplitude
            else: 
                base_color = self.accent_color # Bright Blue
                pulse = 0.8 + 0.1 * math.sin(self.animation_time * 4) 
        else: # 'WAITING' state
            base_color = self.accent_color_dim # Dim Blue
            pulse = 0.7
        
        particle_color = self.accent_color if self.listening_state == 'LISTENING' else self.accent_color_dim
        for particle in self.mic_particles:
            alpha = int(particle['alpha'])
            color = (*particle_color, alpha)
            size = int(particle['radius'] * 2 + 10)
            if size > 0:
                surf = pygame.Surface((size, size), pygame.SRCALPHA)
                pygame.draw.circle(surf, color, (size // 2, size // 2), int(particle['radius']), 3)
                surface.blit(surf, (mic_x - size // 2, mic_y - size // 2))
        
        mic_size = int(35 * pulse)
        shadow_offset = 4
        pygame.draw.circle(surface, (20, 20, 20), 
                          (mic_x + shadow_offset, mic_y + shadow_offset), mic_size + 5)
        
        for i in range(3, 0, -1):
            alpha = int(100 / i)
            glow_color = (*base_color, alpha)
            glow_surf = pygame.Surface((mic_size * 3, mic_size * 3), pygame.SRCALPHA)
            pygame.draw.circle(glow_surf, glow_color, (mic_size * 3 // 2, mic_size * 3 // 2), mic_size + i * 8)
            surface.blit(glow_surf, (mic_x - mic_size * 3 // 2, mic_y - mic_size * 3 // 2))
        
        # ... (rest of mic drawing unchanged) ...
        for i in range(5):
            shade = tuple(max(0, c - i * 20) for c in base_color)
            pygame.draw.circle(surface, shade, (mic_x, mic_y - i), mic_size - i * 2)
        highlight_offset = int(mic_size * 0.3); pygame.draw.circle(surface, (255, 255, 255), (mic_x - highlight_offset, mic_y - highlight_offset), mic_size // 4)
        stem_width, stem_height = 12, 20; stem_rect = pygame.Rect(mic_x - stem_width // 2, mic_y + mic_size - 5, stem_width, stem_height); pygame.draw.rect(surface, base_color, stem_rect, border_radius=6)
        base_width, base_height = 30, 8; base_rect = pygame.Rect(mic_x - base_width // 2, mic_y + mic_size + stem_height - 8, base_width, base_height); pygame.draw.rect(surface, base_color, base_rect, border_radius=4)


    def draw_dashboard_page(self, surface):
        """Draw the KAIRA dashboard (first page)"""
        surface.fill(self.bg_color)
        center_x, center_y = self.screen_width // 2, self.screen_height // 2
        scale = min(self.screen_width, self.screen_height) / 100
        
        eye_color = self.accent_color if self.listening_state == 'LISTENING' else self.accent_color_dim
        eye_width, eye_height = int(20 * scale), int(30 * scale * self.blink_scale)
        eye_y = center_y - int(20 * scale)
        
        left_eye_rect = pygame.Rect(center_x - int(30 * scale) - eye_width // 2, eye_y - eye_height // 2, eye_width, eye_height)
        pygame.draw.rect(surface, eye_color, left_eye_rect, border_radius=int(5 * scale))
        right_eye_rect = pygame.Rect(center_x + int(30 * scale) - eye_width // 2, eye_y - eye_height // 2, eye_width, eye_height)
        pygame.draw.rect(surface, eye_color, right_eye_rect, border_radius=int(5 * scale))
        
        mouth_y, mouth_width = center_y + int(30 * scale), int(30 * scale)
        pygame.draw.line(surface, eye_color, (center_x - mouth_width, mouth_y), (center_x + mouth_width, mouth_y), int(5 * scale * self.current_mouth_scale))

        # Draw mic animation on the dashboard surface
        self.draw_3d_mic_animation_on_surface(surface)
        self.draw_camera_preview(surface)
        
        # Caption text
        if self.kaira_response_text:
            self.draw_wrapped_text_on_surface(
                surface,
                self.kaira_response_text,
                self.kaira_response_font,
                self.kaira_response_color,
                self.screen_width // 2, 
                self.screen_height - 80,
                max_width=self.screen_width - 100
            )
        elif self.current_display_text:
            color = self.caption_color if self.is_final_sentence else self.realtime_color
            self.draw_wrapped_text_on_surface(
                surface,
                self.current_display_text,
                self.caption_font,
                color,
                self.screen_width // 2, 
                self.screen_height - 80,
                max_width=self.screen_width - 100
            )
        
        # Mic button - changes based on listening state
        is_listening = self.listening_state != 'WAITING'
        button_color = self.mic_button_active_color if is_listening else self.mic_button_color
        button_text = self.mic_button_text_stop if is_listening else self.mic_button_text_talk
        
        pygame.draw.rect(surface, button_color, self.mic_button_rect, border_radius=10)
        text_surf = self.mic_button_font.render(button_text, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=self.mic_button_rect.center)
        surface.blit(text_surf, text_rect)
        
        # Scroll hint
        hint_font = pygame.font.SysFont("Arial", 20)
        hint_text = "⬇️ Scroll DOWN to access Camera Service"
        hint_surf = hint_font.render(hint_text, True, (120, 120, 120))
        hint_rect = hint_surf.get_rect(center=(self.screen_width // 2, self.screen_height - 30))
        bg_rect = hint_rect.inflate(20, 10)
        bg_surf = pygame.Surface(bg_rect.size, pygame.SRCALPHA)
        bg_surf.fill((0, 0, 0, 150))
        surface.blit(bg_surf, bg_rect)
        surface.blit(hint_surf, hint_rect)

    def draw_camera_preview(self, surface):
        """Live camera thumbnail (top-left) labelled with who face recognition sees."""
        frame = cam_demo.get_latest_frame()
        w = max(240, self.screen_width // 6)
        x, y = 20, 20
        if frame is None:
            h = w * 9 // 16
            pygame.draw.rect(surface, (20, 25, 35), (x, y, w, h), border_radius=8)
            msg = self.mic_button_font.render("Camera starting...", True, (120, 120, 120))
            surface.blit(msg, msg.get_rect(center=(x + w // 2, y + h // 2)))
        else:
            h = w * frame.shape[0] // frame.shape[1]
            rgb = cv2.cvtColor(cv2.resize(frame, (w, h)), cv2.COLOR_BGR2RGB)
            surface.blit(pygame.image.frombuffer(rgb.tobytes(), (w, h), "RGB"), (x, y))
        pygame.draw.rect(surface, self.accent_color_dim, (x, y, w, h), 2, border_radius=8)
        known, n = self.core.people, self.core.unknown_faces
        text = ", ".join(known + ([f"{n} unknown"] if n else [])) or "No one in view"
        label = self.mic_button_font.render(text, True, self.accent_color if known else (150, 150, 150))
        surface.blit(label, (x, y + h + 8))

    def draw_wrapped_text_on_surface(self, surface, text, font, color, center_x, bottom_y, max_width):
        """Helper function to draw word-wrapped text on a given surface"""
        words = text.split(' ')
        lines = []
        current_line = ""
        
        for word in words:
            test_line = f"{current_line} {word}".strip()
            if font.size(test_line)[0] <= max_width:
                current_line = test_line
            else:
                lines.append(current_line)
                current_line = word
        lines.append(current_line)
        
        line_height = font.get_linesize()
        for i, line in enumerate(reversed(lines)):
            line_surf = font.render(line, True, color)
            line_rect = line_surf.get_rect(
                center=(center_x, bottom_y - i * line_height - line_height // 2)
            )
            surface.blit(line_surf, line_rect)

    # ---------------- Scrollable content helpers ----------------
    def start_camera_receiver_thread(self):
        """Start camera_service's ZMQ frame receiver in background once."""
        if self.camera_thread_started:
            return
        try:
            self.camera_receiver_thread = threading.Thread(target=cam_demo.zmq_frame_receiver, daemon=True)
            self.camera_receiver_thread.start()
            self.camera_thread_started = True
            print("Camera receiver thread started.")
        except Exception as e:
            print(f"Failed to start camera receiver: {e}")

    def draw_camera_page(self, surface):
        """Draw the camera service page (second page, shown when scrolled down)."""
        # Dark background
        surface.fill((10, 15, 25))
        
        # Title
        title_font = pygame.font.SysFont("Arial", 48, bold=True)
        title = title_font.render("📷 CAMERA SERVICE", True, (0, 220, 255))
        surface.blit(title, (self.screen_width // 2 - title.get_width() // 2, 30))
        
        # Load and display 4 button images in 2x2 grid
        button_images = [
            "camera_service/Icons/about sat buttton button.png",
            "camera_service/Icons/about thapar button blue.png",
            "camera_service/Icons/about the team button blue.png",
            "camera_service/Icons/About Kaira button blue.png",
        ]
        
        # Button layout - scaled down to fit in UI, more dispersed, centered vertically
        btn_scale_width = 350
        btn_scale_height = 150
        spacing_h = 120  # Increased horizontal spacing
        spacing_v = 80   # Increased vertical spacing
        
        # Calculate total height and center vertically
        total_height = (btn_scale_height * 2) + spacing_v
        start_y = (self.screen_height - total_height) // 2 + 20  # Center vertically with slight offset
        
        # Calculate positions for 2x2 grid
        total_width = (btn_scale_width * 2) + spacing_h
        start_x = (self.screen_width - total_width) // 2
        
        self.camera_icon_buttons = []
        
        for i, img_path in enumerate(button_images):
            # Calculate position (2x2 grid)
            row = i // 2
            col = i % 2
            x = start_x + col * (btn_scale_width + spacing_h)
            y = start_y + row * (btn_scale_height + spacing_v)
            
            try:
                # Load and scale image
                img = pygame.image.load(img_path).convert_alpha()
                img = pygame.transform.smoothscale(img, (btn_scale_width, btn_scale_height))
                
                # Draw image
                surface.blit(img, (x, y))
                
            except Exception as e:
                # Fallback if image not found
                pygame.draw.rect(surface, (30, 40, 60), pygame.Rect(x, y, btn_scale_width, btn_scale_height), border_radius=10)
                pygame.draw.rect(surface, (0, 180, 255), pygame.Rect(x, y, btn_scale_width, btn_scale_height), 2, border_radius=10)
            
            # Store rect for click detection
            rect = pygame.Rect(x, y, btn_scale_width, btn_scale_height)
            self.camera_icon_buttons.append(rect)
        
        # Center camera button (circular) with camera icon image
        center_x = self.screen_width // 2
        center_y = start_y + (total_height // 2)  # Perfect center between the 4 buttons
        camera_radius = 80
        
        mouse_pos = pygame.mouse.get_pos()
        adjusted_mouse_y = mouse_pos[1] + self.scroll_y - self.screen_height
        dist_to_center = ((mouse_pos[0] - center_x) ** 2 + (adjusted_mouse_y - center_y) ** 2) ** 0.5
        hover = dist_to_center <= camera_radius
        
        # Draw camera button background (white/light gray)
        if hover:
            pygame.draw.circle(surface, (255, 255, 255), (center_x, center_y), camera_radius + 5)
            pygame.draw.circle(surface, (240, 240, 240), (center_x, center_y), camera_radius)
        else:
            pygame.draw.circle(surface, (220, 220, 220), (center_x, center_y), camera_radius)
        
        pygame.draw.circle(surface, (0, 0, 0), (center_x, center_y), camera_radius, 4)
        
        # Load and draw camera icon image
        try:
            camera_icon = pygame.image.load("camera_service/Icons/camera_icon.png").convert_alpha()
            icon_size = int(camera_radius * 1.2)
            camera_icon = pygame.transform.smoothscale(camera_icon, (icon_size, icon_size))
            surface.blit(camera_icon, (center_x - icon_size // 2, center_y - icon_size // 2))
        except:
            # Fallback to emoji if image not found
            cam_font = pygame.font.SysFont("Arial", 42, bold=True)
            cam_text = cam_font.render("📷", True, (0, 0, 0))
            surface.blit(cam_text, (center_x - cam_text.get_width() // 2, center_y - cam_text.get_height() // 2))
        
        # Store button for click detection
        self.camera_launch_btn = pygame.Rect(center_x - camera_radius, center_y - camera_radius, 
                                             camera_radius * 2, camera_radius * 2)
        
        # Footer
        footer_y = self.screen_height - 40
        footer_font = pygame.font.SysFont("Arial", 16, italic=True)
        footer_text = "💡 Scroll up or press UP arrow to return • Click icons above for information"
        footer_surf = footer_font.render(footer_text, True, (100, 120, 140))
        surface.blit(footer_surf, (self.screen_width // 2 - footer_surf.get_width() // 2, footer_y))

    def load_team_images(self):
        """Load team images from the team folder."""
        if self.team_images_loaded:
            return

        # Clear any previously loaded images
        self.team_images = []

        team_folder = os.path.join(os.path.dirname(__file__), "team")
        if not os.path.exists(team_folder):
            print(f"⚠️ Team folder not found: {team_folder}")
            return

        # Load specific numbered images in order (1.jpg, 2.jpg, 3.jpg)
        image_files = []
        for i in range(1, 4):  # 1, 2, 3
            # Try different extensions
            for ext in ['.jpg', '.jpeg', '.JPG', '.JPEG', '.png', '.PNG']:
                img_path = os.path.join(team_folder, f"{i}{ext}")
                if os.path.exists(img_path):
                    image_files.append(img_path)
                    break
            else:
                print(f"⚠️ Image {i} not found in team folder")

        # Load images
        total_height = 0
        for img_path in image_files:
            try:
                img = pygame.image.load(img_path).convert_alpha()

                # Scale image to fit screen width while maintaining aspect ratio
                img_width, img_height = img.get_size()
                scale_factor = self.screen_width / img_width
                new_height = int(img_height * scale_factor)
                scaled_img = pygame.transform.smoothscale(img, (self.screen_width, new_height))
                self.team_images.append(scaled_img)
                total_height += new_height
                print(f"✅ Loaded team image: {os.path.basename(img_path)}")
            except Exception as e:
                print(f"❌ Failed to load {img_path}: {e}")

        # Calculate scrollable area
        self.team_max_scroll = max(0, total_height - self.screen_height)
        self.team_images_loaded = True
        print(f"📸 Loaded {len(self.team_images)} team images, total height: {total_height}px")

    def draw_team_images_view(self):
        """Draw the team images in a scrollable view."""
        # Black background
        self.screen.fill((0, 0, 0))

        if not self.team_images:
            # Show message if no images loaded
            font = pygame.font.SysFont("Arial", 32)
            text = font.render("No team images found", True, (255, 255, 255))
            self.screen.blit(text, (self.screen_width // 2 - text.get_width() // 2,
                                   self.screen_height // 2))
            return

        # Draw images stacked vertically with scroll offset
        y_offset = -self.team_scroll_y
        for img in self.team_images:
            img_height = img.get_height()
            # Only draw if visible on screen
            if y_offset + img_height > 0 and y_offset < self.screen_height:
                self.screen.blit(img, (0, y_offset))
            y_offset += img_height

        # Draw scrollbar if needed
        if self.team_max_scroll > 0:
            self.draw_team_scrollbar()

        # Draw back button (top-left corner)
        back_button_x = 20
        back_button_y = 20
        back_button_width = 120
        back_button_height = 50

        # Store button rect for click detection
        self.team_back_button = pygame.Rect(back_button_x, back_button_y, back_button_width, back_button_height)

        # Check if mouse is hovering
        mouse_pos = pygame.mouse.get_pos()
        is_hovering = self.team_back_button.collidepoint(mouse_pos)

        # Draw button background
        button_color = (0, 150, 255) if is_hovering else (0, 100, 200)
        pygame.draw.rect(self.screen, button_color, self.team_back_button, border_radius=10)
        pygame.draw.rect(self.screen, (255, 255, 255), self.team_back_button, 2, border_radius=10)

        # Draw button text
        button_font = pygame.font.SysFont("Arial", 22, bold=True)
        button_text = button_font.render("← Back", True, (255, 255, 255))
        text_x = back_button_x + (back_button_width - button_text.get_width()) // 2
        text_y = back_button_y + (back_button_height - button_text.get_height()) // 2
        self.screen.blit(button_text, (text_x, text_y))

        # Also show ESC hint in top-right
        hint_font = pygame.font.SysFont("Arial", 16, italic=True)
        hint_text = hint_font.render("(or press ESC)", True, (150, 150, 150))
        self.screen.blit(hint_text, (back_button_x + back_button_width + 15, back_button_y + 17))

    def draw_team_scrollbar(self):
        """Draw scrollbar for team images view."""
        scrollbar_x = self.screen_width - 20
        scrollbar_width = 10

        # Calculate scrollbar thumb
        thumb_height = max(30, int((self.screen_height / (self.team_max_scroll + self.screen_height)) * self.screen_height))
        thumb_y = int((self.team_scroll_y / self.team_max_scroll) * (self.screen_height - thumb_height))

        # Draw track
        pygame.draw.rect(self.screen, (50, 50, 50), (scrollbar_x, 0, scrollbar_width, self.screen_height))
        # Draw thumb
        pygame.draw.rect(self.screen, (150, 150, 150), (scrollbar_x, thumb_y, scrollbar_width, thumb_height), border_radius=5)

    def get_scrollbar_rect(self):
        """Calculate scrollbar rectangle."""
        # Scrollbar on right edge
        scrollbar_x = self.screen_width - self.scrollbar_width
        # Scrollbar thumb height proportional to visible area
        thumb_height = max(30, int((self.screen_height / self.total_content_height) * self.screen_height))
        # Thumb position based on scroll
        thumb_y = int((self.scroll_y / self.max_scroll) * (self.screen_height - thumb_height))
        return pygame.Rect(scrollbar_x, thumb_y, self.scrollbar_width, thumb_height)
    
    def draw_scrollbar(self):
        """Draw the scrollbar."""
        if self.max_scroll <= 0:
            return  # No scrollbar needed if content fits
        # Intentionally do not draw visible scrollbar; keep hit area for touch input
        # This keeps the scrollbar invisible but touch-sensitive (hitbox is returned by get_scrollbar_rect)
        return
    
    def launch_camera_service(self):
        """Launch the photo booth (camera_service/demo.py) when the camera icon is clicked."""
        if self.demo_process is not None and self.demo_process.poll() is None:
            print("Photo booth already running")
            return
        self.demo_process = subprocess.Popen([sys.executable, 'demo.py'],
                                             cwd=os.path.join(os.path.dirname(__file__), 'camera_service'))
        print("✅ Photo booth launched")

    def handle_mic_button_click(self, event):
        """Handle click events for the microphone button - toggles talk/stop."""
        if event.type == pygame.MOUSEBUTTONDOWN and self.mic_button_rect.collidepoint(event.pos):
            # Check current state and toggle
            if self.listening_state == 'WAITING':
                print("🎤 Talk to Kaira - Starting recording...")
                self.core.enable_conversation_mode()
                self.core.start_recording()
            else:
                print("🛑 Stop Kaira - Stopping recording...")
                self.core.stop_recording()

    def run(self):
        """Main UI application loop (MODIFIED)"""
        
        # --- NEW: Updated print instructions ---
        print("=" * 70)
        print("🤖 KAIRA - AI Assistant with Camera Service")
        print("=" * 70)
        print("\n🎮 CONTROLS:")
        print("  SPACEBAR or 'Talk to Kaira' BUTTON → Start talking")
        print("  SPACEBAR or 'Stop Kaira' BUTTON → Stop talking")
        print("  SCROLL DOWN or DOWN ARROW → Access Camera Service")
        print("  SCROLL UP or UP ARROW → Back to Dashboard")
        print("  Drag SCROLLBAR → Navigate between pages")
        print("  ESC → Exit")
        print("=" * 70 + "\n")
        # --- END NEW ---
        
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            
            # --- Key Event Handling (Wake Word Mode) ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                # Handle team images view events separately
                if self.viewing_team_images:
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                        # Exit team images view
                        self.viewing_team_images = False
                        self.team_scroll_y = 0
                        print("🔙 Exiting team images view")
                    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                        # Check if back button was clicked
                        if hasattr(self, 'team_back_button') and self.team_back_button.collidepoint(event.pos):
                            self.viewing_team_images = False
                            self.team_scroll_y = 0
                            print("🔙 Back button clicked - exiting team images view")
                    elif event.type == pygame.MOUSEWHEEL:
                        # Scroll team images
                        scroll_amount = event.y * 50
                        self.team_scroll_y = max(0, min(self.team_max_scroll, self.team_scroll_y - scroll_amount))
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_UP:
                            self.team_scroll_y = max(0, self.team_scroll_y - 100)
                        elif event.key == pygame.K_DOWN:
                            self.team_scroll_y = min(self.team_max_scroll, self.team_scroll_y + 100)
                    continue  # Skip normal event handling

                # Normal mode event handling
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    if event.key == pygame.K_SPACE:
                        # Enable conversation mode and start recording
                        # This ensures auto-listen works even when manually triggered
                        self.core.enable_conversation_mode()
                        self.core.start_recording()
                    # Keyboard scrolling
                    if event.key == pygame.K_UP:
                        self.scroll_y = max(0, self.scroll_y - 100)
                        print(f"⬆️ UP arrow: scroll_y = {self.scroll_y}")
                    elif event.key == pygame.K_DOWN:
                        self.scroll_y = min(self.max_scroll, self.scroll_y + 100)
                        print(f"⬇️ DOWN arrow: scroll_y = {self.scroll_y}")
                        if self.scroll_y > 0:
                            self.start_camera_receiver_thread()
                
                # Mouse wheel scrolling
                elif event.type == pygame.MOUSEWHEEL:
                    scroll_amount = event.y * 50  # Scroll sensitivity
                    self.scroll_y = max(0, min(self.max_scroll, self.scroll_y - scroll_amount))
                    print(f"�️ Mouse wheel: scroll_y = {self.scroll_y}")
                    if self.scroll_y > 0:
                        self.start_camera_receiver_thread()
                
                # Scrollbar dragging and button clicks
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    scrollbar_rect = self.get_scrollbar_rect()
                    if scrollbar_rect.collidepoint(event.pos):
                        self.scrollbar_dragging = True
                        self.scrollbar_drag_start_y = event.pos[1] - scrollbar_rect.y
                    # Handle mic button click (only on page 1)
                    elif self.scroll_y < self.screen_height / 2 and self.mic_button_rect.collidepoint(event.pos):
                        print("Microphone button clicked!")
                        self.core.enable_conversation_mode()
                        self.core.start_recording()
                    # Handle camera launch button click (only on page 2)
                    elif self.scroll_y > self.screen_height / 2 and hasattr(self, 'camera_launch_btn'):
                        # Adjust click position for scroll
                        adjusted_y = event.pos[1] + self.scroll_y - self.screen_height
                        adjusted_pos = (event.pos[0], adjusted_y)
                        if self.camera_launch_btn.collidepoint(adjusted_pos):
                            print("🚀 Launching Camera Service Photo Booth...")
                            self.launch_camera_service()
                        # Check camera icon buttons (info buttons)
                        elif hasattr(self, 'camera_icon_buttons'):
                            for i, btn_rect in enumerate(self.camera_icon_buttons):
                                if btn_rect.collidepoint(adjusted_pos):
                                    print(f"📋 Info button {i} clicked")
                                    # Button 0 is "About Saturnalia"
                                    if i == 0:
                                        webbrowser.open("https://saturnalia.in/")
                                    # Button 2 is "About the Team"
                                    elif i == 2:
                                        print("👥 Loading team images...")
                                        self.team_images_loaded = False  # Force reload
                                        self.load_team_images()
                                        self.viewing_team_images = True
                                        self.team_scroll_y = 0
                                    # Add handlers for other buttons here if needed
                                    break
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.scrollbar_dragging = False
                
                elif event.type == pygame.MOUSEMOTION:
                    if self.scrollbar_dragging:
                        scrollbar_rect = self.get_scrollbar_rect()
                        thumb_height = scrollbar_rect.height
                        new_thumb_y = event.pos[1] - self.scrollbar_drag_start_y
                        # Convert thumb position to scroll position
                        max_thumb_y = self.screen_height - thumb_height
                        self.scroll_y = int((new_thumb_y / max_thumb_y) * self.max_scroll)
                        self.scroll_y = max(0, min(self.max_scroll, self.scroll_y))
                        if self.scroll_y > 0:
                            self.start_camera_receiver_thread()

            # --- END MODIFIED ---

            # If viewing team images, draw that instead of normal UI
            if self.viewing_team_images:
                self.draw_team_images_view()
                pygame.display.flip()
                continue

            self.update_animations(dt)

            # Create a large virtual canvas for all content
            canvas = pygame.Surface((self.screen_width, self.total_content_height))

            # Draw page 1: KAIRA dashboard (top half of canvas)
            page1_surf = pygame.Surface((self.screen_width, self.screen_height))
            self.draw_dashboard_page(page1_surf)
            canvas.blit(page1_surf, (0, 0))

            # Draw page 2: Camera service (bottom half of canvas)
            page2_surf = pygame.Surface((self.screen_width, self.screen_height))
            self.draw_camera_page(page2_surf)
            canvas.blit(page2_surf, (0, self.screen_height))
            
            # Blit visible portion of canvas to screen based on scroll position
            visible_rect = pygame.Rect(0, self.scroll_y, self.screen_width, self.screen_height)
            self.screen.blit(canvas, (0, 0), visible_rect)
            
            # Draw scrollbar on top
            self.draw_scrollbar()
            # Draw overlay message if set (e.g., Opening SAT-PHOTO-BOOTH...)
            if self.overlay_message:
                overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
                overlay.fill((0, 0, 0, 170))
                self.screen.blit(overlay, (0, 0))
                font_overlay = pygame.font.SysFont('Arial', 40, bold=True)
                msg_surf = font_overlay.render(self.overlay_message, True, (255, 255, 255))
                msg_rect = msg_surf.get_rect(center=(self.screen_width // 2, self.screen_height // 2))
                self.screen.blit(msg_surf, msg_rect)
            
            pygame.display.flip()

        self.cleanup()

    def cleanup(self):
        """Clean up UI resources"""
        try:
            pygame.quit()
        except:
            pass
        print("KAIRA UI shut down.")