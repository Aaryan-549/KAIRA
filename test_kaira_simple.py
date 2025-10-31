"""
KAIRA Simple Test Client
Lightweight test without heavy audio/video processing
"""

import requests
import json
import time

SERVER_URL = "http://localhost:8000"

def test_connection():
    """Test if KAIRA server is running"""
    try:
        response = requests.get(f"{SERVER_URL}/health")
        if response.status_code == 200:
            print("✅ KAIRA server is running")
            return True
    except:
        print("❌ KAIRA server is not running")
        print("   Start it with: .\\start_kaira.ps1")
        return False

def test_text_query(text):
    """Test KAIRA with text input"""
    print(f"\n📝 You: {text}")
    print("⏳ Processing...")
    
    start = time.time()
    
    try:
        response = requests.post(
            f"{SERVER_URL}/chat",
            json={"message": text}
        )
        
        elapsed = time.time() - start
        
        if response.status_code == 200:
            result = response.json()
            print(f"\n🤖 KAIRA: {result.get('response', 'No response')}")
            print(f"\n⚡ Response time: {elapsed:.2f}s")
            
            # Show metrics if available
            if 'metrics' in result:
                metrics = result['metrics']
                print(f"\n📊 Performance:")
                print(f"   STT: {metrics.get('stt_time', 0):.2f}s")
                print(f"   RAG: {metrics.get('rag_time', 0):.2f}s")
                print(f"   LLM: {metrics.get('llm_time', 0):.2f}s")
                print(f"   TTS: {metrics.get('tts_time', 0):.2f}s")
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    print("=" * 70)
    print("KAIRA Simple Test Client")
    print("=" * 70)
    print()
    
    if not test_connection():
        return
    
    print("\n" + "=" * 70)
    print("Ready to test KAIRA!")
    print("Type your questions or 'quit' to exit")
    print("=" * 70)
    
    while True:
        print()
        user_input = input("You: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() in ['quit', 'exit', 'q']:
            print("\n👋 Goodbye!")
            break
        
        test_text_query(user_input)

if __name__ == "__main__":
    main()
