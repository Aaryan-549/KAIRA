"""
Generate VIP Greeting Audios using Gemini Live API
Based on temp_voice.py - uses Gemini's natural voice synthesis
"""

import asyncio
import logging
import os
import wave
from pathlib import Path
from dotenv import load_dotenv
from google import genai
import sys
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VIP_Greeting_Generator")

load_dotenv()
API_KEY = os.getenv("GENAI_API_KEY")
USE_GENAI = True
client: Optional[genai.Client] = None
model = "gemini-2.0-flash-live-001"

if not API_KEY:
    print("WARN: Missing GENAI_API_KEY in environment. Falling back to text-output only.")
    USE_GENAI = False
else:
    client = genai.Client(api_key=API_KEY)

# Audio parameters from Gemini Live API
SAMPLE_RATE = 24000  # 24kHz
SAMPLE_WIDTH = 2     # 16-bit (2 bytes)
CHANNELS = 1         # Mono 

# Output directory
OUTPUT_DIR = Path("greeting_audios")
OUTPUT_DIR.mkdir(exist_ok=True)

# VIP Greetings
VIP_GREETINGS = {
    "GautamThapar": """Good evening, Mr. Gautam Thapar! It's an honor to meet you. 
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
        How may I assist you today?""",
    
    "Gurbinder_Singh": """Good evening, Dr. Gurbinder Singh! It's wonderful to see you. 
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
        What would you like to know?""",
    
    "Meenakshi_Rana": """Good evening, Meenakshi Rana ma'am. Thank you for inaugurating SATHACK. As we celebrate 50 glorious years of Saturnalia — a legacy of innovation and excellence — we proudly mark the commencement of SATHACK, where brilliant minds unite to shape the future. Let the hacking begin!""",
    
    "Shruti_Sharma": """Good evening, Dr. Shruti Sharma! It's an honor to meet you. 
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
        events, or anything else you'd like to know. How may I assist you?""",
    
    "Ajay_Batish": """Good evening, Ajay Batish sir. It's nice to meet you. Today, we proudly commence the 50th edition of Saturnalia — Thapar's annual cultural and technical fest. Five decades of innovation, creativity, and celebration have brought us here, and the legacy continues to shine brighter than ever!""",
    
    "RR_Vederah": """Good evening, Mr. R. R. Vederah sir! It is a great honor to welcome you to Saturnalia 2025. 
        You are the Chairman of the Board of Governors at Thapar Institute of Engineering & Technology, 
        Welcome to the 50th edition of Saturnalia! This golden jubilee celebration runs from November 13th to 16th, 
        marking five decades of innovation, creativity, and student excellence. 
        
        This year's festival is truly special. We have the vibrant Street Fest on November 13th, 
        immersive Experivista experience zones from 14th to 16th, and spectacular Artist Nights featuring 
        renowned playback singers Shalmali Kholgade on November 15th and Javed Ali on November 16th.
        This celebration embodies everything Thapar stands for — innovation meeting tradition, 
        technical excellence paired with creative expression, and students pushing boundaries in every field.
        
        I'm KAIRA, your AI assistant. I'm here to answer any questions about the institute, 
        our Saturnalia events, or guide you through the campus. """
,
    # --- SATHACK specific greetings ---
    "Sathack_Welcome": """Hello and welcome everyone to SATHACK — the heart of innovation at Saturnalia! 
        We're thrilled to have brilliant students, mentors, and industry partners gathered for this overnight hackathon. 
        Collaborate hard, build fast, and remember: this is a place to learn, experiment, and surprise yourself. 
        Use the resources around you, ask for help from mentors, and enjoy the community energy. 
        On behalf of Thapar Institute, welcome to SATHACK — let the hacking begin!""",

    "Meenakshi_Rana_Sathack": """Good evening, Meenakshi Rana ma'am. KAIRA here — I recognize you. 
        Thank you for inaugurating SATHACK. Your presence inspires the participants to push boundaries. 
        As always, you know the deal: encourage mentorship, celebrate clever solutions, and cheer on every team. 
        We're grateful for your support — now let the hackathon commence!""",

    "RR_Vederah_Sathack": """Good evening, Mr. R. R. Vederah. Welcome to SATHACK at Saturnalia. 
        As Chairman of the Board of Governors, your encouragement helps foster industry-academia partnerships and student innovation. 
        We invite you to witness the creativity on display — disruptive ideas, rapid prototypes, and collaborative spirit. 
        Thank you for supporting initiatives like SATHACK that prepare students for the future.""",

    "Padmakumar_Nair_Sathack": """Good evening, Professor Padmakumar Nair. Welcome to SATHACK. 
        Your academic guidance has shaped many student projects; we hope you enjoy seeing students apply classroom learning to real problems. 
        Please enjoy the demonstrations and share your insights with our budding innovators.""",

    "Ajay_Batish_Sathack": """Good evening, Ajay Batish sir. Welcome to SATHACK. 
        As we kick off this intense, creative sprint, we thank you for your support of Saturnalia and its events. 
        Enjoy the energy, the builds, and the late-night problem-solving — it’s where ideas are born.""",

    "KAIRA_Intro": """Hello! I am KAIRA — your friendly AI assistant from Thapar Institute of Engineering & Technology. 
        I can help with event schedules, directions on campus, and answering questions about Saturnalia and SATHACK. 
        Ask me anything — from where the next workshop is to who's performing tonight. I'm here to help and make your experience smooth and fun.""",
    
    # --- Saturnalia Inauguration Greetings (Short, under 30 seconds) ---
    "Meenakshi_Rana_Inauguration": """Good evening everyone! It's an honor to have Meenakshi Rana ma'am inaugurating the 50th edition of Saturnalia. 
        Your presence marks the beginning of four incredible days of innovation, creativity, and celebration. Let Saturnalia begin!""",
    
    "Ajay_Batish_Inauguration": """Welcome Ajay Batish sir to Saturnalia 2025! 
        As we commence the 50th edition of Thapar's premier festival, we thank you for your support. 
        Let the celebration of talent, technology, and tradition begin!""",
    
    "RR_Vederah_Inauguration": """Good evening Mr. R. R. Vederah sir! 
        As Chairman of the Board of Governors, we're honored to have you inaugurate Saturnalia's golden jubilee. 
        Five decades of excellence start now. Let the festival begin!""",
    
    "Padmakumar_Nair_Inauguration": """Welcome Professor Padmakumar Nair to Saturnalia 2025! 
        Your academic leadership inspires us. Thank you for inaugurating this celebration of student innovation and creativity. 
        Let the festivities commence!""",
    
    "KAIRA_Crowd_Welcome": """Hello everyone! I'm KAIRA, your AI assistant for Saturnalia 2025! 
        Welcome to the 50th edition of Thapar's biggest festival. I'm here to help you navigate events, answer questions, 
        and make your experience unforgettable. From Street Fest to Artist Nights, from SatHack to SatWalk — let's make this golden jubilee amazing together!""",

    # --- Additional VIP: Love Babbar (YouTuber) ---
    "Love_Babbar": """Hello Love Babbar! Welcome to Saturnalia 2025 at Thapar Institute — we're delighted to have you. Your DS&A and interview-prep videos inspire thousands; I'm KAIRA and happy to help with schedules or record a quick shout-out. How can I assist?""",
}


async def generate_greeting(person_name, greeting_text):
    """Generate a single greeting audio file"""
    output_file = OUTPUT_DIR / f"greeting_{person_name}.wav"
    
    logger.info(f"Generating greeting for {person_name}...")
    
    # Voice options (can change):
    # "Puck" - Energetic, young male
    # "Charon" - Calm, mature male
    # "Kore" - Friendly female (default)
    # "Fenrir" - Deep, authoritative male
    # "Aoede" - Expressive, warm female
    
    config = {
        "response_modalities": ["AUDIO"],
        "system_instruction": "You are KAIRA, a helpful AI assistant. When the user provides text, speak it out loud exactly as written with enthusiasm and warmth. Do not add any extra words or conversation.",
        "speech_config": {
            "voice_config": {"prebuilt_voice_config": {"voice_name": "Aoede"}}  # Warm, expressive female
        },
    }
    
    chunk_counter = 0
    wf = None
    
    # If GENAI client is unavailable, write a text fallback file instead of audio
    if not USE_GENAI or client is None:
        txt_file = OUTPUT_DIR / f"greeting_{person_name}.txt"
        try:
            with open(txt_file, 'w', encoding='utf-8') as f:
                f.write(f"--- GREETING TEXT FOR {person_name} ---\n\n")
                f.write(greeting_text)
                f.write("\n\n[Note] GENAI API key not provided. Audio generation skipped.\n")
            logger.info(f"Wrote text fallback for {person_name}: {txt_file}")
            return True
        except Exception as e:
            logger.error(f"❌ Error writing fallback text for {person_name}: {e}")
            return False

    # Normal path: use Gemini Live to generate audio
    try:
        # Open wave file
        wf = wave.open(str(output_file), 'wb')
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(SAMPLE_WIDTH)
        wf.setframerate(SAMPLE_RATE)

        async with client.aio.live.connect(model=model, config=config) as session:
            # Send the greeting text with explicit instruction to read it all
            prompt = f"Please read this greeting aloud word for word:\n\n{greeting_text}"
            await session.send_client_content(
                turns={"role": "user", "parts": [{"text": prompt}]},
                turn_complete=True,
            )

            # Receive and save audio
            async for response in session.receive():
                if response.data is not None:
                    wf.writeframes(response.data)
                    chunk_counter += 1
                    if chunk_counter % 20 == 0:
                        print(f"  Received {chunk_counter} chunks...", end='\r')

        print()  # New line after progress

        if chunk_counter == 0:
            logger.warning(f"No audio received for {person_name}")
            return False
        else:
            logger.info(f"✅ Generated {person_name}: {output_file} ({chunk_counter} chunks)")
            return True

    except Exception as e:
        logger.error(f"❌ Error generating {person_name}: {e}")
        return False
    finally:
        try:
            if wf:
                wf.close()
        except Exception:
            pass


async def generate_all_greetings():
    """Generate all VIP greetings"""
    print("=" * 70)
    print("🎙️ GENERATING VIP GREETINGS WITH GEMINI VOICE")
    print("=" * 70)
    print(f"Voice: Aoede (Warm, expressive female)")
    print(f"Output: {OUTPUT_DIR.absolute()}")
    print()
    
    results = {}
    
    for person_name, greeting_text in VIP_GREETINGS.items():
        success = await generate_greeting(person_name, greeting_text)
        results[person_name] = success
        print()  # Space between generations
    
    # Summary
    print("=" * 70)
    successful = sum(1 for v in results.values() if v)
    failed = len(results) - successful
    print(f"✅ Generated: {successful}/{len(results)}")
    if failed > 0:
        print(f"❌ Failed: {failed}")
        failed_names = [name for name, success in results.items() if not success]
        print(f"   {', '.join(failed_names)}")
    print("=" * 70)


if __name__ == "__main__":
    # Allow passing specific VIP names on the command line.
    args = sys.argv[1:]
    if args:
        # Generate only requested names (if present in VIP_GREETINGS)
        async def run_selected():
            for name in args:
                text = VIP_GREETINGS.get(name)
                if not text:
                    print(f"[WARN] No greeting found for '{name}'")
                    continue
                await generate_greeting(name, text)

        asyncio.run(run_selected())
    else:
        asyncio.run(generate_all_greetings())
