# Local model implementation using Hugging Face transformers
from app.services.model_service import model_service
from app.models.schemas import ModelType

async def generate_response_with_faq(subject: str, combined_content: str, model: ModelType = ModelType.QWEN_2_5_1_5B) -> str:
    """Generate AI response using local Hugging Face model with FAQ context"""
    try:
        # Create context-aware prompt based on model
        if model == ModelType.TINYLLAMA_CHAT:
            # Shorter, more focused prompt for TinyLlama
            prompt = f"""<|user|>
You are an AI assistant for a company. Your task is to respond to customer emails professionally and accurately.

Email Subject: {subject}
Context: {combined_content[:800]}...

Please write a concise, helpful, friendly, and professional response to this email.
<|assistant|>"""
        else:
            # Enhanced prompt for other models
            prompt = f"""You are an AI assistant for a company. Your task is to respond to customer emails professionally and accurately.

Email Subject: {subject}
Context: {combined_content}

Please write a concise, helpful, friendly, and professional response to this email."""

        messages = [{"role": "user", "content": prompt}]
        response = model_service.generate_response(model, messages)
        
        # Post-process response to ensure it's complete and appropriate
        response = _clean_response(response, model)
        return response
        
    except Exception as e:
        print(f"Error generating response: {e}")
        return "Thank you for contacting us. We have received your message and will get back to you shortly with a detailed response."


async def generate_generic_response(subject: str, email_body: str, model: ModelType = ModelType.QWEN_2_5_1_5B) -> str:
    """Generate AI response using local Hugging Face model without FAQ context"""
    try:
        if model == ModelType.TINYLLAMA_CHAT:
            # Enhanced prompt for TinyLlama
            prompt = f"""<|user|>
You are an AI assistant for a company. Your task is to respond to customer emails professionally and accurately.

Extract the username from the email body if present and use it in the greeting.

Email Subject: {subject}
Email Body: {email_body[:600]}...

Please write a generic, helpful, friendly, and professional response to this email.
<|assistant|>"""
        else:
            # Enhanced prompt for other models
            prompt = f"""You are an AI assistant for a company. Your task is to respond to customer emails professionally and accurately.

Extract the username from the email body if present and use it in the greeting.

Email Subject: {subject}
Email Body: {email_body}

Please write a generic, helpful, friendly, and professional response to this email."""

        messages = [{"role": "user", "content": prompt}]
        response = model_service.generate_response(model, messages)
        
        # Post-process response
        response = _clean_response(response, model)
        return response
        
    except Exception as e:
        print(f"Error generating response: {e}")
        return "Thank you for contacting us. We have received your message and will get back to you shortly."


async def generate_faqs_from_web(content: str, model: ModelType = ModelType.QWEN_2_5_1_5B) -> str:
    """Generate FAQs from website content using local Hugging Face model"""
    try:
        if model == ModelType.TINYLLAMA_CHAT:
            # Shorter prompt for TinyLlama
            prompt = f"""<|user|>
Extract all Frequently Asked Questions (FAQs) from the following website content. Provide the output in format like 'Question' and 'Answer'. If no FAQs are found, return an empty list.

Website Content:
{content[:800]}...
<|assistant|>"""
        else:
            # Standard prompt for other models
            prompt = f"""Extract all Frequently Asked Questions (FAQs) from the following website content. Provide the output in format like 'Question' and 'Answer'. If no FAQs are found, return an empty list.

Website Content:
{content[:2000]}..."""

        messages = [{"role": "user", "content": prompt}]
        response = model_service.generate_response(model, messages)
        
        # Clean and format the response
        response = _clean_response(response, model)
        return response
        
    except Exception as e:
        print(f"Error generating FAQs: {e}")
        return "Error processing website content for FAQ extraction."





def _clean_response(response: str, model: ModelType = ModelType.QWEN_2_5_1_5B) -> str:
    """Clean and format the AI response based on model type"""
    if not response:
        return "Thank you for your message. We'll get back to you soon."
    
    # Remove any model-specific artifacts
    response = response.strip()
    
    # Remove TinyLlama specific tokens if present
    if model == ModelType.TINYLLAMA_CHAT:
        response = response.replace("<|user|>", "").replace("<|assistant|>", "").strip()
    
    # Remove customer-style email formatting (Subject:, etc.)
    response = response.replace("Subject:", "").replace("subject:", "").strip()
    
    # Remove incomplete sentences at the end
    sentences = response.split('.')
    if len(sentences) > 1 and len(sentences[-1].strip()) < 10:
        response = '.'.join(sentences[:-1]) + '.'
    
    # Ensure proper formatting
    response = response.replace('\n\n\n', '\n\n')
    
    # Let the LLM handle all greetings and closings - no hardcoded additions
    
    # Ensure the response is complete (not cut off mid-sentence)
    if response and not response.endswith(('.', '!', '?')):
        # Find the last complete sentence
        last_period = response.rfind('.')
        last_exclamation = response.rfind('!')
        last_question = response.rfind('?')
        
        last_complete = max(last_period, last_exclamation, last_question)
        if last_complete > 0:
            response = response[:last_complete + 1]
        
        # Add closing if response was cut off
        if not any(closing in response.lower() for closing in ['regards', 'sincerely', 'thank you', 'best', 'yours']):
            response += "\n\nBest regards,\nCustomer Service Team"
    
    return response


# Helper function to get recommended model for different use cases
def get_recommended_model(use_case: str = "general") -> ModelType:
    """Get recommended model based on use case"""
    if use_case == "fast":
        return ModelType.META_LLAMA_3_2_1B_INSTRUCT  # Meta Llama 3.2 1B Instruct - fast responses
    elif use_case == "quality":
        return ModelType.QWEN_2_5_1_5B    # Qwen2.5 1.5B Instruct - best quality
    elif use_case == "balanced":
        return ModelType.QWEN_2_5_1_5B # Qwen2.5 1.5B Instruct - balanced
    elif use_case == "minimal":
        return ModelType.SMOLLM2_1_7B   # SmolLM2 1.7B - minimal resources
    else:
        return ModelType.QWEN_2_5_1_5B    # Default to Qwen2.5 1.5B Instruct


# Optional: Model warming function to preload models
def warm_up_model(model: ModelType):
    """Preload model to reduce first-request latency"""
    try:
        print(f"Warming up model: {model.value}")
        test_messages = [{"role": "user", "content": "Hello, this is a test message."}]
        model_service.generate_response(model, test_messages)
        print(f"Model {model.value} warmed up successfully")
    except Exception as e:
        print(f"Error warming up model {model.value}: {e}")


# Optional: Batch processing for multiple requests
async def generate_batch_responses(requests: list, model: ModelType = ModelType.QWEN_2_5_1_5B) -> list:
    """Generate multiple responses in batch for efficiency"""
    responses = []
    
    for request in requests:
        try:
            if 'combined_content' in request:
                response = await generate_response_with_faq(
                    request['subject'], 
                    request['combined_content'], 
                    model
                )
            else:
                response = await generate_generic_response(
                    request['subject'], 
                    request['email_body'], 
                    model
                )
            responses.append(response)
        except Exception as e:
            print(f"Error in batch processing: {e}")
            responses.append("Error processing request")
    
    return responses