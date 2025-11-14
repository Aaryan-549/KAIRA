import pygame
import numpy as np
import threading
import time
import math
import cv2
import os

# Skip heavy imports in demo mode
if os.environ.get('KAIRA_DEMO_MODE') != '1':
    from kaira_core import KAIRACore
else:
    KAIRACore = None  # Type hint only

# Camera service integration (lightweight live-preview)
from camera_service import demo as cam_demo

class KAIRAUI:
    def __init__(self, core):
        self.core = core
        pygame.init()
        
        # Auto-start camera services
        self.camera_services_started = False
        self.start_camera_services()
        
        # Screen setup - Fullscreen mode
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
        # Expose TTS playback flag for debug overlay
        self.tts_playback_active = False

        # --- Add a microphone button (top right corner) ---
        self.mic_button_rect = pygame.Rect(self.screen_width - 200, 20, 180, 60)
        self.mic_button_color = (0, 208, 255)  # Bright blue
        self.mic_button_active_color = (255, 50, 50)  # Red when active
        self.mic_button_font = pygame.font.SysFont("Arial", 18, bold=True)
        self.mic_button_text_talk = "Talk to Kaira"
        self.mic_button_text_stop = "Stop Kaira"
        
        # --- Camera service loading overlay ---
        self.show_loading_overlay = False
        self.loading_start_time = 0
        self.loading_duration = 3.0  # Show overlay for 3 seconds

        # --- Scrollable content with visible scrollbar ---
        # Two-page layout: KAIRA dashboard (page 1) + Camera service (page 2)
        self.total_content_height = self.screen_height * 2  # 2 pages
        self.scroll_y = 0  # Current scroll position (0 = top, screen_height = bottom page)
        self.max_scroll = self.screen_height  # Can scroll down one full screen
        
        # Scrollbar appearance
        self.scrollbar_width = 12
        self.scrollbar_color = (100, 100, 100)
        self.scrollbar_hover_color = (150, 150, 150)
        self.scrollbar_drag_color = (200, 200, 200)
        self.scrollbar_dragging = False
        self.scrollbar_drag_start_y = 0
        
        # ZMQ frame receiver thread (started lazily)
        self.camera_thread_started = False
        self.camera_receiver_thread = None
        
        # --- Animated scroll button (upper left corner) ---
        scroll_btn_size = 70
        self.scroll_button_rect = pygame.Rect(
            20,  # 20px from left edge
            20,  # 20px from top
            scroll_btn_size,
            scroll_btn_size
        )
        self.scroll_button_bounce = 0  # Animation: 0 to 10 pixels
        self.scroll_button_bounce_direction = 1  # 1 = down, -1 = up
        self.target_scroll = 0  # For smooth scrolling
        self.scroll_speed = 0.15  # Interpolation speed

        print("KAIRA UI initialized.")   

    def update_animations(self, dt):
        """Update smooth animations"""
        self.animation_time += dt
        scale_speed = 5.0
        
        # Decay visual amplitude
        self.normalized_amplitude *= (1.0 - 4.0 * dt)
        
        # Update scroll button bounce animation
        self.scroll_button_bounce += 0.08 * self.scroll_button_bounce_direction
        if self.scroll_button_bounce >= 12:
            self.scroll_button_bounce = 12
            self.scroll_button_bounce_direction = -1
        elif self.scroll_button_bounce <= 0:
            self.scroll_button_bounce = 0
            self.scroll_button_bounce_direction = 1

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
        # New: read TTS playback active flag from core state
        self.tts_playback_active = core_state.get('tts_playback_active', False)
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
        
        # Animated scroll button (only show when on main page)
        if self.scroll_y < 100:  # Only show on dashboard page
            mouse_pos = pygame.mouse.get_pos()
            bounce_offset_rect = self.scroll_button_rect.move(0, int(self.scroll_button_bounce))
            is_hover = bounce_offset_rect.collidepoint(mouse_pos)
            
            self.draw_scroll_button(surface, bounce_offset_rect, is_hover)
            
            # "Go to Sat-Booth" text below button (centered under the button in upper right)
            scroll_text_font = pygame.font.SysFont("Arial", 14, bold=True)
            scroll_text = scroll_text_font.render("Go to Sat-Booth", True, (0, 208, 255) if is_hover else (0, 150, 200))
            scroll_text_rect = scroll_text.get_rect(center=(bounce_offset_rect.centerx, 
                                                            bounce_offset_rect.bottom + 15))
            surface.blit(scroll_text, scroll_text_rect)

        # Debug overlay: show TTS and speaking state (small, unobtrusive)
        debug_bg = (10, 10, 10, 180)
        try:
            dbg_surf = pygame.Surface((220, 48), pygame.SRCALPHA)
            dbg_surf.fill((20, 20, 20, 180))
            status_font = pygame.font.SysFont("Arial", 14, bold=True)
            speak_text = f"Kaira speaking: {'YES' if self.is_kaira_speaking else 'NO'}"
            tts_text = f"TTS active: {'YES' if self.tts_playback_active else 'NO'}"
            s1 = status_font.render(speak_text, True, (255,200,200) if self.is_kaira_speaking else (180,180,180))
            s2 = status_font.render(tts_text, True, (180,200,255) if self.tts_playback_active else (180,180,180))
            dbg_surf.blit(s1, (8, 6))
            dbg_surf.blit(s2, (8, 26))
            surface.blit(dbg_surf, (12, 12))
        except Exception:
            pass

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
    
    def draw_scroll_button(self, surface, rect, is_hover):
        """Draw animated scroll button - solid blue"""
        center = rect.center
        radius = rect.width // 2
        
        # Shadow
        shadow_offset = 4
        pygame.draw.circle(surface, (0, 0, 0, 80), 
                          (center[0] + shadow_offset, center[1] + shadow_offset), 
                          radius)
        
        # Glow effect when hovering
        if is_hover:
            for i in range(3):
                glow_radius = radius + 8 - i * 3
                glow_alpha = 60 - i * 20
                glow_surf = pygame.Surface((glow_radius * 2, glow_radius * 2), pygame.SRCALPHA)
                pygame.draw.circle(glow_surf, (0, 220, 255, glow_alpha), (glow_radius, glow_radius), glow_radius)
                surface.blit(glow_surf, (center[0] - glow_radius, center[1] - glow_radius))
        
        # Main button circle - solid blue
        button_color = (0, 220, 255) if is_hover else (0, 208, 255)  # Solid bright blue
        pygame.draw.circle(surface, button_color, center, radius)
        # Lighter border for depth
        pygame.draw.circle(surface, (100, 230, 255), center, radius, 2)
        
        # Double chevron arrows (animated)
        arrow_offset = int(self.scroll_button_bounce * 0.3)
        chevron_points_1 = [
            (center[0] - 15, center[1] - 8 + arrow_offset),
            (center[0], center[1] + 2 + arrow_offset),
            (center[0] + 15, center[1] - 8 + arrow_offset)
        ]
        chevron_points_2 = [
            (center[0] - 15, center[1] + 2 + arrow_offset),
            (center[0], center[1] + 12 + arrow_offset),
            (center[0] + 15, center[1] + 2 + arrow_offset)
        ]
        pygame.draw.lines(surface, (255, 255, 255), False, chevron_points_1, 4)
        pygame.draw.lines(surface, (255, 255, 255), False, chevron_points_2, 4)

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
        
        scrollbar_rect = self.get_scrollbar_rect()
        
        # Background track
        track_rect = pygame.Rect(self.screen_width - self.scrollbar_width, 0, self.scrollbar_width, self.screen_height)
        pygame.draw.rect(self.screen, (40, 40, 40), track_rect)
        
        # Scrollbar thumb
        mouse_pos = pygame.mouse.get_pos()
        if self.scrollbar_dragging:
            color = self.scrollbar_drag_color
        elif scrollbar_rect.collidepoint(mouse_pos):
            color = self.scrollbar_hover_color
        else:
            color = self.scrollbar_color
        
        pygame.draw.rect(self.screen, color, scrollbar_rect, border_radius=6)
    
    def draw_loading_overlay(self):
        """Draw loading overlay when launching camera service"""
        # Semi-transparent black overlay
        overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        
        # Loading box
        box_width, box_height = 500, 200
        box_x = (self.screen_width - box_width) // 2
        box_y = (self.screen_height - box_height) // 2
        
        # Box background with border
        pygame.draw.rect(self.screen, (20, 25, 35), pygame.Rect(box_x, box_y, box_width, box_height), border_radius=20)
        pygame.draw.rect(self.screen, (0, 208, 255), pygame.Rect(box_x, box_y, box_width, box_height), 3, border_radius=20)
        
        # Title
        title_font = pygame.font.SysFont("Arial", 36, bold=True)
        title_text = title_font.render("📸 Starting Sat-Booth", True, (0, 208, 255))
        title_rect = title_text.get_rect(center=(self.screen_width // 2, box_y + 60))
        self.screen.blit(title_text, title_rect)
        
        # Loading dots animation
        elapsed = time.time() - self.loading_start_time
        dots = "." * (int(elapsed * 2) % 4)
        loading_font = pygame.font.SysFont("Arial", 24)
        loading_text = loading_font.render(f"Loading{dots}", True, (200, 200, 200))
        loading_rect = loading_text.get_rect(center=(self.screen_width // 2, box_y + 120))
        self.screen.blit(loading_text, loading_rect)
    
    def start_camera_services(self):
        """Auto-start camera services (serve_camera.py and camera_recv.py) on UI launch"""
        import subprocess
        import sys
        import os
        
        if self.camera_services_started:
            return
        
        try:
            print("\n" + "="*70)
            print("STARTING CAMERA SERVICES")
            print("="*70)
            
            # Get the main KAIRA directory
            kaira_dir = os.path.dirname(__file__)
            
            # Check if venv python exists
            venv_python = os.path.join(kaira_dir, '.venv', 'Scripts', 'python.exe')
            if os.path.exists(venv_python):
                python_exe = venv_python
                print(f"Using venv Python: {python_exe}")
            else:
                python_exe = sys.executable
                print(f"Using system Python: {python_exe}")
            
            # Start serve_camera.py (WebRTC server on port 8081)
            serve_camera_path = os.path.join(kaira_dir, 'serve_camera.py')
            if os.path.exists(serve_camera_path):
                subprocess.Popen(
                    [python_exe, 'serve_camera.py'],
                    cwd=kaira_dir,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                print("✅ serve_camera.py started (WebRTC on port 8081)")
                time.sleep(2)  # Give it time to start
            else:
                print(f"⚠️ serve_camera.py not found at {serve_camera_path}")
            
            # Start camera_recv.py (ZMQ publisher on port 5555)
            camera_recv_path = os.path.join(kaira_dir, 'camera_recv.py')
            if os.path.exists(camera_recv_path):
                subprocess.Popen(
                    [python_exe, 'camera_recv.py'],
                    cwd=kaira_dir,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                )
                print("✅ camera_recv.py started (ZMQ publisher on port 5555)")
                time.sleep(1)
            else:
                print(f"⚠️ camera_recv.py not found at {camera_recv_path}")
            
            self.camera_services_started = True
            print("="*70)
            print("CAMERA SERVICES READY")
            print("="*70 + "\n")
            
        except Exception as e:
            print(f"❌ Error starting camera services: {e}")
            print("You can manually start them with: python start_camera_services.py")

    def launch_camera_service(self):
        """Launch the camera service photo booth in a separate process (hidden terminal)"""
        import subprocess
        import sys
        import os
        
        try:
            # Show loading overlay
            self.show_loading_overlay = True
            self.loading_start_time = time.time()
            
            # Get the path to camera_service directory
            camera_service_dir = os.path.join(os.path.dirname(__file__), 'camera_service')
            demo_path = os.path.join(camera_service_dir, 'demo.py')
            
            # Launch in separate process WITHOUT showing console window
            if os.name == 'nt':  # Windows
                # Use CREATE_NO_WINDOW flag (0x08000000) to hide terminal
                CREATE_NO_WINDOW = 0x08000000
                subprocess.Popen([sys.executable, 'demo.py'], 
                               cwd=camera_service_dir,
                               creationflags=CREATE_NO_WINDOW)
            else:  # Linux/Mac
                subprocess.Popen([sys.executable, 'demo.py'], 
                               cwd=camera_service_dir,
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
            
            print("✅ Camera service launched successfully (background)")
            print("📸 Photo booth should open in a new window")
            
        except Exception as e:
            print(f"❌ Error launching camera service: {e}")
            print("Make sure camera services are running (start_camera_services.py)")
            self.show_loading_overlay = False
    
    def handle_mic_button_click(self, event):
        """Handle click events for the microphone button - toggles talk/stop."""
        if event.type == pygame.MOUSEBUTTONDOWN and self.mic_button_rect.collidepoint(event.pos):
            # Check current state and toggle
            if self.listening_state == 'WAITING':
                print("🎤 Talk to Kaira - Starting recording...")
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
        print("\n📝 NOTE: Start camera services first with:")
        print("  python launch_camera_services.py")
        print("=" * 70 + "\n")
        # --- END NEW ---
        
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            
            # --- Key Event Handling (Wake Word Mode) ---
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    if event.key == pygame.K_SPACE:
                        # Only call start_recording.
                        # We will no longer check if it's already recording,
                        # the core will handle that.
                        self.core.start_recording()
                    # Keyboard scrolling
                    if event.key == pygame.K_UP:
                        self.target_scroll = max(0, self.target_scroll - 100)
                        print(f"⬆️ UP arrow: target_scroll = {self.target_scroll}")
                    elif event.key == pygame.K_DOWN:
                        self.target_scroll = min(self.max_scroll, self.target_scroll + 100)
                        print(f"⬇️ DOWN arrow: target_scroll = {self.target_scroll}")
                        if self.target_scroll > 0:
                            self.start_camera_receiver_thread()
                
                # Mouse wheel scrolling
                elif event.type == pygame.MOUSEWHEEL:
                    scroll_amount = event.y * 50  # Scroll sensitivity
                    self.target_scroll = max(0, min(self.max_scroll, self.target_scroll - scroll_amount))
                    print(f"🖱️ Mouse wheel: target_scroll = {self.target_scroll}")
                    if self.target_scroll > 0:
                        self.start_camera_receiver_thread()
                
                # Scrollbar dragging and button clicks
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    scrollbar_rect = self.get_scrollbar_rect()
                    if scrollbar_rect.collidepoint(event.pos):
                        self.scrollbar_dragging = True
                        self.scrollbar_drag_start_y = event.pos[1] - scrollbar_rect.y
                    # Handle scroll button click (only on page 1)
                    elif self.scroll_y < 100:
                        bounce_offset_rect = self.scroll_button_rect.move(0, int(self.scroll_button_bounce))
                        if bounce_offset_rect.collidepoint(event.pos):
                            print("📸 Scroll button clicked - Going to Sat-Booth...")
                            self.target_scroll = self.max_scroll
                            self.start_camera_receiver_thread()
                    # Handle mic button click (only on page 1)
                    if self.scroll_y < self.screen_height / 2 and self.mic_button_rect.collidepoint(event.pos):
                        # Delegate to the centralized mic click handler which
                        # toggles between start/stop based on current state.
                        self.handle_mic_button_click(event)
                    # Handle camera launch button click (only on page 2)
                    elif self.scroll_y > self.screen_height / 2 and hasattr(self, 'camera_launch_btn'):
                        # Adjust click position for scroll
                        adjusted_y = event.pos[1] + self.scroll_y - self.screen_height
                        adjusted_pos = (event.pos[0], adjusted_y)
                        if self.camera_launch_btn.collidepoint(adjusted_pos):
                            print("🚀 Launching Camera Service Photo Booth...")
                            self.launch_camera_service()
                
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
            
            self.update_animations(dt)
            
            # Smooth scroll interpolation
            if abs(self.target_scroll - self.scroll_y) > 0.5:
                self.scroll_y += (self.target_scroll - self.scroll_y) * self.scroll_speed
            else:
                self.scroll_y = self.target_scroll
            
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
            
            # Draw loading overlay if camera service is launching
            if self.show_loading_overlay:
                self.draw_loading_overlay()
                # Hide overlay after duration
                if time.time() - self.loading_start_time > self.loading_duration:
                    self.show_loading_overlay = False
            
            pygame.display.flip()

        self.cleanup()

    def cleanup(self):
        """Clean up UI resources (Unchanged)"""
        try:
            pygame.quit()
        except: pass
        print("KAIRA UI shut down.")