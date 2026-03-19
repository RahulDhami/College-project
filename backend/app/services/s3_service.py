import os

async def upload_video(file, user_id: str) -> str:
    try:
        os.makedirs("uploads", exist_ok=True)

        file_path = f"uploads/{user_id}.webm"

        with open(file_path, "wb") as f:
            f.write(file.read())

        return f"http://localhost:8000/{file_path}"

    except Exception as e:
        raise Exception(f"Upload failed: {str(e)}")