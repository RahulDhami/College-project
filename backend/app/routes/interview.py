from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.models.interview import InterviewRequest, InterviewSession
from app.utils.auth import get_current_user

from app.services.s3_service import upload_video
#from app.services.vertex_service import analyze_video
from app.utils.logger import logger
from pymongo import MongoClient
import os

from dotenv import load_dotenv
load_dotenv()

router = APIRouter()
client = MongoClient(os.getenv("MONGODB_URI"))
db = client["interview_ai"]


@router.post("/generate-questions")
async def generate_questions_endpoint(
    request: InterviewRequest, current_user: str = Depends(get_current_user)
):
    try:
        #  Dummy questions (NO Gemini)
        questions = [
            f"Tell me about yourself for {request.job_description}",
            f"Explain key concepts of {request.job_description}",
            f"What challenges have you faced in {request.job_description}?",
            f"Why should we hire you for {request.job_description}?"
        ][:request.num_questions]

        session = InterviewSession(
            user_id=current_user,
            job_description=request.job_description,
            difficulty=request.difficulty,
            num_questions=request.num_questions,
            questions=questions,
        )

        result = db.sessions.insert_one(session.dict())
        session_id = str(result.inserted_id)

        return {"questions": questions, "session_id": session_id}

    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to generate questions")


@router.post("/upload-video")
async def upload_video_endpoint(
    file: UploadFile = File(...), current_user: str = Depends(get_current_user)
):
    try:
        video_url = await upload_video(file.file, current_user)

        session = db.sessions.find_one(
            {"user_id": current_user, "video_url": None}, sort=[("_id", -1)]
        )

        if not session:
            raise HTTPException(
                status_code=400, detail="No pending interview session found"
            )

        questions = session.get("questions", [])

        if not questions:
            raise HTTPException(status_code=400, detail="No questions found in session")

        # ✅ FAKE ANALYTICS (IMPORTANT FIX)
        analytics = {
    "questions": [
        {
            "question": q,
            "answer": "Sample answer",
            "score": 7,
            "body_language": "Good",
            "communication": "Average",
            "time_consumed_seconds": 30
        }
        for q in questions
    ],
    "overall_score": 7,
    "insights": ["Good confidence", "Improve clarity"],
    "communication": {
        "score": 7,
        "overallFeedback": "Good",
        "strengths": ["Confidence"],
        "improvementAreas": ["Clarity"],
        "supportingQuotes": []
    }
}
        db.sessions.update_one(
            {"_id": session["_id"]},
            {"$set": {"video_url": video_url, "analytics": analytics}},
        )

        return {"video_url": video_url, "analytics": analytics}

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail="Failed to upload video")


@router.get("/dashboard")
async def get_dashboard(current_user: str = Depends(get_current_user)):
    try:
        sessions = list(db.sessions.find({"user_id": current_user}))
        if not sessions:
            logger.info(f"No sessions found for user: {current_user}")
            return {"sessions": [], "message": "No interview sessions found"}

        formatted_sessions = []
        for session in sessions:
            formatted_session = {
                "session_id": str(session["_id"]),
                "job_description": session.get("job_description", "Unknown Role"),
                "difficulty": session.get("difficulty", "Unknown"),
                "num_questions": session.get("num_questions", 0),
                "questions": session.get("questions", []),
                "video_url": session.get("video_url"),
                "analytics": session.get("analytics"),
                "created_at": session.get(
                    "_id"
                ).generation_time.isoformat(),  # MongoDB timestamp
            }
            formatted_sessions.append(formatted_session)

        logger.info(
            f"Dashboard data retrieved for user: {current_user}, sessions: {len(formatted_sessions)}"
        )
        return {"sessions": formatted_sessions}
    except Exception as e:
        logger.error(f"Dashboard error: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to retrieve dashboard data")
