from huggingface_hub import InferenceClient
import os
from typing import Dict, Any
from app.models.schemas import ModelType, ModelInfo

class ModelService:
    def __init__(self):
        self.api_key = os.getenv("MODEL_API_KEY")
        self.models_config = {
            ModelType.LLAMA_3_1_8B: {
                "provider": "fireworks-ai",
                "display_name": "Llama 3.1 8B Instruct",
                "description": "Meta's Llama 3.1 8B parameter model optimized for instruction following"
            },
            ModelType.MISTRAL_7B: {
                "provider": "together",
                "display_name": "Mistral 7B Instruct v0.3",
                "description": "Mistral AI's 7B parameter model with instruction tuning"
            },
            ModelType.DEEPSEEK_R1: {
                "provider": "fireworks-ai",
                "display_name": "DeepSeek R1 0528",
                "description": "DeepSeek's R1 model optimized for reasoning and instruction following"
            },
            ModelType.QWEN_3_4B: {
                "provider": "nebius",
                "display_name": "Qwen 3 4B",
                "description": "Alibaba's Qwen 3 4B parameter model for general purpose tasks"
            }
        }
    
    def get_client(self, model: ModelType) -> InferenceClient:
        """Get InferenceClient for the specified model"""
        config = self.models_config[model]
        return InferenceClient(
            provider=config["provider"],
            api_key=self.api_key,
        )
    
    def get_model_info(self, model: ModelType) -> ModelInfo:
        """Get information about a specific model"""
        config = self.models_config[model]
        return ModelInfo(
            name=model.value,
            display_name=config["display_name"],
            provider=config["provider"],
            description=config["description"]
        )
    
    def get_all_models_info(self) -> list[ModelInfo]:
        """Get information about all available models"""
        return [self.get_model_info(model) for model in ModelType]
    
    def generate_response(self, model: ModelType, messages: list[Dict[str, str]]) -> str:
        """Generate response using the specified model"""
        try:
            client = self.get_client(model)
            completion = client.chat.completions.create(
                model=model.value,
                messages=messages,
            )
            response = completion.choices[0].message.content.strip()
            # Remove <think>...</think> blocks for DeepSeek and Qwen models
            if model in [ModelType.DEEPSEEK_R1, ModelType.QWEN_3_4B]:
                import re
                # Remove <think>...</think> (including multiline)
                response = re.sub(r'<think>[\s\S]*?</think>', '', response, flags=re.IGNORECASE)
                # Also remove standalone <think> and </think> tags if present
                response = re.sub(r'<\/?think>', '', response, flags=re.IGNORECASE)
                response = response.lstrip('\n').strip()
            return response
        except Exception as e:
            print(f"Error generating response with model {model.value}: {e}")
            err_str = str(e).lower()
            if any(keyword in err_str for keyword in ["payment required", "quota", "credit", "exceeded", "402"]):
                return "[Error] The selected AI model is temporarily unavailable due to quota or credits issue. Please try another model or contact support."
            return f"[Error] We apologize, but we encountered an issue processing your request with {model.value}. Our team will get back to you shortly."

# Global instance
model_service = ModelService() 