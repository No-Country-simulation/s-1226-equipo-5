from fastapi import FastAPI

app = FastAPI(title="AI Financial Agent - Backend")

@app.get("/")
def read_root():
    return {"message": "AI Financial Agent API is running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}
