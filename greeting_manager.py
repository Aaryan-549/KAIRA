"""
Greeting Manager for KAIRA
Generates and manages personalized greetings for VIP visitors
"""

import os
import json
from pathlib import Path
import pygame
import time
import asyncio
import edge_tts
import pyttsx3

# VIP person information with their roles
VIP_INFO = {
    "GautamThapar": {
        "name": "Gautam Thapar",
        "title": "Mr.",
        "position": "President, Thapar Institute of Engineering & Technology",
        "role_description": "Member of the Founding Thapar Family and our esteemed President",
        "greeting": """Good evening, Mr. Gautam Thapar! It's an honor to meet you. 
        You are the President of Thapar Institute of Engineering & Technology and a member of the founding Thapar family. 
        Your visionary leadership continues the legacy established by Karam Chand Thapar in 1956. 
        
        Welcome to Saturnalia 2025, our annual cultural and technical festival! 
        This year, we have an incredible lineup of events from November 13th to 16th. 
        
        We have the vibrant Street Fest on November 13th transforming our campus into a colorful celebration. 
        Experience zones at Experivista from November 14th to 16th featuring brands and interactive games. 
        Don't miss our electrifying Artist Nights featuring Shalmali Kholgade on November 15th and Javed Ali on November 16th. 
        
        We also have technical competitions like SatHack, our overnight hackathon, Robo Wars with custom robots battling for dominance, 
        and cultural events like Battle of Bands, Fashion Show SatWalk, and dance competitions. 
        
        I'm here to answer any questions about the institute or guide you through Saturnalia events. 
        How may I assist you today?"""
    },
    
    "Gurbinder Singh": {
        "name": "Gurbinder Singh",
        "title": "Dr.",
        "position": "Distinguished Faculty Member",
        "role_description": "Esteemed Faculty Member at Thapar Institute",
        "greeting": """Good evening, Dr. Gurbinder Singh! It's wonderful to see you. 
        You are a distinguished faculty member at Thapar Institute of Engineering & Technology. 
        Your contributions to academic excellence are truly valued.
        
        Welcome to Saturnalia 2025! From November 13th to 16th, our campus comes alive with incredible events. 
        
        We have Street Fest on November 13th, an immersive Experivista experience zone from 14th to 16th, 
        and spectacular Artist Nights featuring renowned singers Shalmali Kholgade and Javed Ali. 
        
        For the technically inclined, we have SatHack overnight hackathon, Kaggle Wars for machine learning enthusiasts, 
        Robo Wars, and drone racing competitions. 
        
        Cultural events include Battle of Bands at Aether, the legendary SatWalk fashion show, 
        Parliamentary Debates, and various dance and music competitions. 
        
        I'm KAIRA, your AI assistant. I'm here to help with any questions about the institute or our Saturnalia events. 
        What would you like to know?"""
    },
    
    "Meenakshi Rana": {
        "name": "Meenakshi Rana",
        "title": "Dr.",
        "position": "Dean of Student Affairs",
        "role_description": "Dean of Student Affairs",
        "greeting": """Good evening, Dr. Meenakshi Rana! What a pleasure to meet you. 
        You are the Dean of Student Affairs at Thapar Institute of Engineering & Technology, 
        responsible for student welfare, disciplinary matters, and extracurricular activities. 
        Your dedication to student development is truly inspiring.
        
        Welcome to Saturnalia 2025, our premier student-organized festival! 
        Running from November 13th to 16th, this year's edition showcases the incredible talent and energy of our student community.
        
        Highlights include the Street Fest on November 13th transforming our H to K road into a vibrant celebration. 
        Experivista from 14th to 16th brings immersive brand experiences and interactive games. 
        Our Artist Nights feature Shalmali Kholgade on November 15th and Javed Ali on November 16th.
        
        Students are competing in diverse events: technical challenges like SatHack hackathon and Robo Wars, 
        business competitions like Perplexed and Emporia, and cultural showcases including Battle of Bands, 
        SatWalk fashion show, Parliamentary Debates, and numerous dance and music competitions.
        
        I'm KAIRA, and I'm here to assist you with any information about the institute or our events. 
        How can I help you today?"""
    },
    
    "Shruti Sharma": {
        "name": "Shruti Sharma",
        "title": "Dr.",
        "position": "Dean of Academic Affairs",
        "role_description": "Dean of Academic Affairs",
        "greeting": """Good evening, Dr. Shruti Sharma! It's an honor to meet you. 
        You are the Dean of Academic Affairs at Thapar Institute of Engineering & Technology, 
        overseeing academic policy, curriculum development, and examination systems. 
        Your leadership in maintaining our academic excellence is greatly appreciated.
        
        Welcome to Saturnalia 2025! This annual festival, running from November 13th to 16th, 
        beautifully demonstrates how our students balance academic rigor with creative expression.
        
        The festival features Street Fest on November 13th, Experivista experience zones from 14th to 16th, 
        and spectacular performances by Shalmali Kholgade on November 15th and Javed Ali on November 16th.
        
        Students showcase their technical skills through SatHack overnight hackathon, Kaggle Wars machine learning competition, 
        Robo Wars, and drone racing. Business acumen is tested in Perplexed, Emporia, and Portfolio Wars competitions.
        
        Cultural events include the iconic Battle of Bands at Aether, SatWalk fashion show in its 50th edition, 
        Parliamentary Debates, West Waltz dance battles, and numerous artistic competitions.
        
        I'm KAIRA, your AI assistant for the institute. I'm here to answer questions about academics, 
        events, or anything else you'd like to know. How may I assist you?"""
    },
    
    "Ajay Batish": {
        "name": "Ajay Batish",
        "title": "Dr.",
        "position": "Deputy Director & Dean of Partnerships and Accreditations",
        "role_description": "Deputy Director and Dean of Partnerships and Accreditations",
        "greeting": """Good evening, Dr. Ajay Batish! It's truly an honor to meet you. 
        You are the Deputy Director and Dean of Partnerships and Accreditations at Thapar Institute of Engineering & Technology. 
        Your instrumental role in securing the NVIDIA partnership and achieving NAAC A++ accreditation 
        has elevated our institute to new heights.
        
        Welcome to Saturnalia 2025, running from November 13th to 16th! 
        This festival exemplifies the innovation and excellence that our partnerships foster.
        
        The festival kicks off with Street Fest on November 13th, followed by Experivista experience zones from 14th to 16th. 
        We have spectacular Artist Nights with Shalmali Kholgade on November 15th and Javed Ali on November 16th.
        
        Technical excellence shines through SatHack overnight hackathon, Kaggle Wars for AI and machine learning, 
        Robo Wars showcasing engineering prowess, and drone racing competitions.
        
        Business events like Perplexed use AI agents for problem-solving, while Emporia simulates startup ecosystems. 
        Cultural highlights include Battle of Bands, the legendary SatWalk fashion show celebrating its 50th edition, 
        and diverse dance, music, and theatrical competitions.
        
        I'm KAIRA, and I'm programmed to assist with information about the institute, our partnerships, 
        accreditations, or any Saturnalia events. How can I help you today?"""
    }
}


class GreetingManager:
    """Manages personalized greetings for VIP visitors"""
    
    def __init__(self, audio_dir="greeting_audios", tts_engine="pyttsx3"):
        """
        Initialize the greeting manager
        
        Args:
            audio_dir: Directory to store generated audio files
            tts_engine: TTS engine to use ("pyttsx3", "edge", "gtts")
        """
        self.audio_dir = Path(audio_dir)
        self.audio_dir.mkdir(exist_ok=True)
        self.tts_engine = tts_engine
        
        # Track who has been greeted this session
        self.greeted_visitors = set()
        
        # Initialize pygame mixer for audio playback
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        
        print(f"✅ Greeting Manager initialized")
        print(f"📁 Audio directory: {self.audio_dir.absolute()}")
        print(f"🎙️ TTS Engine: {tts_engine}")
    
    def get_audio_path(self, person_name):
        """Get the audio file path for a person"""
        # Normalize name (remove spaces for filename)
        safe_name = person_name.replace(" ", "_")
        return self.audio_dir / f"greeting_{safe_name}.mp3"
    
    def generate_greeting_audio(self, person_name, force_regenerate=False):
        """
        Generate greeting audio for a person using selected TTS engine
        
        Args:
            person_name: Name of the person (must match VIP_INFO keys)
            force_regenerate: If True, regenerate even if audio exists
            
        Returns:
            Path to the generated audio file
        """
        if person_name not in VIP_INFO:
            print(f"⚠️  No VIP info found for: {person_name}")
            return None
        
        audio_path = self.get_audio_path(person_name)
        
        # Check if audio already exists
        if audio_path.exists() and not force_regenerate:
            print(f"✅ Audio already exists: {audio_path}")
            return audio_path
        
        try:
            print(f"🎙️ Generating greeting audio for {person_name}...")
            
            vip_info = VIP_INFO[person_name]
            greeting_text = vip_info["greeting"]
            
            # Generate based on selected engine
            if self.tts_engine == "pyttsx3":
                self._generate_pyttsx3(greeting_text, str(audio_path))
            elif self.tts_engine == "edge":
                asyncio.run(self._generate_edge_tts(greeting_text, str(audio_path)))
            else:
                print(f"❌ Unknown TTS engine: {self.tts_engine}")
                return None
            
            print(f"✅ Generated: {audio_path}")
            return audio_path
            
        except Exception as e:
            print(f"❌ Error generating audio for {person_name}: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _generate_pyttsx3(self, text, output_path):
        """Generate audio using pyttsx3 (offline, fast, Windows SAPI)"""
        engine = pyttsx3.init()
        
        # Get available voices
        voices = engine.getProperty('voices')
        
        # Try to find a female voice (usually index 1 on Windows)
        if len(voices) > 1:
            engine.setProperty('voice', voices[1].id)  # Female voice
        
        # Set speed (default 200, we use 220 for faster/energetic)
        engine.setProperty('rate', 220)
        
        # Set volume (0.0 to 1.0)
        engine.setProperty('volume', 1.0)
        
        # Save to file
        engine.save_to_file(text, output_path)
        engine.runAndWait()
    
    async def _generate_edge_tts(self, text, output_path):
        """Async helper to generate Edge TTS audio (online, high quality)"""
        # Voice options:
        # en-US-AriaNeural - Friendly, expressive female
        # en-US-JennyNeural - Professional, warm female
        # en-US-GuyNeural - Professional male
        # en-IN-NeerjaNeural - Indian English female
        
        voice = "en-US-AriaNeural"
        rate = "+15%"  # 15% faster for energy
        pitch = "+5Hz"  # Slightly higher pitch for enthusiasm
        
        communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
        await communicate.save(output_path)
    
    def generate_all_greetings(self, force_regenerate=False):
        """Generate greeting audios for all VIPs"""
        print("\n" + "=" * 60)
        print("🎙️ GENERATING PERSONALIZED GREETINGS")
        print("=" * 60)
        
        generated = []
        failed = []
        
        for person_name in VIP_INFO.keys():
            audio_path = self.generate_greeting_audio(person_name, force_regenerate)
            if audio_path:
                generated.append(person_name)
            else:
                failed.append(person_name)
        
        print("\n" + "=" * 60)
        print(f"✅ Generated {len(generated)} greetings")
        if failed:
            print(f"❌ Failed: {', '.join(failed)}")
        print("=" * 60)
        
        return generated, failed
    
    def play_greeting(self, person_name, block=True):
        """
        Play greeting audio for a person
        
        Args:
            person_name: Name of the person
            block: If True, wait for audio to finish playing
            
        Returns:
            True if played successfully, False otherwise
        """
        if person_name not in VIP_INFO:
            print(f"⚠️  Unknown person: {person_name}")
            return False
        
        audio_path = self.get_audio_path(person_name)
        
        if not audio_path.exists():
            print(f"⚠️  Audio not found, generating: {person_name}")
            audio_path = self.generate_greeting_audio(person_name)
            if not audio_path:
                return False
        
        try:
            print(f"🔊 Playing greeting for: {person_name}")
            
            # Load and play audio
            pygame.mixer.music.load(str(audio_path))
            pygame.mixer.music.play()
            
            if block:
                # Wait for audio to finish
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
            
            return True
            
        except Exception as e:
            print(f"❌ Error playing audio: {e}")
            return False
    
    def should_greet(self, person_name):
        """
        Check if person should be greeted (first time this session)
        
        Args:
            person_name: Name of the person
            
        Returns:
            True if should greet, False if already greeted
        """
        if person_name in self.greeted_visitors:
            return False
        return True
    
    def mark_greeted(self, person_name):
        """Mark person as greeted this session"""
        self.greeted_visitors.add(person_name)
        print(f"✅ Marked {person_name} as greeted")
    
    def greet_if_needed(self, person_name, block=True):
        """
        Greet person if not already greeted this session
        
        Args:
            person_name: Name of the person
            block: If True, wait for audio to finish
            
        Returns:
            True if greeting was played, False otherwise
        """
        if not self.should_greet(person_name):
            print(f"ℹ️  {person_name} already greeted this session")
            return False
        
        success = self.play_greeting(person_name, block)
        if success:
            self.mark_greeted(person_name)
        
        return success
    
    def reset_session(self):
        """Reset greeted visitors for new session"""
        self.greeted_visitors.clear()
        print("🔄 Reset greeting session")
    
    def get_vip_info(self, person_name):
        """Get VIP information dictionary"""
        return VIP_INFO.get(person_name, None)
    
    def list_vips(self):
        """List all configured VIPs"""
        print("\n" + "=" * 60)
        print("👥 CONFIGURED VIPs")
        print("=" * 60)
        for name, info in VIP_INFO.items():
            print(f"• {info['title']} {info['name']}")
            print(f"  {info['position']}")
            print()
        print("=" * 60)


# CLI for testing
if __name__ == "__main__":
    import sys
    
    # Check for TTS engine option
    tts_engine = "pyttsx3"  # Default
    if "--engine" in sys.argv:
        idx = sys.argv.index("--engine")
        if idx + 1 < len(sys.argv):
            tts_engine = sys.argv[idx + 1]
            sys.argv.pop(idx)  # Remove --engine
            sys.argv.pop(idx)  # Remove engine name
    
    manager = GreetingManager(tts_engine=tts_engine)
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "generate":
            # Generate all greetings
            manager.generate_all_greetings(force_regenerate=True)
        
        elif command == "play" and len(sys.argv) > 2:
            # Play specific greeting
            person_name = " ".join(sys.argv[2:])
            manager.play_greeting(person_name, block=True)
        
        elif command == "list":
            # List all VIPs
            manager.list_vips()
        
        elif command == "compare":
            # Generate with all engines for comparison
            print("\n" + "=" * 60)
            print("🎙️ GENERATING WITH ALL TTS ENGINES FOR COMPARISON")
            print("=" * 60)
            
            engines = ["pyttsx3", "edge"]
            for engine in engines:
                print(f"\n--- Using {engine.upper()} ---")
                mgr = GreetingManager(audio_dir=f"greeting_audios_{engine}", tts_engine=engine)
                mgr.generate_greeting_audio("Meenakshi Rana", force_regenerate=True)
        
        else:
            print("Usage:")
            print("  python greeting_manager.py generate [--engine pyttsx3|edge]")
            print("  python greeting_manager.py play <name>")
            print("  python greeting_manager.py list")
            print("  python greeting_manager.py compare              # Compare TTS engines")
            print("\nTTS Engines:")
            print("  pyttsx3 - Offline, fast, Windows SAPI (default)")
            print("  edge    - Online, high quality Microsoft Neural Voice")
    else:
        # Default: generate all and show list
        manager.list_vips()
        print("\nGenerating all greetings...")
        manager.generate_all_greetings()
