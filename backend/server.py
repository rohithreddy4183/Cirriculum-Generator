from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import jwt
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, KeepTogether, Frame, PageTemplate
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib import colors
from io import BytesIO
from reportlab.pdfgen import canvas
from emergentintegrations.llm.chat import LlmChat, UserMessage
import json

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ['JWT_SECRET_KEY']
JWT_ALGORITHM = os.environ['JWT_ALGORITHM']

# Create the main app
app = FastAPI()
api_router = APIRouter(prefix="/api")

# Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: str
    picture: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CurriculumRequest(BaseModel):
    subject: str
    grade_level: str
    duration: str
    focus_areas: List[str]
    additional_notes: Optional[str] = None

class CurriculumResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    subject: str
    grade_level: str
    duration: str
    focus_areas: List[str]
    curriculum_data: dict
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Authentication Helper
async def get_current_user(request: Request) -> User:
    # Check cookie first
    session_token = request.cookies.get("session_token")
    
    # Fallback to Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.replace("Bearer ", "")
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Find session in database
    session = await db.user_sessions.find_one({"session_token": session_token})
    if not session or datetime.fromisoformat(session['expires_at']) < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    
    # Find user
    user_doc = await db.users.find_one({"id": session['user_id']}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Convert timestamp if needed
    if isinstance(user_doc.get('created_at'), str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    
    return User(**user_doc)

# Auth Routes
@api_router.post("/auth/process-session")
async def process_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="Session ID required")
    
    # Call Emergent Auth API
    async with httpx.AsyncClient() as client:
        try:
            auth_response = await client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": session_id},
                timeout=10.0
            )
            auth_response.raise_for_status()
            user_data = auth_response.json()
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Authentication failed: {str(e)}")
    
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data['email']}, {"_id": 0})
    
    if not existing_user:
        # Create new user
        new_user = User(
            email=user_data['email'],
            name=user_data['name'],
            picture=user_data.get('picture')
        )
        user_dict = new_user.model_dump()
        user_dict['created_at'] = user_dict['created_at'].isoformat()
        await db.users.insert_one(user_dict)
        user_id = new_user.id
    else:
        user_id = existing_user['id']
    
    # Create session
    session_token = user_data['session_token']
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session = UserSession(
        user_id=user_id,
        session_token=session_token,
        expires_at=expires_at
    )
    
    session_dict = session.model_dump()
    session_dict['expires_at'] = session_dict['expires_at'].isoformat()
    session_dict['created_at'] = session_dict['created_at'].isoformat()
    await db.user_sessions.insert_one(session_dict)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=7 * 24 * 60 * 60,
        path="/"
    )
    
    return {"success": True, "user_id": user_id}

@api_router.get("/auth/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    
    response.delete_cookie("session_token", path="/", samesite="none", secure=True)
    return {"success": True}

# AI Curriculum Generation
async def generate_curriculum_content(subject: str, grade_level: str, duration: str, focus_areas: List[str], additional_notes: str = "") -> dict:
    """Generate comprehensive curriculum using Gemini AI"""
    
    api_key = os.environ.get('EMERGENT_LLM_KEY')
    
    # Initialize AI chat
    chat = LlmChat(
        api_key=api_key,
        session_id=f"curriculum-{uuid.uuid4()}",
        system_message="You are an expert curriculum designer and educational consultant with deep knowledge of Bloom's taxonomy, modern pedagogy, and industry trends. Generate comprehensive, structured curriculum content."
    ).with_model("gemini", "gemini-2.0-flash")
    
    # Research Phase
    research_prompt = f"""As a Research Agent, gather and summarize the latest trends, key concepts, and industry demands for:

Subject: {subject}
Grade Level: {grade_level}
Duration: {duration}
Focus Areas: {', '.join(focus_areas)}
Additional Context: {additional_notes}

Provide clean, readable bullet points (NOT as dictionaries or JSON objects):
1. Current industry trends and emerging topics (5-7 trends as simple text)
2. Essential foundational concepts (5-7 concepts as simple text)
3. Practical applications and real-world relevance (5-7 applications as simple text)
4. Recommended modern tools and technologies (5-7 tools as simple text)

Format as JSON with keys: trends (array of strings), foundational_concepts (array of strings), applications (array of strings), tools (array of strings)

IMPORTANT: Each item must be a simple string, NOT a dictionary. Example:
{{"trends": ["AI-powered code optimization", "WebAssembly integration"], "tools": ["LLVM 18", "Rust compiler"]}}"""
    
    research_message = UserMessage(text=research_prompt)
    research_response = await chat.send_message(research_message)
    
    # Parse research data
    try:
        research_data = json.loads(research_response.strip().replace('```json', '').replace('```', ''))
    except:
        research_data = {"trends": [], "foundational_concepts": [], "applications": [], "tools": []}
    
    # Instructional Design Phase
    design_prompt = f"""As an Instructional Design Agent, create a structured learning framework for:

Subject: {subject}
Grade Level: {grade_level}
Duration: {duration}

Based on research insights:
{json.dumps(research_data, indent=2)}

Create a detailed course structure with:
1. Course Overview and Description (2-3 paragraphs as a single string)
2. 6-8 Module titles with descriptions
3. Learning Objectives (using Bloom's Taxonomy)
4. Learning Outcomes (5-7 outcomes as simple strings)
5. Assessment Methods (5-7 methods as simple strings)
6. Teaching Methodologies (5-7 methodologies as simple strings)

Format as JSON with keys: 
- course_overview (string)
- modules (array of objects with title (string), description (string), learning_objectives (array of strings), duration_weeks (string))
- learning_outcomes (array of strings)
- assessment_methods (array of strings)
- teaching_methodologies (array of strings)

IMPORTANT: All text fields must be simple strings or arrays of strings, NOT nested dictionaries."""
    
    design_message = UserMessage(text=design_prompt)
    design_response = await chat.send_message(design_message)
    
    # Parse design data
    try:
        design_data = json.loads(design_response.strip().replace('```json', '').replace('```', ''))
    except:
        design_data = {"course_overview": "", "modules": [], "learning_outcomes": [], "assessment_methods": [], "teaching_methodologies": []}
    
    # Synthesis Phase
    synthesis_prompt = f"""As a Curriculum Synthesis Agent, integrate all information to create detailed lesson plans:

For each module in the course, provide:
1. Detailed lesson breakdown (3-4 lessons per module)
2. Recommended readings and resources
3. Project ideas and lab components
4. Weekly schedule

Modules to detail:
{json.dumps(design_data.get('modules', []), indent=2)}

Format as JSON with key: detailed_modules (array of objects)
Each object has:
- module_title (string)
- lessons (array of objects with lesson_number (number), lesson_title (string), topics (array of strings), activities (array of strings), resources (array of strings), estimated_time (string))

IMPORTANT: All fields must be simple types (strings, numbers, arrays of strings), NOT nested dictionaries."""
    
    synthesis_message = UserMessage(text=synthesis_prompt)
    synthesis_response = await chat.send_message(synthesis_message)
    
    # Parse synthesis data
    try:
        synthesis_data = json.loads(synthesis_response.strip().replace('```json', '').replace('```', ''))
    except:
        synthesis_data = {"detailed_modules": []}
    
    # Review and Refinement Phase
    review_prompt = f"""As a Review Agent (Educator Collaborator), review and refine the curriculum:

Course: {subject} - {grade_level}

Provide:
1. Quality assessment score (1-10 as a number)
2. Strengths of the curriculum (5-7 strengths as simple strings)
3. Areas for improvement (3-5 improvements as simple strings)
4. Recommendations for enhancement (5-7 recommendations as simple strings)
5. Industry alignment notes (single paragraph string)
6. Academic rigor assessment (single paragraph string)

Format as JSON with keys: 
- quality_score (number)
- strengths (array of strings)
- improvements (array of strings)
- recommendations (array of strings)
- industry_alignment (string)
- academic_rigor (string)

IMPORTANT: All items must be simple strings or numbers, NOT dictionaries."""
    
    review_message = UserMessage(text=review_prompt)
    review_response = await chat.send_message(review_message)
    
    # Parse review data
    try:
        review_data = json.loads(review_response.strip().replace('```json', '').replace('```', ''))
    except:
        review_data = {"quality_score": 8, "strengths": [], "improvements": [], "recommendations": [], "industry_alignment": "", "academic_rigor": ""}
    
    # Compile final curriculum
    return {
        "research": research_data,
        "design": design_data,
        "detailed_content": synthesis_data,
        "review": review_data,
        "metadata": {
            "subject": subject,
            "grade_level": grade_level,
            "duration": duration,
            "focus_areas": focus_areas,
            "generated_at": datetime.now(timezone.utc).isoformat()
        }
    }

@api_router.post("/curriculum/generate", response_model=CurriculumResponse)
async def generate_curriculum(
    curriculum_req: CurriculumRequest,
    current_user: User = Depends(get_current_user)
):
    """Generate AI-powered curriculum"""
    
    # Generate curriculum content
    curriculum_data = await generate_curriculum_content(
        curriculum_req.subject,
        curriculum_req.grade_level,
        curriculum_req.duration,
        curriculum_req.focus_areas,
        curriculum_req.additional_notes or ""
    )
    
    # Save to database
    curriculum = CurriculumResponse(
        user_id=current_user.id,
        subject=curriculum_req.subject,
        grade_level=curriculum_req.grade_level,
        duration=curriculum_req.duration,
        focus_areas=curriculum_req.focus_areas,
        curriculum_data=curriculum_data
    )
    
    curriculum_dict = curriculum.model_dump()
    curriculum_dict['created_at'] = curriculum_dict['created_at'].isoformat()
    await db.curricula.insert_one(curriculum_dict)
    
    return curriculum

@api_router.get("/curriculum/my-curricula", response_model=List[CurriculumResponse])
async def get_my_curricula(current_user: User = Depends(get_current_user)):
    """Get all curricula created by current user"""
    curricula = await db.curricula.find(
        {"user_id": current_user.id},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    # Convert timestamps
    for curr in curricula:
        if isinstance(curr.get('created_at'), str):
            curr['created_at'] = datetime.fromisoformat(curr['created_at'])
    
    return curricula

@api_router.get("/curriculum/{curriculum_id}")
async def get_curriculum(
    curriculum_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get specific curriculum with formatted preview"""
    curriculum = await db.curricula.find_one(
        {"id": curriculum_id, "user_id": current_user.id},
        {"_id": 0}
    )
    
    if not curriculum:
        raise HTTPException(status_code=404, detail="Curriculum not found")
    
    # Format the curriculum data for preview
    curr_data = curriculum['curriculum_data']
    design = curr_data.get('design', {})
    research = curr_data.get('research', {})
    detailed = curr_data.get('detailed_content', {})
    review = curr_data.get('review', {})
    
    formatted_preview = {
        "id": curriculum['id'],
        "subject": curriculum['subject'],
        "grade_level": curriculum['grade_level'],
        "duration": curriculum['duration'],
        "focus_areas": curriculum['focus_areas'],
        "created_at": curriculum['created_at'],
        "course_overview": design.get('course_overview', 'N/A'),
        "modules": design.get('modules', []),
        "learning_outcomes": design.get('learning_outcomes', []),
        "assessment_methods": design.get('assessment_methods', []),
        "teaching_methodologies": design.get('teaching_methodologies', []),
        "detailed_modules": detailed.get('detailed_modules', []),
        "trends": research.get('trends', []),
        "tools": research.get('tools', []),
        "quality_score": review.get('quality_score', 0),
        "strengths": review.get('strengths', []),
        "recommendations": review.get('recommendations', [])
    }
    
    return formatted_preview

@api_router.get("/curriculum/{curriculum_id}/download")
async def download_curriculum_pdf(
    curriculum_id: str,
    current_user: User = Depends(get_current_user)
):
    """Generate and download curriculum as PDF"""
    curriculum = await db.curricula.find_one(
        {"id": curriculum_id, "user_id": current_user.id},
        {"_id": 0}
    )
    
    if not curriculum:
        raise HTTPException(status_code=404, detail="Curriculum not found")
    
    # Generate PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=letter,
        topMargin=0.75*inch, 
        bottomMargin=0.75*inch,
        leftMargin=0.75*inch,
        rightMargin=0.75*inch
    )
    story = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=24,
        textColor=colors.HexColor('#1e40af'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    heading1_style = ParagraphStyle(
        'CustomHeading1',
        parent=styles['Heading1'],
        fontSize=18,
        textColor=colors.HexColor('#1e40af'),
        spaceAfter=12,
        spaceBefore=20
    )
    
    heading2_style = ParagraphStyle(
        'CustomHeading2',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#3b82f6'),
        spaceAfter=10,
        spaceBefore=15
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['BodyText'],
        fontSize=11,
        alignment=TA_JUSTIFY,
        spaceAfter=12,
        leading=16
    )
    
    bullet_style = ParagraphStyle(
        'BulletStyle',
        parent=styles['BodyText'],
        fontSize=10,
        leftIndent=20,
        spaceAfter=8,
        leading=14
    )
    
    # Title Page with border
    title_data = [[Paragraph(f"<b>{curriculum['subject']}</b>", title_style)]]
    title_table = Table(title_data, colWidths=[6.5*inch])
    title_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 30),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 30),
        ('BOX', (0, 0), (-1, -1), 2, colors.HexColor('#1e40af')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#eff6ff'))
    ]))
    
    story.append(Spacer(1, 1*inch))
    story.append(title_table)
    story.append(Spacer(1, 0.3*inch))
    story.append(Paragraph(f"<b>Curriculum Design Document</b>", styles['Heading2']))
    story.append(Spacer(1, 0.3*inch))
    
    # Metadata table with borders
    metadata_data = [
        ['Grade Level:', curriculum['grade_level']],
        ['Duration:', curriculum['duration']],
        ['Focus Areas:', ', '.join(curriculum['focus_areas'])],
        ['Generated:', datetime.fromisoformat(curriculum['created_at']).strftime('%B %d, %Y')]
    ]
    metadata_table = Table(metadata_data, colWidths=[2*inch, 4.5*inch])
    metadata_table.setStyle(TableStyle([
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#1e40af')),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f5f9')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(metadata_table)
    story.append(PageBreak())
    
    # Course Overview
    curr_data = curriculum['curriculum_data']
    design = curr_data.get('design', {})
    
    story.append(Paragraph("Course Overview", heading1_style))
    course_overview = design.get('course_overview', 'N/A')
    if isinstance(course_overview, dict):
        course_overview = str(course_overview)
    story.append(Paragraph(course_overview, body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Learning Outcomes
    story.append(Paragraph("Learning Outcomes", heading2_style))
    learning_outcomes = design.get('learning_outcomes', [])
    if isinstance(learning_outcomes, list):
        for outcome in learning_outcomes:
            outcome_text = str(outcome) if not isinstance(outcome, str) else outcome
            story.append(Paragraph(f"• {outcome_text}", body_style))
    else:
        story.append(Paragraph(f"• {str(learning_outcomes)}", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Assessment Methods
    story.append(Paragraph("Assessment Methods", heading2_style))
    assessment_methods = design.get('assessment_methods', [])
    if isinstance(assessment_methods, list):
        for method in assessment_methods:
            method_text = str(method) if not isinstance(method, str) else method
            story.append(Paragraph(f"• {method_text}", body_style))
    else:
        story.append(Paragraph(f"• {str(assessment_methods)}", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Teaching Methodologies
    story.append(Paragraph("Teaching Methodologies", heading2_style))
    teaching_methodologies = design.get('teaching_methodologies', [])
    if isinstance(teaching_methodologies, list):
        for method in teaching_methodologies:
            method_text = str(method) if not isinstance(method, str) else method
            story.append(Paragraph(f"• {method_text}", body_style))
    else:
        story.append(Paragraph(f"• {str(teaching_methodologies)}", body_style))
    
    story.append(PageBreak())
    
    # Modules
    story.append(Paragraph("Course Modules", heading1_style))
    
    for idx, module in enumerate(design.get('modules', []), 1):
        module_title = str(module.get('title', 'N/A'))
        module_duration = str(module.get('duration_weeks', 'N/A'))
        module_desc = str(module.get('description', 'N/A'))
        
        story.append(Paragraph(f"Module {idx}: {module_title}", heading2_style))
        story.append(Paragraph(f"<b>Duration:</b> {module_duration}", body_style))
        story.append(Paragraph(f"<b>Description:</b> {module_desc}", body_style))
        
        if module.get('learning_objectives'):
            story.append(Paragraph("<b>Learning Objectives:</b>", body_style))
            objectives = module['learning_objectives']
            if isinstance(objectives, list):
                for obj in objectives:
                    obj_text = str(obj) if not isinstance(obj, str) else obj
                    story.append(Paragraph(f"  • {obj_text}", body_style))
        
        story.append(Spacer(1, 0.2*inch))
    
    # Detailed Lessons
    detailed = curr_data.get('detailed_content', {}).get('detailed_modules', [])
    if detailed:
        story.append(PageBreak())
        story.append(Paragraph("Detailed Lesson Plans", heading1_style))
        
        for module in detailed:
            module_title = str(module.get('module_title', 'N/A'))
            story.append(Paragraph(module_title, heading2_style))
            
            for lesson in module.get('lessons', []):
                lesson_num = str(lesson.get('lesson_number', ''))
                lesson_title = str(lesson.get('lesson_title', ''))
                story.append(Paragraph(
                    f"Lesson {lesson_num}: {lesson_title}",
                    body_style
                ))
                topics = lesson.get('topics', [])
                if isinstance(topics, list):
                    topics_text = ', '.join([str(t) for t in topics])
                else:
                    topics_text = str(topics)
                story.append(Paragraph(f"<b>Topics:</b> {topics_text}", body_style))
                story.append(Paragraph(f"<b>Estimated Time:</b> {str(lesson.get('estimated_time', 'N/A'))}", body_style))
                story.append(Spacer(1, 0.1*inch))
    
    # Industry Trends
    research = curr_data.get('research', {})
    if research.get('trends'):
        story.append(PageBreak())
        story.append(Paragraph("Industry Trends & Modern Tools", heading1_style))
        
        story.append(Paragraph("Current Trends:", heading2_style))
        trends = research.get('trends', [])
        if isinstance(trends, list):
            for trend in trends:
                story.append(Paragraph(f"• {str(trend)}", body_style))
        
        story.append(Spacer(1, 0.2*inch))
        story.append(Paragraph("Recommended Tools:", heading2_style))
        tools = research.get('tools', [])
        if isinstance(tools, list):
            for tool in tools:
                story.append(Paragraph(f"• {str(tool)}", body_style))
    
    # Quality Review
    review = curr_data.get('review', {})
    if review:
        story.append(PageBreak())
        story.append(Paragraph("Curriculum Quality Review", heading1_style))
        story.append(Paragraph(f"<b>Quality Score:</b> {review.get('quality_score', 'N/A')}/10", body_style))
        
        story.append(Paragraph("Strengths:", heading2_style))
        strengths = review.get('strengths', [])
        if isinstance(strengths, list):
            for strength in strengths:
                story.append(Paragraph(f"✓ {str(strength)}", body_style))
        
        story.append(Spacer(1, 0.2*inch))
        story.append(Paragraph("Recommendations:", heading2_style))
        recommendations = review.get('recommendations', [])
        if isinstance(recommendations, list):
            for rec in recommendations:
                story.append(Paragraph(f"→ {str(rec)}", body_style))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    filename = f"{curriculum['subject'].replace(' ', '_')}_{curriculum['grade_level'].replace(' ', '_')}_Curriculum.pdf"
    
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# Include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()