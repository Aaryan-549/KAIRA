import sys
results = {}

# Try importing llm_service only (safe; llm may be None if model not installed)
try:
    import importlib
    llm_service = importlib.import_module('llm_service')
    results['llm_import'] = 'ok'
    results['llm_present'] = bool(getattr(llm_service, 'llm', None))
except Exception as e:
    results['llm_import'] = f'error: {e}'
    results['llm_present'] = False

# Do NOT import temp_voice because it may execute network/exit logic at import time.
# Instead, inspect the source file for common issues and presence.
import os
tv_path = os.path.join(os.path.dirname(__file__), 'temp_voice.py')
if os.path.exists(tv_path):
    try:
        with open(tv_path, 'r', encoding='utf-8') as f:
            src = f.read()
        results['temp_voice_file'] = 'found'
        if 'if _name_ == "_main_"' in src or "if __name__ == '_main_'" in src:
            results['temp_voice_main_guard'] = 'incorrect_guard_detected'
        elif 'if __name__ == "__main__"' in src:
            results['temp_voice_main_guard'] = 'ok'
        else:
            results['temp_voice_main_guard'] = 'not_found'
        # Check for immediate API key exit
        if 'GENAI_API_KEY' in src and 'exit(' in src.split('GENAI_API_KEY')[1][:200]:
            results['temp_voice_side_effects'] = 'may_exit_on_import'
    except Exception as e:
        results['temp_voice_file'] = f'error_reading: {e}'
else:
    results['temp_voice_file'] = 'missing'

for k, v in results.items():
    print(f"{k}: {v}")
