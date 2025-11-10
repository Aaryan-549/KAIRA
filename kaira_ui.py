import pygame
import numpy as np
import threading
import time
import math
import cv2
from kaira_core import KAIRACore 
# Camera service integration (lightweight live-preview)
from camera_service import demo as cam_demo

class KAIRAUI:
    def __init__(self, core: KAIRACore):
        self.core = core
        pygame.init()
        
        # Screen setup
        self.screen = pygame.display.set_mode((1280, 720))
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

        # --- Add a microphone button ---
        self.mic_button_rect = pygame.Rect(self.screen_width - 150, self.screen_height - 150, 100, 50)
        self.mic_button_color = (0, 208, 255)  # Bright blue
        self.mic_button_text = pygame.font.SysFont("Arial", 20).render("Mic", True, (255, 255, 255))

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
        
        # Mic button
        pygame.draw.rect(surface, self.mic_button_color, self.mic_button_rect, border_radius=10)
        text_rect = self.mic_button_text.get_rect(center=self.mic_button_rect.center)
        surface.blit(self.mic_button_text, text_rect)
        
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
        # Dark gradient background
        surface.fill((15, 20, 30))
        
        # Title
        title_font = pygame.font.SysFont("Arial", 48, bold=True)
        title = title_font.render("📷 CAMERA SERVICE", True, (100, 180, 255))
        surface.blit(title, (self.screen_width // 2 - title.get_width() // 2, 100))
        
        # Description
        desc_font = pygame.font.SysFont("Arial", 24)
        desc = desc_font.render("Photo Booth with Countdown, Signature & QR Code", True, (150, 150, 150))
        surface.blit(desc, (self.screen_width // 2 - desc.get_width() // 2, 170))
        
        # Launch button
        btn_w, btn_h = 400, 80
        btn_x = (self.screen_width - btn_w) // 2
        btn_y = self.screen_height // 2 - 40
        btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        
        mouse_pos = pygame.mouse.get_pos()
        # Adjust mouse pos for scroll offset
        adjusted_mouse_y = mouse_pos[1] + self.scroll_y
        hover = btn_rect.collidepoint(mouse_pos[0], adjusted_mouse_y - self.screen_height)
        
        # Draw button with gradient
        if hover:
            btn_color_top = (70, 140, 255)
            btn_color_bottom = (50, 100, 200)
        else:
            btn_color_top = (50, 120, 220)
            btn_color_bottom = (30, 80, 160)
        
        # Gradient fill
        for y in range(btn_h):
            ratio = y / btn_h
            r = int(btn_color_bottom[0] * ratio + btn_color_top[0] * (1 - ratio))
            g = int(btn_color_bottom[1] * ratio + btn_color_top[1] * (1 - ratio))
            b = int(btn_color_bottom[2] * ratio + btn_color_top[2] * (1 - ratio))
            pygame.draw.line(surface, (r, g, b), (btn_x, btn_y + y), (btn_x + btn_w, btn_y + y))
        
        # Button border
        pygame.draw.rect(surface, (100, 180, 255), btn_rect, 3, border_radius=15)
        
        # Button text
        btn_font = pygame.font.SysFont("Arial", 36, bold=True)
        btn_text = btn_font.render("LAUNCH PHOTO BOOTH", True, (255, 255, 255))
        surface.blit(btn_text, (btn_x + btn_w // 2 - btn_text.get_width() // 2, btn_y + btn_h // 2 - btn_text.get_height() // 2))
        
        # Store button rect for click detection (in screen coordinates when page 2 is visible)
        self.camera_launch_btn = btn_rect
        
        # Instructions
        inst_font = pygame.font.SysFont("Arial", 20)
        instructions = [
            "✓ Automatic countdown timer",
            "✓ Custom photo frame overlay",
            "✓ Digital signature capture",
            "✓ QR code generation",
        ]
        y_offset = btn_y + btn_h + 60
        for inst in instructions:
            inst_surf = inst_font.render(inst, True, (120, 200, 120))
            surface.blit(inst_surf, (self.screen_width // 2 - inst_surf.get_width() // 2, y_offset))
            y_offset += 35
        
        # Note at bottom
        note_font = pygame.font.SysFont("Arial", 18, italic=True)
        note = note_font.render("Note: Ensure camera services are running (launch_camera_services.py)", True, (100, 100, 100))
        surface.blit(note, (self.screen_width // 2 - note.get_width() // 2, self.screen_height - 50))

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
    
    def launch_camera_service(self):
        """Launch the camera service photo booth in a separate process"""
        import subprocess
        import sys
        import os
        
        try:
            # Get the path to camera_service/demo.py
            demo_path = os.path.join(os.path.dirname(__file__), 'camera_service', 'demo.py')
            
            # Launch in separate process (non-blocking)
            subprocess.Popen([sys.executable, demo_path], 
                           creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == 'nt' else 0)
            
            print("✅ Camera service launched successfully!")
            print("📸 Photo booth should open in a new window")
            
        except Exception as e:
            print(f"❌ Error launching camera service: {e}")
            print("Make sure camera services are running (launch_camera_services.py)")
    
    def handle_mic_button_click(self, event):
        """Handle click events for the microphone button."""
        if event.type == pygame.MOUSEBUTTONDOWN and self.mic_button_rect.collidepoint(event.pos):
            print("Microphone button clicked!")
            self.core.start_recording()

    def run(self):
        """Main UI application loop (MODIFIED)"""
        
        # --- NEW: Updated print instructions ---
        print("=" * 70)
        print("🤖 KAIRA - AI Assistant with Camera Service")
        print("=" * 70)
        print("\n🎮 CONTROLS:")
        print("  SPACEBAR → Talk to KAIRA")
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
                        self.core.start_recording()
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
            
            pygame.display.flip()

        self.cleanup()

    def cleanup(self):
        """Clean up UI resources (Unchanged)"""
        try:
            pygame.quit()
        except: pass
        print("KAIRA UI shut down.")