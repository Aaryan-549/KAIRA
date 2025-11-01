from llama_cpp import Llama
def call_llm(llm, prompt):
    response = llm.create_chat_completion(
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.7,
        max_tokens=512,
        top_p=0.95,
        stream=True
    )

    for chunk in response:
        if "choices" in chunk:
            delta = chunk["choices"][0].get("delta", {})
            if "content" in delta:
                yield delta["content"]

if(__name__ == "__main__"):
    llm = Llama(
    model_path="C:\\Users\\User\\Desktop\\LLM\\KAIRA---Testing-Module\\gemma3n.gguf",
    n_ctx=8192,           # Gemma supports 8K context
    n_threads=8,
    n_gpu_layers=0,       # Adjust based on your GPU
    chat_format="gemma",  # Use Gemma chat format
    verbose=False)
    while(True):
        prompt = input("User: ")
        response = llm.create_chat_completion(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=512,
            top_p=0.95,
            stream=True
        )

        for chunk in response:
            if "choices" in chunk:
                delta = chunk["choices"][0].get("delta", {})
                if "content" in delta and delta["content"]:
                    print(delta["content"])