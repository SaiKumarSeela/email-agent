from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch
import os
from typing import Dict, Any, Optional
from app.models.schemas import ModelType, ModelInfo
import gc

class ModelService:
    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.loaded_models = {}  # Cache for loaded models
        self.loaded_tokenizers = {}  # Cache for loaded tokenizers
        
        # Updated models config with new models
        self.models_config = {
            ModelType.QWEN_2_5_1_5B: {
                "model_name": "Qwen/Qwen2.5-1.5B-Instruct",
                "display_name": "Qwen2.5 1.5B Instruct",
                "description": "Qwen2.5 1.5B Instruct model for balanced performance (~1.8GB)",
                "max_length": 2048,
                "max_new_tokens": 512,
                "use_pipeline": False
            },
            ModelType.SMOLLM2_1_7B: {
                "model_name": "HuggingFaceTB/SmolLM2-1.7B",
                "display_name": "SmolLM2 1.7B",
                "description": "SmolLM2 1.7B for minimal resources (~1.7GB)",
                "max_length": 2048,
                "max_new_tokens": 512,
                "use_pipeline": False
            },
            ModelType.META_LLAMA_3_2_1B_INSTRUCT: {
                "model_name": "meta-llama/Llama-3.2-1B-Instruct",
                "display_name": "Meta Llama 3.2 1B Instruct",
                "description": "Meta Llama 3.2 1B Instruct for fast responses (~1.1GB)",
                "max_length": 2048,
                "max_new_tokens": 512,
                "use_pipeline": False
            },
            ModelType.TINYLLAMA_CHAT: {
                "model_name": "TinyLlama/TinyLlama-1.1B-Chat-v1.0",
                "display_name": "TinyLlama 1.1B Chat",
                "description": "Compact Llama-based model optimized for chat applications (~2.2GB)",
                "max_length": 1024,
                "max_new_tokens": 256,  # Smaller for TinyLlama to ensure complete responses
                "use_pipeline": False
            }
        }
    
    def get_model_info(self, model: ModelType) -> ModelInfo:
        """Get information about a specific model"""
        config = self.models_config[model]
        return ModelInfo(
            name=model.value,
            display_name=config["display_name"],
            provider="local",
            description=config["description"]
        )
    
    def get_all_models_info(self) -> list[ModelInfo]:
        """Get information about all available models"""
        return [self.get_model_info(model) for model in ModelType]
    
    def load_model(self, model: ModelType) -> tuple:
        """Load model and tokenizer, with caching"""
        if model in self.loaded_models:
            return self.loaded_models[model], self.loaded_tokenizers[model]
        
        config = self.models_config[model]
        model_name = config["model_name"]
        
        try:
            print(f"Loading {model_name}...")
            
            # Load tokenizer
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            
            # Set pad_token if not present
            if tokenizer.pad_token is None:
                tokenizer.pad_token = tokenizer.eos_token
            
            # Load model with appropriate settings for memory efficiency
            model_instance = AutoModelForCausalLM.from_pretrained(
                model_name,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                device_map="auto" if self.device == "cuda" else None,
                low_cpu_mem_usage=True,
                trust_remote_code=True
            )
            
            if self.device == "cpu":
                model_instance = model_instance.to(self.device)
            
            # Cache the loaded model and tokenizer
            self.loaded_models[model] = model_instance
            self.loaded_tokenizers[model] = tokenizer
            
            print(f"Successfully loaded {model_name}")
            return model_instance, tokenizer
            
        except Exception as e:
            print(f"Error loading model {model_name}: {e}")
            raise e
    
    def unload_model(self, model: ModelType):
        """Unload a specific model to free memory"""
        if model in self.loaded_models:
            del self.loaded_models[model]
            del self.loaded_tokenizers[model]
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
    
    def generate_response(self, model: ModelType, messages: list[Dict[str, str]]) -> str:
        """Generate response using the specified local model"""
        try:
            config = self.models_config[model]
            
            # Convert messages to a single prompt
            prompt = self._format_messages_to_prompt(messages, model)
            
            if config["use_pipeline"]:
                return self._generate_with_pipeline(model, prompt, config)
            else:
                return self._generate_with_model(model, prompt, config)
                
        except Exception as e:
            print(f"Error generating response with model {model.value}: {e}")
            return f"[Error] We apologize, but we encountered an issue processing your request with {config['display_name']}. Please try restarting the service."
    
    def _format_messages_to_prompt(self, messages: list[Dict[str, str]], model: ModelType) -> str:
        """Format messages into a single prompt string"""
        if model == ModelType.TINYLLAMA_CHAT:  # TinyLlama format
            prompt = ""
            for message in messages:
                if message["role"] == "user":
                    prompt += f"<|user|>\n{message['content']}\n<|assistant|>\n"
                elif message["role"] == "assistant":
                    prompt += f"{message['content']}\n"
            return prompt
        else:
            # For other models, use simple format
            return messages[-1]["content"] if messages else ""
    
    def _generate_with_pipeline(self, model: ModelType, prompt: str, config: Dict) -> str:
        """Generate text using transformers pipeline"""
        try:
            model_instance, tokenizer = self.load_model(model)
            
            generator = pipeline(
                "text-generation",
                model=model_instance,
                tokenizer=tokenizer,
                device=0 if self.device == "cuda" else -1,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            
            # Generate response
            outputs = generator(
                prompt,
                max_new_tokens=config["max_new_tokens"],
                num_return_sequences=1,
                temperature=0.7,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
                truncation=True,
                repetition_penalty=1.1
            )
            
            generated_text = outputs[0]["generated_text"]
            
            # Clean up the response (remove the input prompt)
            if generated_text.startswith(prompt):
                response = generated_text[len(prompt):].strip()
            else:
                response = generated_text.strip()
            
            return response if response else "Thank you for your message. We'll get back to you soon."
            
        except Exception as e:
            print(f"Pipeline generation error: {e}")
            raise e
    
    def _generate_with_model(self, model: ModelType, prompt: str, config: Dict) -> str:
        """Generate text using model directly"""
        try:
            model_instance, tokenizer = self.load_model(model)
            
            # Tokenize input
            inputs = tokenizer.encode(prompt, return_tensors="pt").to(self.device)
            
            # Generate
            with torch.no_grad():
                outputs = model_instance.generate(
                    inputs,
                    max_new_tokens=config["max_new_tokens"],
                    num_return_sequences=1,
                    temperature=0.7,
                    do_sample=True,
                    pad_token_id=tokenizer.eos_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                    attention_mask=torch.ones_like(inputs),
                    repetition_penalty=1.1
                )
            
            # Decode response
            response = tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Clean up the response
            if response.startswith(prompt):
                response = response[len(prompt):].strip()
            
            # Extract just the assistant's response for chat models
            if "<|assistant|>" in response:
                response = response.split("<|assistant|>")[-1].strip()
            
            return response if response else "Thank you for your message. We'll get back to you soon."
            
        except Exception as e:
            print(f"Direct generation error: {e}")
            raise e

# Global instance
model_service = ModelService()