from fastapi import FastAPI, HTTPException, UploadFile, Form, File, BackgroundTasks
from pydantic import BaseModel
from app.models.schemas import EmailQuery, EmailResponse, ModelInfo, ModelType, CustomerEmail, CustomerEmailResponse, ProcessedEmailResponse, ProcessCustomerEmailRequest, CampaignCreate, CampaignResponse
from app.services.llm_service import generate_response_with_faq, generate_generic_response, generate_faqs_from_web
from app.services.db_service import store_response, store_faq, get_all_faqs, store_customer_email, get_next_unresponded_email, mark_email_as_responded, get_customer_email_stats, get_sent_emails_from_db, store_campaign, get_campaigns_by_sector, get_all_campaigns, get_next_unresponded_email_by_campaign, get_campaign_by_id
from app.utils.evaluator import evaluate_response_accuracy
from app.services.file_handler import parse_faq_file, download_and_parse_public_google_drive_file, extract_website_content
from app.services.faiss_service import faq_indexer, campaign_indexer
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
from datetime import datetime
import uvicorn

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


@app.post("/api/store-customer-email", response_model=CustomerEmailResponse)
async def store_customer_email_endpoint(customer_email: CustomerEmail):
    """
    Stores a customer email in MongoDB with a unique ID.
    
    Args:
        customer_email: The customer email containing subject and body.
        
    Returns:
        A CustomerEmailResponse object containing the email ID and success message.
    """
    try:
        logger.info("Storing customer email")
        
        # Sanitize input data
        sanitized_subject = sanitize_text(customer_email.subject)
        sanitized_email_body = sanitize_text(customer_email.email_body)
        campaign_id = customer_email.campaignId if hasattr(customer_email, 'campaignId') else None
        
        # Store the customer email
        email_id = await store_customer_email(sanitized_subject, sanitized_email_body, campaign_id)
        
        logger.info(f"Customer email stored successfully with ID: {email_id}")
        
        return CustomerEmailResponse(
            email_id=email_id,
            message="Customer email stored successfully",
            timestamp=datetime.utcnow()
        )
        
    except Exception as e:
        logger.error(f"Error storing customer email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error storing customer email: {str(e)}")


@app.get("/api/customer-email-stats")
async def get_customer_email_statistics():
    """
    Gets statistics about customer emails in the system.
    
    Returns:
        Statistics about total, responded, and unresponded emails.
    """
    try:
        stats = await get_customer_email_stats()
        return stats
    except Exception as e:
        logger.error(f"Error getting customer email stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting customer email stats: {str(e)}")


@app.get("/api/unresponded-emails")
async def get_unresponded_emails():
    """
    Gets the next unresponded customer email for display.
    
    Returns:
        The next unresponded email or null if none available.
    """
    try:
        email_doc = await get_next_unresponded_email()
        if not email_doc:
            return {"email": None, "message": "No unresponded emails available"}
        
        return {
            "email": {
                "id": str(email_doc["_id"]),
                "subject": email_doc["subject"],
                "email_body": email_doc["email_body"],
                "created_at": email_doc["created_at"].isoformat() if email_doc.get("created_at") else None
            },
            "message": "Email retrieved successfully"
        }
    except Exception as e:
        logger.error(f"Error getting unresponded email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting unresponded email: {str(e)}")


@app.get("/api/unresponded-emails-by-campaign")
async def get_unresponded_emails_by_campaign(campaignId: str):
    """
    Gets the next unresponded customer email for a specific campaignId.
    """
    try:
        email_doc = await get_next_unresponded_email_by_campaign(campaignId)
        if not email_doc:
            return {"email": None, "message": "No unresponded emails available for this campaign"}
        return {
            "email": {
                "id": str(email_doc["_id"]),
                "subject": email_doc["subject"],
                "email_body": email_doc["email_body"],
                "campaignId": email_doc.get("campaignId"),
                "created_at": email_doc["created_at"].isoformat() if email_doc.get("created_at") else None
            },
            "message": "Email retrieved successfully"
        }
    except Exception as e:
        logger.error(f"Error getting unresponded email by campaign: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting unresponded email by campaign: {str(e)}")


@app.get("/api/sent-emails")
async def get_sent_emails():
    """
    Gets all emails that have been sent to customers.
    
    Returns:
        List of sent emails with their details.
    """
    try:
        sent_emails = await get_sent_emails_from_db()
        return {
            "sent_emails": sent_emails,
            "total_sent": len(sent_emails),
            "message": "Sent emails retrieved successfully"
        }
    except Exception as e:
        logger.error(f"Error getting sent emails: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting sent emails: {str(e)}")


@app.post("/api/process-customer-email", response_model=ProcessedEmailResponse)
async def process_customer_email(request: ProcessCustomerEmailRequest):
    """
    Processes the next unresponded customer email from the queue.
    
    Args:
        request: The request containing the model to use for response generation.
        
    Returns:
        A ProcessedEmailResponse object containing the processed email details.
    """
    global web_content, is_web
    start_time = time.time()
    
    try:
        logger.info(f"Processing customer email with model: {request.model}")
        
        # Get the next unresponded email
        email_doc = await get_next_unresponded_email()
        
        if not email_doc:
            raise HTTPException(status_code=404, detail="No unresponded emails found in the queue")
        
        email_id = str(email_doc["_id"])
        subject = email_doc["subject"]
        email_body = email_doc["email_body"]
        campaign_id = email_doc.get("campaignId")
        
        logger.info(f"Processing email ID: {email_id}")
        
        # If campaignId is present, use ONLY the campaign description as context for the LLM, and do NOT append FAQ or other context. Ensure the combined_content for generate_response_with_faq is just the campaign description, subject, and email body. Remove any FAQ or fallback context logic in this case.
        campaign_context = None
        if campaign_id:
            campaign_doc = await get_campaign_by_id(campaign_id)
            if campaign_doc:
                campaign_context = campaign_doc.get("description", "")
        ai_response = None
        if campaign_context:
            # Use only campaign description as context, do NOT append FAQ or other context
            combined_content = f"{campaign_context}\n\nEmail Subject: {subject}\nEmail Body: {email_body}"
            print(f"LLM Prompt Sent:\n{combined_content}")
            ai_response = await generate_response_with_faq(subject, combined_content, model=request.model)
            print(f"Raw LLM output: {ai_response}")
        else:
            # Check if FAQs are indexed, if not, retrieve from MongoDB and index them
            if not faq_indexer.faqs:
                stored_faqs = await get_all_faqs()
                if stored_faqs:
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
            relevant_faqs = faq_indexer.retrieve_faqs(email_body)

            # Deduplicate and limit FAQ entries
            unique_faqs = []
            seen_qas = set()
            for faq in relevant_faqs:
                qa_pair = (faq['Question'].strip(), faq['Answer'].strip())
                if qa_pair not in seen_qas:
                    unique_faqs.append(faq)
                    seen_qas.add(qa_pair)
                if len(unique_faqs) >= 3:
                    break

            # Generate response based on whether relevant FAQs are found
            if unique_faqs:
                faq_context = "\n".join([f"Q: {sanitize_text(faq['Question'])}\nA: {sanitize_text(faq['Answer'])}" for faq in unique_faqs])
                combined_content = f"{faq_context}\n\nEmail Subject: {subject}\nEmail Body: {email_body}"
                ai_response = await generate_response_with_faq(subject, combined_content, model=request.model)
            else:
                ai_response = await generate_generic_response(subject, email_body, model=request.model)
                    
        # Handle case where AI response generation fails
        if not ai_response:
            logger.error("AI response generation failed, using fallback")
            ai_response = "I apologize, but I'm currently unable to generate a response due to API limitations. Please try again later or contact support if the issue persists."

        # Sanitize AI response
        ai_response = sanitize_text(ai_response)
        if not isinstance(ai_response, str):
            ai_response = str(ai_response)

        # Calculate response time
        response_time = round(time.time() - start_time, 2)

        # Evaluate response accuracy
        accuracy = 3
        try:
            accuracy = await evaluate_response_accuracy(email_body, ai_response, model=request.model)
        except Exception as e:
            logger.error(f"Error evaluating accuracy: {str(e)}")
            accuracy = 3

        # Mark the email as responded
        success = await mark_email_as_responded(email_id, ai_response, response_time, accuracy, request.model.value)
        
        if not success:
            logger.error(f"Failed to mark email {email_id} as responded")
            raise HTTPException(status_code=500, detail="Failed to update email status")

        logger.info(f"Customer email {email_id} processed successfully in {response_time}s")
        
        return ProcessedEmailResponse(
            email_id=email_id,
            subject=subject,
            email_body=email_body,
            ai_response=ai_response,
            response_time=response_time,
            accuracy=accuracy,
            model_used=request.model.value,
            processed_at=datetime.utcnow()
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing customer email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing customer email: {str(e)}")


class SendEmailRequest(BaseModel):
    email_id: str
    response_content: str

@app.post("/api/send-email")
async def send_email_response(request: SendEmailRequest):
    """
    Sends the generated response email to the customer.
    
    Args:
        request: The request containing email_id and response_content.
        
    Returns:
        Success message after sending the email.
    """
    try:
        logger.info(f"Sending email response for email ID: {request.email_id}")
        
        # For now, we'll simulate sending the email
        # In a real implementation, you would integrate with an email service
        # like Gmail API, SendGrid, or SMTP
        
        # Update the email status to indicate it was sent
        success = await mark_email_as_responded(request.email_id, request.response_content, 0, 0, "manual_send")
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to update email status")
        
        logger.info(f"Email response sent successfully for email ID: {request.email_id}")
        
        return {
            "message": "Email sent successfully",
            "email_id": request.email_id,
            "sent_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error sending email: {str(e)}")


@app.post("/api/generate-response", response_model=EmailResponse)
async def generate_ai_response(query: EmailQuery):
    """
    Generates an AI response to an email query using the selected model.
    This endpoint is for direct email processing (not from the customer email queue).
    For processing queued customer emails, use /api/process-customer-email instead.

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
        
        # Retrieve relevant campaigns using vector search
        try:
            relevant_campaigns = campaign_indexer.retrieve_campaigns(sanitized_email_body, top_k=3)
        except Exception as e:
            logger.warning(f"No relevant campaigns found in vector search: {e}")
            relevant_campaigns = []
        # Deduplicate and build campaign context
        unique_campaigns = []
        seen_desc = set()
        for c in relevant_campaigns:
            desc = c["description"].strip()
            if desc not in seen_desc:
                unique_campaigns.append(c)
                seen_desc.add(desc)
            if len(unique_campaigns) >= 3:
                break
        if unique_campaigns:
            campaign_context = "\n".join([c["description"] for c in unique_campaigns])
        else:
            # Fallback: include all campaigns if vector search fails
            all_campaigns = await get_all_campaigns()
            if all_campaigns:
                campaign_context = "\n".join([c["description"] for c in all_campaigns])

        ai_response = None
        
        if is_web:
            try:
                web_faqs = generate_faqs_from_web(content=web_content, model=query.model)
                web_faqs = sanitize_text(web_faqs)  # Sanitize generated FAQs
                combined_content = f"{campaign_context}\n{web_faqs}\n\nEmail Subject: {sanitized_subject}\nEmail Body: {sanitized_email_body}"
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

                # Deduplicate and limit FAQ entries
                unique_faqs = []
                seen_qas = set()
                for faq in relevant_faqs:
                    qa_pair = (faq['Question'].strip(), faq['Answer'].strip())
                    if qa_pair not in seen_qas:
                        unique_faqs.append(faq)
                        seen_qas.add(qa_pair)
                    if len(unique_faqs) >= 3:
                        break

                # Generate response based on whether relevant FAQs are found
                if unique_faqs:
                    faq_context = "\n".join([f"Q: {sanitize_text(faq['Question'])}\nA: {sanitize_text(faq['Answer'])}" for faq in unique_faqs])
                    combined_content = f"{campaign_context}\n{faq_context}\n\nEmail Subject: {sanitized_subject}\nEmail Body: {sanitized_email_body}"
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
        # Ensure ai_response is a string (avoid object/array)
        if not isinstance(ai_response, str):
            ai_response = str(ai_response)

        # Print the generated response to the terminal for logging
        print(f"Generated AI response: {ai_response}")

        # Calculate response time
        response_time = round(time.time() - start_time, 2)

        # Evaluate response accuracy (with error handling)
        accuracy = 3
        try:
            accuracy = await evaluate_response_accuracy(sanitized_email_body, ai_response, model=query.model)
        except Exception as e:
            logger.error(f"Error evaluating accuracy: {str(e)}")
            accuracy = 3  # Default fallback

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

        # Get model info
        model_info = None
        try:
            model_info = model_service.get_model_info(query.model).dict()
        except Exception as e:
            logger.error(f"Error getting model info: {str(e)}")
            model_info = None

        # Create response object
        response = EmailResponse(
            ai_response=ai_response,
            response_time=response_time,
            accuracy=accuracy,
            response_id=response_id,
            model_used=query.model.value,
            model_info=model_info
        )

        logger.info(f"Response generated successfully in {response_time}s")
        return response

    except Exception as e:
        logger.error(f"Error in generate_ai_response: {str(e)}")
        
        # Calculate response time even for errors
        response_time = round(time.time() - start_time, 2)
        
        # Determine error type and create appropriate response
        error_message = "I apologize, but I'm currently unable to generate a response."
        accuracy = 1
        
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
            accuracy=accuracy,
            response_id="error",
            model_used=query.model.value,
            model_info=None
        )

# --- Campaign indexing on startup ---
@app.on_event("startup")
async def index_campaigns_on_startup():
    from app.services.db_service import get_all_campaigns
    campaigns = await get_all_campaigns()
    if campaigns:
        campaign_indexer.index_campaigns(campaigns)
        logger.info(f"Indexed {len(campaigns)} campaigns in FAISS on startup.")
    else:
        logger.info("No campaigns to index on startup.")

# --- PATCH upload_campaign endpoint to re-index after upload ---
@app.post("/api/upload-campaign", response_model=CampaignResponse)
async def upload_campaign(campaign: CampaignCreate, background_tasks: BackgroundTasks):
    """
    Upload a new campaign (title, description, sector).
    """
    try:
        campaignid = await store_campaign(campaign.title, campaign.description, campaign.sector)
        # Immediately add the new campaign to the FAISS vector index
        new_campaign = {
            "campaignid": campaignid,
            "title": campaign.title,
            "description": campaign.description,
            "sector": campaign.sector,
            "timestamp": datetime.utcnow()
        }
        # Add to in-memory list and reindex just this campaign
        if hasattr(campaign_indexer, 'campaigns') and hasattr(campaign_indexer, 'index'):
            # Add to the in-memory campaigns list
            campaign_indexer.campaigns.append(new_campaign)
            # Add the new embedding to the FAISS index
            from app.services.faiss_service import model as embedding_model
            import numpy as np
            embedding = embedding_model.encode([campaign.description])
            campaign_indexer.index.add(np.array(embedding))
        else:
            # Fallback: full reindex in background
            async def reindex():
                campaigns = await get_all_campaigns()
                if campaigns:
                    campaign_indexer.index_campaigns(campaigns)
                    logger.info(f"Re-indexed {len(campaigns)} campaigns after upload.")
            background_tasks.add_task(reindex)
        return CampaignResponse(
            campaignid=campaignid,
            title=campaign.title,
            description=campaign.description,
            sector=campaign.sector
        )
    except Exception as e:
        logger.error(f"Error uploading campaign: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error uploading campaign: {str(e)}")

@app.get("/api/campaigns", response_model=list[CampaignResponse])
async def get_campaigns(sector: str = None):
    """
    Get all campaigns, or filter by sector if provided.
    """
    try:
        if sector:
            campaigns = await get_campaigns_by_sector(sector)
        else:
            campaigns = await get_all_campaigns()
        # Convert MongoDB docs to CampaignResponse
        return [CampaignResponse(
            campaignid=c["campaignid"],
            title=c["title"],
            description=c["description"],
            sector=c["sector"]
        ) for c in campaigns]
    except Exception as e:
        logger.error(f"Error fetching campaigns: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching campaigns: {str(e)}")



if __name__ == '__main__':
    uvicorn.run("app:app", host="0.0.0.0", port=8002, reload=True)