#!/usr/bin/env python3
"""
Script to download and cache local models for the email response system.
Run this script once to download all models to your local cache.
"""

from transformers import AutoTokenizer, AutoModelForCausalLM
import torch
import os
from pathlib import Path

# Models to download (same as in model_service.py)
MODELS = {
    "Meta Llama 3.2 1B Instruct": "meta-llama/Llama-3.2-1B-Instruct"
}

# MODELS = {
#     "Qwen2.5 1.5B Instruct": "Qwen/Qwen2.5-1.5B-Instruct",
#     "SmolLM2 1.7B": "HuggingFaceTB/SmolLM2-1.7B",
#     "TinyLlama Chat": "TinyLlama/TinyLlama-1.1B-Chat-v1.0"
# }

def download_model(model_name: str, model_path: str):
    """Download a single model and tokenizer"""
    print(f"\n{'='*50}")
    print(f"Downloading {model_name}")
    print(f"Model: {model_path}")
    print(f"{'='*50}")
    
    try:
        # Download tokenizer
        print("Downloading tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(model_path)
        print("✓ Tokenizer downloaded successfully")
        
        # Download model
        print("Downloading model...")
        model = AutoModelForCausalLM.from_pretrained(
            model_path,
            torch_dtype=torch.float32
        )
        print("✓ Model downloaded successfully")
        
        # Get model size
        param_count = sum(p.numel() for p in model.parameters())
        size_mb = param_count * 4 / (1024 * 1024)  # Approximate size in MB
        print(f"✓ Model size: ~{size_mb:.0f} MB ({param_count:,} parameters)")
        
        return True
        
    except Exception as e:
        print(f"✗ Error downloading {model_name}: {e}")
        return False

def check_system_requirements():
    """Check system requirements"""
    print("Checking system requirements...")
    print(f"Python version: {torch.__version__}")
    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"CUDA device: {torch.cuda.get_device_name(0)}")
        print(f"CUDA memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB")
    
    # Check available disk space
    cache_dir = Path.home() / ".cache" / "huggingface"
    if cache_dir.exists():
        print(f"HuggingFace cache directory: {cache_dir}")
    else:
        print("HuggingFace cache directory will be created")
    
    print("\nEstimated total download size: ~4-5 GB")
    print("Estimated disk space needed: ~8-10 GB (including cache)")

def main():
    """Main function to download all models"""
    print("🤖 Local Model Setup for Email Response System")
    print("=" * 60)
    
    # Check requirements
    check_system_requirements()
    
    # Confirm download
    response = input("\nProceed with model downloads? (y/n): ")
    if response.lower() != 'y':
        print("Download cancelled.")
        return
    
    # Download each model
    successful_downloads = []
    failed_downloads = []
    
    for model_name, model_path in MODELS.items():
        if download_model(model_name, model_path):
            successful_downloads.append(model_name)
        else:
            failed_downloads.append(model_name)
    
    # Summary
    print("\n" + "="*60)
    print("DOWNLOAD SUMMARY")
    print("="*60)
    
    if successful_downloads:
        print(f"✓ Successfully downloaded ({len(successful_downloads)}):")
        for model in successful_downloads:
            print(f"  - {model}")
    
    if failed_downloads:
        print(f"\n✗ Failed to download ({len(failed_downloads)}):")
        for model in failed_downloads:
            print(f"  - {model}")
    
    print(f"\nTotal: {len(successful_downloads)}/{len(MODELS)} models downloaded successfully")
    
    if len(successful_downloads) > 0:
        print("\n🎉 Setup complete! You can now use the local models in your application.")
        print("\nRecommended models for different use cases:")
        print("  - Fast responses: Meta Llama 3.2 1B Instruct")
        print("  - Best quality: TinyLlama Chat")
        print("  - Balanced: Qwen2.5 1.5B Instruct")
        print("  - Minimal resources: SmolLM2 1.7B")
    else:
        print("\n❌ No models were downloaded successfully. Please check your internet connection and try again.")

if __name__ == "__main__":
    main()