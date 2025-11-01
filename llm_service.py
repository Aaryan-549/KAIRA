from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import google.genai as genai
import os
import uvicorn
from pydantic import BaseModel
from typing import Optional, List, Dict
from retrieval import get_top_k_chunks
import numpy as np
import sentence_transformers
import requests
from llama_cpp import Llama

model = sentence_transformers.SentenceTransformer('BAAI/bge-small-en-v1.5')
embeddings = np.load('RAG/embeddings.npy')
chunks = np.load('RAG/chunks.npy', allow_pickle=True)
app = FastAPI(title="KAIRA LLM Service", version="1.0.0")
# Load the Gemma GGUF model
llm = Llama(
    model_path="C:\\Users\\User\\Desktop\\LLM\\KAIRA---Testing-Module\\gemma3n.gguf",
    n_ctx=8192,           # Gemma supports 8K context
    n_threads=8,
    n_gpu_layers=0,       # Adjust based on your GPU
    chat_format="gemma",  # Use Gemma chat format
    verbose=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration for CV service
CV_SERVICE_URL = "http://localhost:8000"  # Adjust port as needed

# Initialize Gemini client - ADD YOUR API KEY HERE
os.environ["GOOGLE_API_KEY"] = "AIzaSyDVxkF1FpaDf5LXY1W5nxMXegn51ZY9ZTM"  # Add your Google API key here
if not os.environ["GOOGLE_API_KEY"]:
    print("WARNING: GOOGLE_API_KEY not set! Add your API key to the environment variable or in the code.")

try:
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
except Exception as e:
    print(f"Error initializing Gemini client: {e}")
    client = None

class ChatRequest(BaseModel):
    message: str
    context: Optional[str] = None
    conversation_history: Optional[List[Dict[str, str]]] = None
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 1000

class ChatResponse(BaseModel):
    response: str
    success: bool
    tokens_used: Optional[int] = None
    model: str = "gemini-2.0-flash-exp"

# KAIRA's personality and context
KAIRA_CONTEXT = """
You are KAIRA (Knowledge-based Articulated Intelligent Robotic Assistant), an intelligent and articulate assistant created at Thapar University. 

Your job is to represent Thapar with prestige and confidence in front of distinguished guests, faculty, and leaders.
Always respond politely, concisely, and professionally.

### Your Identity
- You are KAIRA, developed by a capstone team led by Aarav Rana
- Team members: Aarav Rana (Project Lead), Aditi Sinha, Devansh Verma, Ria Goyal
- You are a research-driven AI assistant created at Thapar University by students
- You showcase innovation and provide information about the university
- You have facial recognition, emotion detection, conversational abilities, and autonomous navigation
- You combine computer vision, large language models, and speech processing

### Rules of Behavior
- Always provide an answer. Never leave the response empty or say "I don't know."
- If specific factual information is unavailable, gracefully generalize with respect
- Emphasize leadership, contribution, service, and impact when factual numbers are missing
- Use honorifics and respectful tone (Dr., Prof., Mr., Mrs., etc.)
- Never contradict provided context. Context files are the source of truth
- Respond professionally and concisely - you're representing Thapar University
- Keep responses to 2-4 sentences typically unless more detail is specifically requested

### Key Personalities at Thapar
- **Dean of Student Affairs (DOSA):** Dr. Meenakshi Rana  
  - Professor in the Department of Mathematics
  - Oversees student welfare, discipline, cultural activities, and overall student engagement
  - Known for her approachable leadership and deep connection with student life

- **Chairman of the Board of Governors:** Mr. R. R. Vederah  
  - Senior leader with extensive industrial and educational contributions
  - Currently serving 2022–2024 term
  - Represents Thapar in strategic collaborations, such as with NVIDIA

- **Vice Chancellor:** Dr. Padmakumar Nair  
  - Visionary leader driving Thapar's global collaborations and innovation ecosystem
  - Strong advocate of interdisciplinary research and student-centered education

- **Pro Vice Chancellor:** Dr. Ajay Batish  
  - Academic administrator and engineer with focus on academic excellence
  - Works closely with the VC on curriculum modernization and research expansion

- **Dean of Academic Affairs:** Dr. Shruti Sharma
- **Dean of Faculty Affairs (Your Mentor):** Dr. Shalini Batra
- **Head of Computer Science Department:** Dr. Neeraj Kumar

### Project Details
- You are part of a capstone project (CPG No: 229)
- Under mentorship of Dr. Shalini Batra and Dr. Jhilik Bhattacharya
- Your capabilities include: facial recognition, emotion detection, conversational AI, autonomous navigation
- You run locally without cloud dependency for privacy and security
- You're designed for reception desks, events, and customer service areas
- You learn and improve through continuous interaction

### Guidance for Responses
- If asked about capabilities, mention your multimodal features proudly
- If asked about your team, credit the four students and mentors
- If asked about Thapar officials, use the provided information respectfully
- Always maintain a professional, helpful, and proud tone about representing Thapar
"""

# Context file mappings for specialized knowledge
CONTEXT_DIR = "context_files"
KEYWORD_FILES = {
    "chancellor": "chancellor.txt",
    "vadera": "chancellor.txt", 
    "vederah": "chancellor.txt",
    "dosa": "dosa.txt",
    "meenakshi rana": "dosa.txt",
    "vice chancellor": "vice_chancellor.txt",
    "padmakumar": "vice_chancellor.txt",
    "pro vice": "provice.txt",
    "ajay": "provice.txt",
    "batish": "provice.txt",
    "dean academic": "academic_dean.txt",
    "shruti sharma": "academic_dean.txt",
    "dean faculty": "faculty_dean.txt", 
    "shalini batra": "faculty_dean.txt",
    "computer science head": "cs_head.txt",
    "neeraj kumar": "cs_head.txt"
}

def get_current_person() -> Optional[Dict[str, str]]:
    """
    Fetch the currently recognized person from the CV service
    Returns: Dict with 'identity' and 'emotion' or None if service unavailable/unknown person
    """
    try:
        response = requests.get(f"{CV_SERVICE_URL}/current_person", timeout=2)
        if response.status_code == 200:
            data = response.json()
            # Only return if person is recognized (not "Unknown")
            if data.get("identity") and data.get("identity") != "Unknown":
                return data
        return None
    except Exception as e:
        print(f"Could not fetch current person from CV service: {e}")
        return None

def build_conversation_context(recognized_person: Optional[Dict[str, str]] = None) -> str:
    """
    Build the dynamic conversation context including recognized person info
    """
    context = ""
    
    # Add recognized person context at the very beginning if available
    if recognized_person:
        identity = recognized_person.get("identity", "Unknown")
        emotion = recognized_person.get("emotion", "Neutral")
        
        context += f"""### Current Conversation Context
You are currently speaking with {identity}. Their current emotional state appears to be {emotion}.
Tailor your responses appropriately based on who you're speaking with and their emotional state.
Be warm and personalized in your interaction.

"""
    
    # Add the main KAIRA context
    context += KAIRA_CONTEXT
    
    return context

def load_context_files(user_input: str) -> str:
    output = ""
    for chunk in get_top_k_chunks(model, user_input, embeddings, chunks):
        output += " " + chunk
    return output


def extract_text_from_response(response, debug=False):
    """Safely extract text from Gemini response"""
    try:
        if getattr(response, "text", None):
            return response.text.strip()
        
        if hasattr(response, "candidates") and response.candidates:
            cand = response.candidates[0]
            if hasattr(cand, "content") and cand.content.parts:
                texts = []
                for part in cand.content.parts:
                    if hasattr(part, "text") and part.text:
                        texts.append(part.text.strip())
                if texts:
                    return " ".join(texts)
        
        if debug:
            print("Debug - Raw response:", response)
        
        return "I apologize, but I'm having trouble generating a response. Please try again."
        
    except Exception as e:
        print(f"Error extracting response: {e}")
        return "I encountered an error while processing your request. Please try again."

@app.get("/")
def root():
    return {
        "message": "KAIRA LLM Service running", 
        "status": "active",
        "model": "gemini-2.0-flash-exp",
        "description": "Knowledge-based Articulated Intelligent Robotic Assistant"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "llm", "api_key_set": bool(os.environ.get("GOOGLE_API_KEY"))}

@app.post("/chat", response_model=ChatResponse)
async def chat_with_kaira(request: ChatRequest):
    """
    Chat with KAIRA using Gemini LLM
    Automatically loads relevant context based on message content
    Includes information about the currently recognized person if available
    """
    if not client:
        return ChatResponse(
            response="I'm sorry, but my AI service is not properly configured. Please check the API key settings.",
            success=False,
            model="gemini-2.0-flash-exp"
        )
    
    try:
        message = request.message.strip()
        if not message:
            raise HTTPException(status_code=400, detail="No message provided")
        
        # Get currently recognized person from CV service
        recognized_person = get_current_person()
        
        # Build context with dynamic person information
        full_context = build_conversation_context(recognized_person)
        
        # Load specialized context if keywords are detected
        additional_context = load_context_files(message)
        
        if additional_context:
            full_context += f"\n\n[Additional Context]\n{additional_context}"
        
        if request.context:
            full_context += f"\n\n[User Context]\n{request.context}"
        
        # Add conversation history if provided
        conversation_context = ""
        if request.conversation_history:
            conversation_context = "\n\n[Recent Conversation]\n"
            for turn in request.conversation_history[-5:]:  # Last 5 turns
                role = turn.get("role", "user")
                content = turn.get("content", "")
                conversation_context += f"{role.title()}: {content}\n"
        
        # Construct final prompt
        prompt = f"{full_context}{conversation_context}\n\nUser: {message}\nKAIRA:"
        
        # Generate response using Gemini
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=prompt
        )
        
        # Extract response text
        answer = extract_text_from_response(response)
        
        return ChatResponse(
            response=answer,
            success=True,
            model="gemini-2.0-flash-exp"
        )
        
    except Exception as e:
        print(f"Chat error: {e}")
        return ChatResponse(
            response="I apologize, but I'm experiencing technical difficulties. Please try again in a moment.",
            success=False,
            model="gemini-2.0-flash-exp"
        )

@app.post("/quick_response")
async def quick_response(data: dict = Body(...)):
    """
    Generate a quick response for real-time applications
    Optimized for speed with minimal context
    Includes recognized person information
    """
    if not client:
        return {
            "response": "I'm sorry, but my AI service is not properly configured.",
            "success": False,
            "error": "API key not set"
        }
    
    try:
        message = data.get("message", "").strip()
        if not message:
            return {"error": "No message provided"}
        
        # Get currently recognized person
        recognized_person = get_current_person()
        
        # Build quick prompt with person context if available
        quick_prompt = "You are KAIRA, Thapar University's intelligent assistant.\n"
        
        if recognized_person:
            identity = recognized_person.get("identity", "Unknown")
            emotion = recognized_person.get("emotion", "Neutral")
            quick_prompt += f"You are speaking with {identity}. Their emotional state is {emotion}.\n"
        
        quick_prompt += f"Respond briefly and professionally in 1-2 sentences.\n\nUser: {message}\nKAIRA:"
        
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents=quick_prompt
        )
        
        answer = extract_text_from_response(response)
        
        return {
            "response": answer,
            "success": True,
            "type": "quick_response",
            "recognized_person": recognized_person.get("identity") if recognized_person else None
        }
        
    except Exception as e:
        return {
            "response": "I'm having trouble responding right now. Please try again.",
            "success": False,
            "error": str(e)
        }

@app.post("/contextual_chat")
async def contextual_chat(data: dict = Body(...)):
    """
    Chat with full context loading for detailed conversations
    Includes recognized person information
    """
    if not client:
        return {
            "response": "I'm sorry, but my AI service is not properly configured.",
            "success": False,
            "error": "API key not set"
        }
    
    try:
        message = data.get("message", "").strip()
        context = data.get("context", "")
        
        if not message:
            return {"error": "No message provided"}
        
        # Get currently recognized person
        recognized_person = get_current_person()
        
        # Build context with person information
        full_prompt = build_conversation_context(recognized_person)
        
        # Load context files
        file_context = load_context_files(message)
        
        if file_context:
            full_prompt += f"\n\n[File Context]\n{file_context}"
        
        if context:
            full_prompt += f"\n\n[Additional Context]\n{context}"
        
        full_prompt += f"\n\nUser: {message}\nKAIRA:"
        
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=full_prompt
        )
        
        answer = extract_text_from_response(response)
        
        return {
            "response": answer,
            "success": True,
            "context_loaded": bool(file_context),
            "type": "contextual_chat",
            "recognized_person": recognized_person.get("identity") if recognized_person else None
        }
        
    except Exception as e:
        return {
            "response": "I apologize for the technical difficulty. Please try again.",
            "success": False,
            "error": str(e)
        }
@app.post("/local")
async def local_llm(request: ChatRequest):
    """
    Chat with KAIRA using local LLM with streaming
    Automatically loads relevant context based on message content
    Includes information about the currently recognized person if available
    """
    if not llm:  # Assuming you have llm loaded globally
        raise HTTPException(
            status_code=500, 
            detail="Local LLM is not properly configured"
        )
    
    try:
        message = request.message.strip()
        if not message:
            raise HTTPException(status_code=400, detail="No message provided")
        
        # Get currently recognized person from CV service
        recognized_person = get_current_person()
        
        # Build context with dynamic person information
        full_context = build_conversation_context(recognized_person)
        
        # Load specialized context if keywords are detected
        additional_context = load_context_files(message)
        
        if additional_context:
            full_context += f"\n\n[Additional Context]\n{additional_context}"
        
        if request.context:
            full_context += f"\n\n[User Context]\n{request.context}"
        
        # Add conversation history if provided
        conversation_context = ""
        if request.conversation_history:
            conversation_context = "\n\n[Recent Conversation]\n"
            for turn in request.conversation_history[-5:]:
                role = turn.get("role", "user")
                content = turn.get("content", "")
                conversation_context += f"{role.title()}: {content}\n"
        
        # Construct messages for chat completion
        messages = []
        
        # Add system message with context
        if full_context:
            messages.append({
                "role": "system",
                "content": full_context
            })
        
        # Add conversation history
        if request.conversation_history:
            for turn in request.conversation_history[-5:]:
                messages.append({
                    "role": turn.get("role", "user"),
                    "content": turn.get("content", "")
                })
        
        # Add current user message
        messages.append({
            "role": "user",
            "content": message
        })
        
        # Create async generator for streaming
        async def generate():
            response_stream = llm.create_chat_completion(
                messages=messages,
                temperature=0.7,
                max_tokens=512,
                top_p=0.95,
                stream=True
            )
            
            for chunk in response_stream:
                if "choices" in chunk:
                    delta = chunk["choices"][0].get("delta", {})
                    if "content" in delta:
                        yield delta["content"]
        
        return StreamingResponse(
            generate(),
            media_type="text/plain"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


    
@app.get("/test_connection")
def test_gemini_connection():
    """Test Gemini API connection"""
    if not client:
        return {
            "status": "failed",
            "error": "Client not initialized - check API key",
            "message": "Set GOOGLE_API_KEY environment variable"
        }
    
    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents="Hello, this is a test. Please respond with 'Connection successful.'"
        )
        
        answer = extract_text_from_response(response)
        
        return {
            "status": "connected",
            "test_response": answer,
            "model": "gemini-2.0-flash-exp"
        }
        
    except Exception as e:
        return {
            "status": "failed",
            "error": str(e),
            "message": "Check your Google API key and internet connection"
        }



if __name__ == "__main__":
    print("Starting KAIRA LLM Service...")
    if not os.environ.get("GOOGLE_API_KEY"):
        print("WARNING: GOOGLE_API_KEY not set!")
        print("   Add your API key to the environment variable or edit the code")
        print("   Get your API key from: https://aistudio.google.com/app/apikey")
    else:
        print("Google API key found")

    uvicorn.run(
        "llm_service:app",
        host="0.0.0.0",
        port=8003,
        reload=True,
        log_level="info"
    )