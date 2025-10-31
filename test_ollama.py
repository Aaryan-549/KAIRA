import ollama

print("✅ Ollama package imported successfully")

try:
    models = ollama.list()
    print(f"\n✅ Ollama connected!")
    print(f"\nAvailable models:")
    for m in models['models']:
        print(f"  - {m['model']}")
except Exception as e:
    print(f"❌ Error: {e}")
