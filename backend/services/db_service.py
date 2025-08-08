import urllib.parse
import motor.motor_asyncio
from datetime import datetime
from bson import ObjectId
from app.config import MONGODB_URL, DB_NAME
import random

# Define username and password for MongoDB Atlas
username = "shivankumar"
password = "Shivan123"


# Escape the username and password for URL safety
escaped_username = urllib.parse.quote_plus(username)
escaped_password = urllib.parse.quote_plus(password)

# MongoDB Atlas Connection URI
MONGODB_ATLAS_URL = f"mongodb+srv://{escaped_username}:{escaped_password}@cluster0.veyqf.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"


# Connect to MongoDB Atlas
client = motor.motor_asyncio.AsyncIOMotorClient(MONGODB_ATLAS_URL)
db = client[DB_NAME]

# Define collections
responses_collection = db["email_responses"]
faqs_collection = db["store_faqs"]
customer_emails_collection = db["customer_emails"]
campaigns_collection = db["campaigns"]

async def store_faq(question, answer):
    """Stores the FAQ in MongoDB Atlas."""
    faqs_doc = {
        "question": question,
        "answer": answer,
        "timestamp": datetime.utcnow()
    }
    result = await faqs_collection.insert_one(faqs_doc)
    return str(result.inserted_id)


async def store_response(subject, email_body, ai_response, response_time, accuracy, model_used=None):
    """Stores the AI response in MongoDB Atlas."""
    response_doc = {
        "subject": subject,
        "email_body": email_body,
        "ai_response": ai_response,
        "response_time": response_time,
        "accuracy": accuracy,
        "model_used": model_used,
        "timestamp": datetime.utcnow()
    }
    result = await responses_collection.insert_one(response_doc)
    return str(result.inserted_id)

async def store_customer_email(subject, email_body, campaignId=None):
    """Stores a customer email in MongoDB Atlas with a unique ID and campaignId."""
    customer_email_doc = {
        "subject": subject,
        "email_body": email_body,
        "campaignId": campaignId if campaignId else None,
        "is_responded": False,
        "created_at": datetime.utcnow(),
        "processed_at": None,
        "ai_response": None,
        "response_time": None,
        "accuracy": None,
        "model_used": None
    }
    result = await customer_emails_collection.insert_one(customer_email_doc)
    return str(result.inserted_id)

async def get_next_unresponded_email():
    """Retrieves the next unresponded customer email from MongoDB Atlas."""
    # Find the oldest unresponded email
    email_doc = await customer_emails_collection.find_one(
        {"is_responded": False},
        sort=[("created_at", 1)]  # Sort by creation time, oldest first
    )
    return email_doc

async def mark_email_as_responded(email_id, ai_response, response_time, accuracy, model_used):
    """Marks a customer email as responded and stores the AI response."""
    update_doc = {
        "is_responded": True,
        "processed_at": datetime.utcnow(),
        "ai_response": ai_response,
        "response_time": response_time,
        "accuracy": accuracy,
        "model_used": model_used
    }
    # Convert string email_id to ObjectId
    object_id = ObjectId(email_id)
    result = await customer_emails_collection.update_one(
        {"_id": object_id},
        {"$set": update_doc}
    )
    return result.modified_count > 0

async def get_customer_email_stats():
    """Gets statistics about customer emails."""
    total_emails = await customer_emails_collection.count_documents({})
    unresponded_emails = await customer_emails_collection.count_documents({"is_responded": False})
    responded_emails = await customer_emails_collection.count_documents({"is_responded": True})
    
    return {
        "total_emails": total_emails,
        "unresponded_emails": unresponded_emails,
        "responded_emails": responded_emails
    }

async def clean_collection(collection_name):
    """Deletes all documents from the specified collection in MongoDB Atlas."""
    collection = db[collection_name]
    result = await collection.delete_many({})
    return result.deleted_count

async def get_all_faqs():
    """Retrieve all FAQs from MongoDB Atlas."""
    faqs_cursor = faqs_collection.find({})
    faqs = await faqs_cursor.to_list(length=None)
    return [{"Question": faq["question"], "Answer": faq["answer"]} for faq in faqs]

async def get_sent_emails_from_db():
    """Retrieve all sent emails from MongoDB Atlas."""
    try:
        # Find all emails that have been responded to (sent)
        sent_emails_cursor = customer_emails_collection.find(
            {"is_responded": True},
            sort=[("processed_at", -1)]  # Sort by processed time, newest first
        )
        sent_emails = await sent_emails_cursor.to_list(length=None)
        
        # Format the emails for API response
        formatted_emails = []
        for email in sent_emails:
            formatted_email = {
                "id": str(email["_id"]),
                "subject": email["subject"],
                "customer_email": email["email_body"],
                "ai_response": email.get("ai_response", ""),
                "response_time": email.get("response_time", 0),
                "accuracy": email.get("accuracy", 0),
                "model_used": email.get("model_used", "Unknown"),
                "created_at": email["created_at"].isoformat() if email.get("created_at") else None,
                "sent_at": email["processed_at"].isoformat() if email.get("processed_at") else None,
                "status": "sent"
            }
            formatted_emails.append(formatted_email)
        
        return formatted_emails
    except Exception as e:
        print(f"Error retrieving sent emails: {str(e)}")
        return []

async def generate_unique_campaignid():
    """Generate a unique 4-digit campaign ID as a string."""
    while True:
        campaignid = f"{random.randint(0, 9999):04d}"
        exists = await campaigns_collection.find_one({"campaignid": campaignid})
        if not exists:
            return campaignid

async def store_campaign(title, description, sector):
    """Stores a campaign in MongoDB Atlas with a unique 4-digit campaignid."""
    campaignid = await generate_unique_campaignid()
    campaign_doc = {
        "campaignid": campaignid,
        "title": title,
        "description": description,
        "sector": sector,
        "timestamp": datetime.utcnow()
    }
    result = await campaigns_collection.insert_one(campaign_doc)
    return campaignid

async def get_campaigns_by_sector(sector):
    """Retrieve all campaigns for a specific sector from MongoDB Atlas."""
    cursor = campaigns_collection.find({"sector": sector})
    campaigns = await cursor.to_list(length=None)
    return campaigns

async def get_all_campaigns():
    """Retrieve all campaigns from MongoDB Atlas."""
    cursor = campaigns_collection.find({})
    campaigns = await cursor.to_list(length=None)
    return campaigns

async def get_next_unresponded_email_by_campaign(campaignId):
    """Retrieves the next unresponded customer email for a specific campaignId from MongoDB Atlas."""
    query = {"is_responded": False, "campaignId": campaignId}
    email_doc = await customer_emails_collection.find_one(
        query,
        sort=[("created_at", 1)]
    )
    return email_doc

async def get_campaign_by_id(campaignId):
    """Retrieve a campaign document by its 4-digit campaignId."""
    return await campaigns_collection.find_one({"campaignid": campaignId})

if __name__ == "__main__":
    import asyncio

    async def main():
        deleted_count = await clean_collection("store_faqs")
        print(f"Cleaned Successfully, {deleted_count} documents deleted.")

    asyncio.run(main())