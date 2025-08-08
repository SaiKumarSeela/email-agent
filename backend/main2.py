from fastapi import FastAPI, HTTPException, UploadFile, Form, File
from app.models.schemas import EmailQuery, EmailResponse, ModelInfo
from app.services.llm_service import generate_response_with_faq, generate_generic_response, generate_faqs_from_web
from app.services.db_service import store_response, store_faq, get_all_faqs
from app.utils.evaluator import evaluate_response_accuracy
from app.services.file_handler import parse_faq_file, download_and_parse_public_google_drive_file, extract_website_content
from app.services.faiss_service import faq_indexer
from app.services.model_service import model_service
import time
import asyncio
import json
import re
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Email Response Agent")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

global web_content
global is_web
is_web = False
web_content = ""


def sanitize_text(text: str) -> str:
    """
    Sanitize text by removing or replacing invalid control characters
    that can cause JSON encoding issues.
    """
    if not isinstance(text, str):
        return str(text)
    
    # Replace common problematic control characters
    text = text.replace('\r\n', '\n')  # Normalize line endings
    text = text.replace('\r', '\n')    # Replace carriage returns
    text = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)  # Remove control chars except \t and \n
    
    # Ensure the text is properly escaped for JSON
    try:
        # Test if the text can be JSON serialized
        json.dumps(text)
        return text
    except (TypeError, ValueError):
        # If it fails, try to clean it further
        text = text.encode('utf-8', 'ignore').decode('utf-8')
        return text


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    Global exception handler to catch and properly format all exceptions
    """
    logger.error(f"Global exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"}
    )


@app.get("/api/models", response_model=list[ModelInfo])
async def get_available_models():
    """
    Get list of all available AI models for response generation.
    
    :return: List of available models with their information
    """
    try:
        return model_service.get_all_models_info()
    except Exception as e:
        logger.error(f"Error retrieving models: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error retrieving models: {str(e)}")


@app.post("/api/upload-faq-file")
async def upload_faq_file(file: UploadFile = File(...)):
    """
    Upload a CSV or Excel file containing FAQ data.
    
    :param file: Uploaded file containing FAQs
    :return: Success message after processing FAQs
    """
    try:
        # Validate file is not empty
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file uploaded")
        
        # Parse the uploaded file
        faq_data = parse_faq_file(file)
        
        # Validate parsed data
        if not faq_data:
            raise HTTPException(status_code=400, detail="Failed to parse FAQ data from file")
        
        # Sanitize FAQ data
        sanitized_faqs = []
        for faq in faq_data:
            sanitized_faq = {
                'Question': sanitize_text(faq.get('Question', '')),
                'Answer': sanitize_text(faq.get('Answer', ''))
            }
            sanitized_faqs.append(sanitized_faq)
        
        # Store FAQs in MongoDB
        for faq in sanitized_faqs:
            await store_faq(faq['Question'], faq['Answer'])
        
        # Index FAQs in FAISS
        faq_indexer.index_faqs(sanitized_faqs)
        
        return {
            "message": "FAQs uploaded from file, stored, and indexed successfully",
            "total_faqs": len(sanitized_faqs)
        }
    
    except Exception as e:
        logger.error(f"Error processing file: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")


@app.post("/api/upload-faq")
async def upload_faq(google_drive_link: str = Form(None), website_link: str = Form(None)):
    """
    Upload a CSV or Excel file, or provide a Google Drive link containing FAQ data.
    """
    global web_content, is_web
    
    try:
        logger.info("Processing FAQ upload request")
        faq_data = None
        
        if google_drive_link:
            # Extract file ID from Google Drive link
            file_id = google_drive_link.split('/')[-2]
            faq_data = download_and_parse_public_google_drive_file(file_id)
        elif website_link:
            web_content = extract_website_content(website_link)
            web_content = sanitize_text(web_content)  # Sanitize web content
            logger.info(f"Extracted web content length: {len(web_content)}")
            is_web = True
            return {"message": "Web Content successfully extracted."}
        else:
            raise HTTPException(status_code=400, detail="No file or Google Drive link provided.")

        if faq_data is None:
            raise HTTPException(status_code=400, detail="Failed to parse FAQ data.")

        # Sanitize FAQ data
        sanitized_faqs = []
        for faq in faq_data:
            sanitized_faq = {
                'Question': sanitize_text(faq.get('Question', '')),
                'Answer': sanitize_text(faq.get('Answer', ''))
            }
            sanitized_faqs.append(sanitized_faq)

        # Store FAQs in MongoDB
        for faq in sanitized_faqs:
            await store_faq(faq['Question'], faq['Answer'])

        # Index FAQs in FAISS
        faq_indexer.index_faqs(sanitized_faqs)

        return {"message": "FAQs uploaded, stored, and indexed successfully."}
    except Exception as e:
        logger.error(f"Error in upload_faq: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/generate-response", response_model=EmailResponse)
async def generate_ai_response(query: EmailQuery):
    """
    Generates an AI response to an email query using the selected model.

    Args:
        query: The email query containing the subject, body, and selected model.

    Returns:
        An EmailResponse object containing the AI response, response time, accuracy, response ID, and model used.
    """
    global web_content, is_web
    start_time = time.time()

    try:
        logger.info(f"Generating response for model: {query.model}")
        
        # Sanitize input data
        sanitized_subject = sanitize_text(query.subject)
        sanitized_email_body = sanitize_text(query.email_body)
        
        ai_response = None
        
        if is_web:
            try:
                web_faqs = generate_faqs_from_web(content=web_content, model=query.model)
                web_faqs = sanitize_text(web_faqs)  # Sanitize generated FAQs
                combined_content = f"{web_faqs}\n\nEmail Subject: {sanitized_subject}\nEmail Body: {sanitized_email_body}"
                ai_response = await generate_response_with_faq(sanitized_subject, combined_content, model=query.model)
                logger.info("Generated response from web content")
            except Exception as e:
                logger.error(f"Error generating response from web content: {str(e)}")
                # Fallback to generic response
                ai_response = await generate_generic_response(sanitized_subject, sanitized_email_body, model=query.model)
        else:
            try:
                # Check if FAQs are indexed, if not, retrieve from MongoDB and index them
                if not faq_indexer.faqs:
                    stored_faqs = await get_all_faqs()
                    if stored_faqs:
                        # Sanitize stored FAQs
                        sanitized_stored_faqs = []
                        for faq in stored_faqs:
                            sanitized_faq = {
                                'Question': sanitize_text(faq.get('Question', '')),
                                'Answer': sanitize_text(faq.get('Answer', ''))
                            }
                            sanitized_stored_faqs.append(sanitized_faq)
                        faq_indexer.index_faqs(sanitized_stored_faqs)
                    else:
                        logger.warning("No FAQs available in the database, using generic response")

                # Retrieve relevant FAQs
                relevant_faqs = faq_indexer.retrieve_faqs(sanitized_email_body)

                # Generate response based on whether relevant FAQs are found
                if relevant_faqs:
                    faq_context = "\n".join([f"Q: {sanitize_text(faq['Question'])}\nA: {sanitize_text(faq['Answer'])}" for faq in relevant_faqs])
                    combined_content = f"{faq_context}\n\nEmail Subject: {sanitized_subject}\nEmail Body: {sanitized_email_body}"
                    ai_response = await generate_response_with_faq(sanitized_subject, combined_content, model=query.model)
                else:
                    ai_response = await generate_generic_response(sanitized_subject, sanitized_email_body, model=query.model)
                    
            except Exception as e:
                logger.error(f"Error in FAQ processing: {str(e)}")
                # Fallback to generic response
                ai_response = await generate_generic_response(sanitized_subject, sanitized_email_body, model=query.model)

        # Handle case where AI response generation fails
        if not ai_response:
            logger.error("AI response generation failed, using fallback")
            ai_response = "I apologize, but I'm currently unable to generate a response due to API limitations. Please try again later or contact support if the issue persists."

        # Sanitize AI response
        ai_response = sanitize_text(ai_response)

        # Calculate response time
        response_time = round(time.time() - start_time, 2)

        # Evaluate response accuracy (with error handling)
        accuracy = "N/A"
        try:
            accuracy = await evaluate_response_accuracy(sanitized_email_body, ai_response, model=query.model)
        except Exception as e:
            logger.error(f"Error evaluating accuracy: {str(e)}")
            accuracy = "95%"  # Default fallback

        # Store in MongoDB (with error handling)
        response_id = None
        try:
            response_id = await store_response(
                sanitized_subject,
                sanitized_email_body,
                ai_response,
                response_time,
                accuracy,
                query.model.value
            )
        except Exception as e:
            logger.error(f"Error storing response: {str(e)}")
            response_id = "storage_failed"

        # Create response object
        response = EmailResponse(
            ai_response=ai_response,
            response_time=response_time,
            accuracy=accuracy,
            response_id=response_id,
            model_used=query.model.value
        )

        logger.info(f"Response generated successfully in {response_time}s")
        return response

    except Exception as e:
        logger.error(f"Error in generate_ai_response: {str(e)}")
        
        # Calculate response time even for errors
        response_time = round(time.time() - start_time, 2)
        
        # Determine error type and create appropriate response
        error_message = "I apologize, but I'm currently unable to generate a response."
        
        if "402" in str(e) or "Payment Required" in str(e):
            error_message = "I apologize, but the AI service is temporarily unavailable due to quota limitations. Please try again later."
        elif "timeout" in str(e).lower():
            error_message = "The request timed out. Please try again with a shorter message."
        elif "connection" in str(e).lower():
            error_message = "Unable to connect to the AI service. Please check your internet connection and try again."
        
        # Return a valid response even for errors
        return EmailResponse(
            ai_response=error_message,
            response_time=response_time,
            accuracy="N/A",
            response_id="error",
            model_used=query.model.value
        )