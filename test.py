import requests


# For Deepgram endpoint (returns MP3)
def call_deepgram_tts(text):
    url = "http://localhost:8004/synthesize_online_realtime_mp3"
    payload = {"text": text}
    
    response = requests.post(url, json=payload)
    
    if response.status_code == 200:
        # Save the audio file
        with open("output_deepgram.mp3", "wb") as f:
            f.write(response.content)
        print("✓ Deepgram audio saved as output_deepgram.mp3")
    else:
        print(f"Error: {response.status_code} - {response.text}")

# Test both endpoints
if __name__ == "__main__":
    text = "Hello, this is a test of the text to speech system."
    
    print("\nCalling Deepgram endpoint...")
    call_deepgram_tts(text)
