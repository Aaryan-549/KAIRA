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

        # Try fullscreen by default (safe fallback to 1280x720)
        try:
            info = pygame.display.Info()
            self.screen = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN)
        except Exception:
            self.screen = pygame.display.set_mode((1280, 720))

        # Auto-start camera services
        self.camera_services_started = False
        self.demo_process = None  # Track the photo booth process
        self.start_camera_services()
        # Don't pre-warm demo - only pre-warm camera services
        
        # Screen setup (if not set above)
        if not hasattr(self, 'screen'):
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

        # --- Add a microphone button (top right corner) ---
        self.mic_button_rect = pygame.Rect(self.screen_width - 200, 20, 180, 60)
        self.mic_button_color = (0, 208, 255)  # Bright blue
        self.mic_button_active_color = (255, 50, 50)  # Red when active
        self.mic_button_font = pygame.font.SysFont("Arial", 18, bold=True)
        self.mic_button_text_talk = "Talk to Kaira"
        self.mic_button_text_stop = "Stop Kaira"

        # --- Scrollable content with visible scrollbar ---
        # Two-page layout: KAIRA dashboard (page 1) + Camera service (page 2)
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
        # Overlay message when launching external services (e.g., photo booth)
        self.overlay_message = None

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
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0, # Explicitly hide console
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
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0, # Explicitly hide console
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
        """Launch the camera service photo booth when icon is clicked"""
        import subprocess
        import sys
        import os
        import socket
        # If demo is already running, bring its window to front instead of launching a new one
        try:
            if getattr(self, 'demo_process', None) is not None and self.demo_process.poll() is None:
                print("Photo booth already running - bringing window to front")
                try:
                    self._bring_demo_to_front(self.demo_process.pid)
                except Exception as e:
                    print(f"⚠️  Could not bring demo to front: {e}")
                # briefly show overlay
                self.overlay_message = "Opening SAT-PHOTO-BOOTH..."
                def _clear():
                    time.sleep(0.5)
                    self.overlay_message = None
                threading.Thread(target=_clear, daemon=True).start()
                return
        except Exception:
            pass
        def _launch_thread():
            try:
                # Ensure camera services are started
                self.start_camera_services()

                # Show overlay message while launching
                self.overlay_message = "Opening SAT-PHOTO-BOOTH..."

                # Wait for ZMQ port 5555 to be ready
                for _ in range(40):  # ~20 seconds max
                    try:
                        with socket.create_connection(("127.0.0.1", 5555), timeout=0.5):
                            break
                    except Exception:
                        time.sleep(0.5)

                # Launch demo
                kaira_dir = os.path.dirname(__file__)
                venv_python = os.path.join(kaira_dir, '.venv', 'Scripts', 'python.exe')
                python_exec = venv_python if os.path.exists(venv_python) else sys.executable
                
                camera_service_dir = os.path.join(kaira_dir, 'camera_service')
                
                # Prefer pythonw.exe to avoid creating a visible console window on Windows
                venv_pythonw = os.path.join(kaira_dir, '.venv', 'Scripts', 'pythonw.exe')
                if os.path.exists(venv_pythonw):
                    python_exec = venv_pythonw

                self.demo_process = subprocess.Popen(
                    [python_exec, 'demo.py'],
                    cwd=camera_service_dir,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0 # Ensure no console
                )
                print("✅ Photo booth launched")

            except Exception as e:
                print(f"❌ Error launching demo: {e}")
            finally:
                # Clear overlay after a short delay
                time.sleep(0.5)
                self.overlay_message = None

        t = threading.Thread(target=_launch_thread, daemon=True)
        t.start()

    def _bring_demo_to_front(self, pid: int) -> bool:
        """Bring the window of the given process id to the foreground (Windows only)."""
        try:
            if os.name != 'nt':
                print("Bring-to-front only implemented on Windows")
                return False
            import ctypes
            import ctypes.wintypes as wintypes

            user32 = ctypes.windll.user32

            EnumWindows = user32.EnumWindows
            EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            hwnds = []

            @EnumWindowsProc
            def _enum(hwnd, lParam):
                pid_buf = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_buf))
                if pid_buf.value == pid and user32.IsWindowVisible(hwnd):
                    hwnds.append(hwnd)
                    return False  # stop enumeration once found
                return True

            EnumWindows(_enum, 0)

            if not hwnds:
                print(f"No window found for pid {pid}")
                return False

            hwnd = hwnds[0]
            SW_RESTORE = 9
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            print(f"Brought demo window (pid={pid}) to front")
            return True
        except Exception as e:
            print(f"⚠️  Error bringing window to front: {e}")
            return False
    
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
        """Clean up UI resources (Unchanged)"""
        try:
            pygame.quit()
        except: pass
        print("KAIRA UI shut down.")