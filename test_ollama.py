from langchain_ollama import OllamaLLM
llm = OllamaLLM(model='qwen2.5:1.5b', base_url='http://localhost:11434')
print(llm.invoke('List 3 courses for a CS student in semester 3.'))
