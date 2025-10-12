import requests

url = "http://localhost:8003/contextual_chat"

data = {
    "message": "Tell me about Dr. Meenakshi Rana",
    "context": "The user is asking about university leadership"  # Optional
}

response = requests.post(url, json=data)
print(response.json())