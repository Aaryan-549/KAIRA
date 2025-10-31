from piper.voice import PiperVoice

voice = PiperVoice.load('models/piper/en_US-lessac-medium.onnx')
chunk = next(voice.synthesize('test'))

print(f"Type: {type(chunk)}")
print(f"Attributes: {[x for x in dir(chunk) if not x.startswith('_')]}")
print(f"Value type: {type(chunk) if not hasattr(chunk, '__iter__') else 'iterable'}")

# Try to access the data
try:
    print(f"As bytes: {len(bytes(chunk))} bytes")
except Exception as e:
    print(f"bytes() failed: {e}")

# Check if it's iterable
try:
    print(f"Iterable length: {len(list(chunk))}")
except Exception as e:
    print(f"Iteration failed: {e}")
