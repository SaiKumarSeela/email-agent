from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List
from enum import Enum
from datetime import datetime

class ModelType(str, Enum):
    """Local model types for email response generation"""
    QWEN_2_5_1_5B = "Qwen/Qwen2.5-1.5B-Instruct"  # ~1.8GB - Qwen2.5 1.5B Instruct for balanced performance
    SMOLLM2_1_7B = "HuggingFaceTB/SmolLM2-1.7B"   # ~1.7GB - SmolLM2 1.7B for minimal resources
    META_LLAMA_3_2_1B_INSTRUCT = "meta-llama/Llama-3.2-1B-Instruct"  # ~1.1GB - Meta Llama 3.2 1B Instruct for fast responses
    TINYLLAMA_CHAT = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"  # ~2.2GB - TinyLlama for best quality

class CustomerEmail(BaseModel):
    """Schema for storing customer emails"""
    subject: str = Field(..., description="Email subject")
    email_body: str = Field(..., description="Email body content")
    campaignId: Optional[str] = Field(default=None, description="4-digit campaign ID or null if unassigned")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "subject": "Product Inquiry",
                "email_body": "Hello, I am interested in purchasing the XYZ Smartwatch. Can you confirm if it's available in stock and provide details on the delivery time?",
                "campaignId": "1234"
            }
        }
    }

class CustomerEmailResponse(BaseModel):
    """Response for customer email storage"""
    email_id: str = Field(..., description="Unique ID of the stored email")
    message: str = Field(..., description="Success message")
    timestamp: datetime = Field(..., description="When the email was stored")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "email_id": "65f3c1xxxxxxxxxxxx",
                "message": "Customer email stored successfully",
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }
    }

class ProcessedEmailResponse(BaseModel):
    """Response for processed customer email"""
    email_id: str = Field(..., description="ID of the processed email")
    subject: str = Field(..., description="Original email subject")
    email_body: str = Field(..., description="Original email body")
    ai_response: str = Field(..., description="Generated AI response")
    response_time: float = Field(..., description="Time taken to generate response")
    accuracy: int = Field(..., ge=1, le=5, description="Response accuracy rating")
    model_used: str = Field(..., description="Model used for response generation")
    processed_at: datetime = Field(..., description="When the email was processed")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "email_id": "65f3c1xxxxxxxxxxxx",
                "subject": "Product Inquiry",
                "email_body": "Hello, I am interested in purchasing the XYZ Smartwatch...",
                "ai_response": "Thank you for your interest in the XYZ Smartwatch! Yes, the product is currently in stock...",
                "response_time": 1.45,
                "accuracy": 4,
                "model_used": "Qwen/Qwen2.5-1.5B-Instruct",
                "processed_at": "2024-01-15T10:30:00Z"
            }
        }
    }

class ProcessCustomerEmailRequest(BaseModel):
    """Request for processing customer email"""
    model: Optional[ModelType] = Field(
        default=ModelType.QWEN_2_5_1_5B,
        description="AI model to use for response generation"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "model": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class EmailQuery(BaseModel):
    subject: str
    email_body: str
    model: Optional[ModelType] = Field(
        default=ModelType.QWEN_2_5_1_5B, 
        description="AI model to use for response generation (local models only)"
    )
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "subject": "Inquiry About Product Availability",
                "email_body": "Hello, I am interested in purchasing the XYZ Smartwatch. Can you confirm if it's available in stock and provide details on the delivery time?",
                "model": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class EmailResponse(BaseModel):
    ai_response: str
    response_time: float
    accuracy: int = Field(..., ge=1, le=5)
    response_id: str
    model_used: str
    model_info: Optional[dict] = Field(default=None, description="Information about the model used")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "ai_response": "Hello, thank you for your interest in the XYZ Smartwatch! Yes, the product is currently in stock. Standard delivery takes 3-5 business days, while express shipping takes 1-2 business days. Let us know if you need further assistance.",
                "response_time": 1.45,
                "accuracy": 4,
                "response_id": "65f3c1xxxxxxxxxxxx",
                "model_used": "Qwen/Qwen2.5-1.5B-Instruct",
                "model_info": {
                    "display_name": "Qwen2.5 1.5B Instruct",
                    "provider": "local",
                    "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)"
                }
            }
        }
    }

class FeedbackModel(BaseModel):
    response_id: Optional[str] = Field(default=None, description="ID of the response being rated")
    user_rating: int = Field(..., ge=1, le=5, description="Rating from 1 (poor) to 5 (excellent)")
    comments: Optional[str] = Field(default=None, description="Optional feedback comments")
    model_used: Optional[str] = Field(default=None, description="Model that generated the response")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "response_id": "65f3c1xxxxxxxxxxxx",
                "user_rating": 4,
                "comments": "Good response but could be more detailed",
                "model_used": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class ModelInfo(BaseModel):
    name: str = Field(..., description="Technical model name")
    display_name: str = Field(..., description="User-friendly display name")
    provider: str = Field(..., description="Model provider (local for downloaded models)")
    description: str = Field(..., description="Model description including size and capabilities")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "name": "Qwen/Qwen2.5-1.5B-Instruct",
                "display_name": "Qwen2.5 1.5B Instruct",
                "provider": "local",
                "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)"
            }
        }
    }

class ModelListResponse(BaseModel):
    """Response containing list of available models"""
    models: List[ModelInfo] = Field(..., description="List of available models")
    total_models: int = Field(..., description="Total number of available models")
    recommended_model: Optional[ModelInfo] = Field(default=None, description="Recommended model for general use")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "models": [
                    {
                        "name": "Qwen/Qwen2.5-1.5B-Instruct",
                        "display_name": "Qwen2.5 1.5B Instruct",
                        "provider": "local",
                        "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)"
                    }
                ],
                "total_models": 4,
                "recommended_model": {
                    "name": "Qwen/Qwen2.5-1.5B-Instruct",
                    "display_name": "Qwen2.5 1.5B Instruct",
                    "provider": "local",
                    "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)"
                }
            }
        }
    }

class FAQQuery(BaseModel):
    """Request for FAQ extraction from web content"""
    url: Optional[str] = Field(default=None, description="URL to extract FAQs from")
    content: Optional[str] = Field(default=None, description="Direct content to extract FAQs from")
    model: Optional[ModelType] = Field(default=ModelType.QWEN_2_5_1_5B, description="Model to use for FAQ extraction")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "url": "https://example.com/faq",
                "content": "Q: What is your return policy? A: We accept returns within 30 days...",
                "model": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class FAQResponse(BaseModel):
    """Response containing extracted FAQs"""
    faqs: str = Field(..., description="Extracted FAQs in formatted text")
    extraction_time: float = Field(..., description="Time taken to extract FAQs")
    model_used: str = Field(..., description="Model used for extraction")
    source: Optional[str] = Field(default=None, description="Source URL or 'direct_content'")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "faqs": "Question: What is your return policy?\nAnswer: We accept returns within 30 days of purchase...",
                "extraction_time": 2.1,
                "model_used": "Qwen/Qwen2.5-1.5B-Instruct",
                "source": "https://example.com/faq"
            }
        }
    }

class BatchEmailQuery(BaseModel):
    """Request for batch email processing"""
    emails: List[EmailQuery] = Field(..., description="List of emails to process")
    model: Optional[ModelType] = Field(default=ModelType.QWEN_2_5_1_5B, description="Model to use for all emails")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "emails": [
                    {
                        "subject": "Product Inquiry",
                        "email_body": "Hello, I need information about your products."
                    },
                    {
                        "subject": "Support Request", 
                        "email_body": "I'm having trouble with my recent order."
                    }
                ],
                "model": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class BatchEmailResponse(BaseModel):
    """Response for batch email processing"""
    responses: List[EmailResponse] = Field(..., description="List of generated responses")
    total_processed: int = Field(..., description="Total number of emails processed")
    total_time: float = Field(..., description="Total processing time")
    average_time: float = Field(..., description="Average time per email")
    model_used: str = Field(..., description="Model used for processing")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "responses": [
                    {
                        "ai_response": "Thank you for your inquiry...",
                        "response_time": 1.2,
                        "accuracy": 4,
                        "response_id": "batch_001",
                        "model_used": "Qwen/Qwen2.5-1.5B-Instruct"
                    }
                ],
                "total_processed": 2,
                "total_time": 2.8,
                "average_time": 1.4,
                "model_used": "Qwen/Qwen2.5-1.5B-Instruct"
            }
        }
    }

class SystemStatus(BaseModel):
    """System status information"""
    status: str = Field(..., description="System status (online/offline/maintenance)")
    available_models: int = Field(..., description="Number of available models")
    loaded_models: int = Field(..., description="Number of currently loaded models")
    memory_usage: Optional[dict] = Field(default=None, description="Memory usage information")
    uptime: Optional[float] = Field(default=None, description="System uptime in seconds")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "online",
                "available_models": 4,
                "loaded_models": 2,
                "memory_usage": {
                    "total_mb": 8192,
                    "used_mb": 3072,
                    "free_mb": 5120
                },
                "uptime": 3600.5
            }
        }
    }

# Model recommendation enums
class UseCase(str, Enum):
    """Use case types for model recommendations"""
    GENERAL = "general"
    FAST = "fast"
    QUALITY = "quality"
    BALANCED = "balanced"
    MINIMAL = "minimal"

class ModelRecommendation(BaseModel):
    """Model recommendation based on use case"""
    use_case: UseCase = Field(..., description="Use case for recommendation")
    recommended_model: ModelInfo = Field(..., description="Recommended model")
    reason: str = Field(..., description="Reason for recommendation")
    alternatives: List[ModelInfo] = Field(default=[], description="Alternative models")
    
    model_config = {
        "json_schema_extra": {
            "example": {
                "use_case": "quality",
                "recommended_model": {
                    "name": "Qwen/Qwen2.5-1.5B-Instruct",
                    "display_name": "Qwen2.5 1.5B Instruct",
                    "provider": "local",
                    "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)"
                },
                "reason": "Best quality responses for email generation with good performance",
                "alternatives": []
            }
        }
    }

class CampaignBase(BaseModel):
    title: str = Field(..., description="Campaign title")
    description: str = Field(..., description="Detailed campaign content")
    sector: str = Field(..., description="Sector, e.g., healthcare, banking, supply_chain")

class CampaignCreate(CampaignBase):
    pass

class CampaignResponse(CampaignBase):
    campaignid: str = Field(..., description="Unique campaign ID")

    class Config:
        orm_mode = True