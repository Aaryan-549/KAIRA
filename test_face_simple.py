import pygame
import sys
import os

def test_basic_setup():
    """Test basic pygame setup"""
    print("Testing basic KAIRA face setup...")
    
    try:
        # Initialize pygame
        pygame.init()
        print("✓ Pygame initialized successfully")
        
        # Create screen
        screen = pygame.display.set_mode((800, 600))
        pygame.display.set_caption("KAIRA Test")
        print("✓ Display created successfully")
        
        # Create basic assets folder
        os.makedirs("assets", exist_ok=True)
        print("✓ Assets folder created")
        
        # Test font loading
        try:
            font = pygame.font.Font(None, 36)
            print("✓ Font loaded successfully")
        except:
            font = pygame.font.SysFont('Arial', 36)
            print("✓ System font loaded as fallback")
        
        # Test basic drawing
        clock = pygame.time.Clock()
        running = True
        frame_count = 0
        
        print("\n" + "="*50)
        print("KAIRA Test Window - Close window or press ESC to exit")
        print("="*50)
        
        while running and frame_count < 300:  # Run for 5 seconds max
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        print("Space key pressed - this would start recording")
            
            # Clear screen
            screen.fill((177, 170, 255))  # Light purple background
            
            # Draw simple face
            # Eyes
            pygame.draw.circle(screen, (255, 255, 255), (300, 200), 40)
            pygame.draw.circle(screen, (255, 255, 255), (500, 200), 40)
            pygame.draw.circle(screen, (0, 0, 0), (300, 200), 30)
            pygame.draw.circle(screen, (0, 0, 0), (500, 200), 30)
            pygame.draw.circle(screen, (255, 255, 255), (295, 195), 8)
            pygame.draw.circle(screen, (255, 255, 255), (495, 195), 8)
            
            # Mouth (changes based on frame)
            mouth_width = 60 + (frame_count % 30)
            mouth_height = 20 + (frame_count % 15)
            mouth_rect = pygame.Rect(400 - mouth_width//2, 350, mouth_width, mouth_height)
            pygame.draw.ellipse(screen, (120, 112, 182), mouth_rect)
            pygame.draw.ellipse(screen, (0, 0, 0), mouth_rect, 3)
            
            # Text
            title_text = font.render("KAIRA TEST", True, (255, 255, 255))
            screen.blit(title_text, (50, 50))
            
            status_text = font.render(f"Frame: {frame_count}", True, (255, 255, 255))
            screen.blit(status_text, (50, 100))
            
            controls_text = font.render("ESC: Exit | SPACE: Test", True, (255, 255, 255))
            screen.blit(controls_text, (50, 500))
            
            # Update display
            pygame.display.flip()
            clock.tick(60)
            frame_count += 1
        
        print("✓ Basic animation test completed")
        
    except Exception as e:
        print(f"✗ Error in basic setup: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        pygame.quit()
    
    return True

def test_service_connections():
    """Test connections to KAIRA services"""
    print("\nTesting service connections...")
    
    try:
        import requests
        
        services = {
            "STT": "http://localhost:8001",
            "TTS": "http://localhost:8002",
            "LLM": "http://localhost:8003"
        }
        
        for name, url in services.items():
            try:
                response = requests.get(f"{url}/health", timeout=2)
                if response.status_code == 200:
                    print(f"✓ {name} service is responding")
                else:
                    print(f"✗ {name} service returned status {response.status_code}")
            except Exception as e:
                print(f"✗ {name} service connection failed: {e}")
    
    except ImportError:
        print("✗ Requests library not available for service testing")

def test_audio():
    """Test audio capabilities"""
    print("\nTesting audio capabilities...")
    
    try:
        import pyaudio
        audio = pyaudio.PyAudio()
        
        # Check input devices
        input_devices = []
        for i in range(audio.get_device_count()):
            device_info = audio.get_device_info_by_index(i)
            if device_info['maxInputChannels'] > 0:
                input_devices.append(device_info['name'])
        
        if input_devices:
            print(f"✓ Found {len(input_devices)} audio input device(s)")
            print(f"  Default: {input_devices[0] if input_devices else 'None'}")
        else:
            print("✗ No audio input devices found")
        
        audio.terminate()
        
    except ImportError:
        print("✗ PyAudio not available for audio testing")
    except Exception as e:
        print(f"✗ Audio test failed: {e}")

def main():
    print("KAIRA Face Application Test")
    print("="*30)
    
    # Run tests
    if test_basic_setup():
        print("✓ Basic pygame test passed")
    else:
        print("✗ Basic pygame test failed")
        return
    
    test_service_connections()
    test_audio()
    
    print("\n" + "="*30)
    print("Test completed. If all tests passed, try running:")
    print("python speaking_face.py")
    
    print("\nIf speaking_face.py still doesn't work, run it with debug:")
    print("python -c \"import speaking_face; speaking_face.main()\"")

if __name__ == "__main__":
    main()
